import html
import csv
import io
import re
from functools import wraps
from flask import Blueprint, request, jsonify, current_app, session, Response
from sqlalchemy import func
from werkzeug.security import check_password_hash
from backend.app.extensions import db, limiter
from backend.app.models.models import Wish, GoalSubmission, Visitor, PageEvent, ShareEvent
from backend.app.services.dua_catalog import DUAS, SOURCE_NOTE
from backend.app.services.gemini_wish_generator import (
    GeminiGenerationError,
    generate_gemini_wishes,
)
from backend.app.services.wish_generator import generate_wishes

api_bp = Blueprint("api", __name__, url_prefix="/api")

CATEGORIES = {
    "recipient": {
        "family", "loved_one", "father", "mother", "friend", "brother",
        "sister", "mentor", "teacher", "colleague", "general"
    },
    "wish": {
        "success", "wealth", "health", "protection", "family", "academic",
        "career", "blessings", "personal_dua", "custom",
        "happiness", "knowledge", "provision", "love", "guidance"
    },
    "language": {"en","ha","ar"}
}
EVENT_TYPES = {
    "homepage_visit","wish_created","whatsapp_share_intent","card_download",
    "goal_submitted","language_selected","wish_page_visit"
}


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_authenticated"):
            return jsonify({"error":"Authentication required"}), 401
        return view(*args, **kwargs)
    return wrapped


def clean_text(value, max_length, required=True):
    if value is None:
        if required:
            raise ValueError("This field is required")
        return None
    if not isinstance(value, str):
        raise ValueError("This field must be text")
    value = html.escape(value.strip(), quote=True)
    if required and not value:
        raise ValueError("This field is required")
    if len(value) > max_length:
        raise ValueError(f"This field must be {max_length} characters or fewer")
    return value


@api_bp.route("/health")
def health():
    return jsonify({"status":"ok"})


@api_bp.route("/duas")
def dua_catalog():
    return jsonify({"duas": DUAS, "sourceNote": SOURCE_NOTE})


@api_bp.route("/wishes", methods=["POST"])
@limiter.limit("20 per hour")
def create_wish():
    data = request.get_json(silent=True) or {}
    try:
        sender = clean_text(data.get("senderName"), 80)
        recipient = clean_text(data.get("recipientName"), 80)
        personal = clean_text(data.get("personalMessage"), 500, required=False)
        generated = clean_text(data.get("generatedMessage"), 1000)
        recipient_category = clean_text(data.get("recipientCategory"), 30)
        language = clean_text(data.get("language"), 10)
        wish_category = clean_text(data.get("wishCategory"), 30)
        if recipient_category not in CATEGORIES["recipient"]:
            raise ValueError("Invalid recipient category")
        if language not in CATEGORIES["language"]:
            raise ValueError("Invalid language")
        if wish_category not in CATEGORIES["wish"]:
            raise ValueError("Invalid wish category")
        wish = Wish(
            public_id=Wish.new_public_id(),
            sender_name=sender,
            recipient_name=recipient,
            recipient_category=recipient_category,
            language=language,
            wish_category=wish_category,
            personal_message=personal,
            generated_message=generated
        )
        db.session.add(wish)
        db.session.commit()
        return jsonify({"publicId":wish.public_id}), 201
    except ValueError as error:
        db.session.rollback()
        return jsonify({"error":str(error)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Could not create wish")
        return jsonify({"error":"Could not save the wish"}), 500


@api_bp.route("/wishes/generate", methods=["POST"])
@limiter.limit("20 per hour")
def generate_wish_cards():
    data = request.get_json(silent=True) or {}
    try:
        sender = html.unescape(clean_text(data.get("senderName"), 80))
        recipient = html.unescape(clean_text(data.get("recipientName"), 80))
        recipient_category = clean_text(data.get("recipientCategory"), 30)
        language = clean_text(data.get("language"), 10)
        wish_category = clean_text(
            data.get("wishCategory", "blessings"), 30
        )
        custom_instructions = html.unescape(
            clean_text(data.get("customInstructions"), 300, required=False) or ""
        )
        if recipient_category not in CATEGORIES["recipient"]:
            raise ValueError("Invalid recipient category")
        if language not in CATEGORIES["language"]:
            raise ValueError("Invalid language")
        if wish_category not in CATEGORIES["wish"]:
            raise ValueError("Invalid wish category")
        if wish_category == "custom" and not custom_instructions:
            raise ValueError("Add a short custom wish or supplication request")
        api_key = current_app.config.get("GEMINI_API_KEY", "")
        generation_source = "local"
        if api_key:
            try:
                wishes = generate_gemini_wishes(
                    sender,
                    recipient,
                    recipient_category,
                    wish_category,
                    custom_instructions,
                    language,
                    api_key,
                    current_app.config.get("GEMINI_MODEL", "gemini-helium"),
                    current_app.config.get("GEMINI_TIMEOUT_SECONDS", 12),
                )
                generation_source = "gemini"
            except GeminiGenerationError as error:
                current_app.logger.warning(
                    "Gemini wish generation failed; using local templates: %s",
                    error,
                )
                wishes = generate_wishes(
                    sender,
                    recipient,
                    recipient_category,
                    language,
                    wish_category,
                )
        else:
            wishes = generate_wishes(
                sender,
                recipient,
                recipient_category,
                language,
                wish_category,
            )
        return jsonify({
            "wishes": wishes,
            "source": generation_source,
        })
    except ValueError as error:
        return jsonify({"error":str(error)}), 400


@api_bp.route("/wishes/<public_id>")
def get_wish(public_id):
    if not re.fullmatch(r"[a-f0-9]{32}", public_id):
        return jsonify({"error":"Wish not found"}), 404
    wish = db.session.scalar(db.select(Wish).where(Wish.public_id == public_id))
    if not wish:
        return jsonify({"error":"Wish not found"}), 404
    return jsonify({
        "publicId":wish.public_id,
        "senderName":wish.sender_name,
        "recipientName":wish.recipient_name,
        "recipientCategory":wish.recipient_category,
        "language":wish.language,
        "wishCategory":wish.wish_category,
        "personalMessage":wish.personal_message,
        "generatedMessage":wish.generated_message,
        "createdAt":wish.created_at.isoformat()
    })


@api_bp.route("/goals", methods=["POST"])
@limiter.limit("10 per hour")
def create_goal():
    data = request.get_json(silent=True) or {}
    try:
        goal = GoalSubmission(
            name=clean_text(data.get("name"), 80, required=False),
            main_goal=clean_text(data.get("mainGoal"), 300),
            skills_to_learn=clean_text(data.get("skillsToLearn"), 300, required=False),
            habits_to_develop=clean_text(data.get("habitsToDevelop"), 300, required=False),
            personal_commitment=clean_text(data.get("personalCommitment"), 300)
        )
        db.session.add(goal)
        db.session.commit()
        return jsonify({"id":goal.id}), 201
    except ValueError as error:
        db.session.rollback()
        return jsonify({"error":str(error)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Could not save goal")
        return jsonify({"error":"Could not save your goals"}), 500


@api_bp.route("/events", methods=["POST"])
@limiter.limit("120 per hour")
def create_event():
    data = request.get_json(silent=True) or {}
    try:
        visitor_id = clean_text(data.get("anonymousVisitorId"), 64)
        event_type = clean_text(data.get("eventType"), 50)
        page_path = clean_text(data.get("pagePath"), 300)
        if event_type not in EVENT_TYPES:
            raise ValueError("Invalid event type")
        if not page_path.startswith("/"):
            raise ValueError("Invalid page path")
        metadata = data.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ValueError("Invalid metadata")
        if len(str(metadata)) > 1000:
            raise ValueError("Metadata is too large")
        visitor = db.session.scalar(db.select(Visitor).where(Visitor.anonymous_visitor_id == visitor_id))
        if not visitor:
            visitor = Visitor(anonymous_visitor_id=visitor_id)
            db.session.add(visitor)
            db.session.flush()
        else:
            visitor.last_seen_at = func.now()
        event = PageEvent(
            visitor_id=visitor.id,
            event_type=event_type,
            page_path=page_path,
            metadata_json=metadata
        )
        db.session.add(event)
        if event_type == "whatsapp_share_intent":
            wish_id = metadata.get("wish_id")
            wish = None
            if isinstance(wish_id, str):
                wish = db.session.scalar(db.select(Wish).where(Wish.public_id == wish_id))
            db.session.add(ShareEvent(
                wish_id=wish.id if wish else None,
                visitor_id=visitor.id,
                platform="whatsapp",
                event_type="share_intent"
            ))
        db.session.commit()
        return jsonify({"status":"recorded"}), 201
    except ValueError as error:
        db.session.rollback()
        return jsonify({"error":str(error)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Could not record event")
        return jsonify({"error":"Could not record event"}), 500


@api_bp.route("/templates")
def templates():
    return jsonify({
        "languages": ["en", "ha", "ar"],
        "categories": sorted(CATEGORIES["wish"]),
    })


@api_bp.route("/admin/login", methods=["POST"])
@limiter.limit("5 per hour")
def admin_login():
    data = request.get_json(silent=True) or {}
    username = data.get("username")
    password = data.get("password")
    expected_username = current_app.config.get("ADMIN_USERNAME")
    password_hash = current_app.config.get("ADMIN_PASSWORD_HASH")
    if not expected_username or not password_hash:
        return jsonify({"error":"Administrator access is not configured"}), 503
    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error":"Invalid credentials"}), 400
    if username != expected_username or not check_password_hash(password_hash, password):
        return jsonify({"error":"Invalid credentials"}), 401
    session.clear()
    session["admin_authenticated"] = True
    session.permanent = True
    return jsonify({"status":"authenticated"})


@api_bp.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    return jsonify({"status":"logged_out"})


@api_bp.route("/admin/analytics")
@admin_required
def admin_analytics():
    wishes = db.session.scalar(db.select(func.count()).select_from(Wish)) or 0
    goals = db.session.scalar(db.select(func.count()).select_from(GoalSubmission)) or 0
    visitors = db.session.scalar(db.select(func.count()).select_from(Visitor)) or 0
    page_events = db.session.scalar(db.select(func.count()).select_from(PageEvent)) or 0
    whatsapp = db.session.scalar(
        db.select(func.count()).select_from(PageEvent).where(PageEvent.event_type == "whatsapp_share_intent")
    ) or 0
    downloads = db.session.scalar(
        db.select(func.count()).select_from(PageEvent).where(PageEvent.event_type == "card_download")
    ) or 0
    categories = db.session.execute(
        db.select(Wish.wish_category, func.count(Wish.id)).group_by(Wish.wish_category)
        .order_by(func.count(Wish.id).desc()).limit(10)
    ).all()
    recent = db.session.execute(
        db.select(PageEvent).order_by(PageEvent.created_at.desc()).limit(20)
    ).scalars().all()
    return jsonify({
        "totals":{
            "wishes":wishes,
            "goals":goals,
            "visitors":visitors,
            "pageEvents":page_events,
            "whatsappShareIntents":whatsapp,
            "cardDownloads":downloads
        },
        "popularCategories":[{"category":row[0],"count":row[1]} for row in categories],
        "recentActivity":[
            {"eventType":event.event_type,"pagePath":event.page_path,"createdAt":event.created_at.isoformat()}
            for event in recent
        ]
    })


@api_bp.route("/admin/events")
@admin_required
def admin_events():
    events = db.session.execute(
        db.select(PageEvent).order_by(PageEvent.created_at.desc()).limit(200)
    ).scalars().all()
    return jsonify({"events":[
        {
            "id":event.id,
            "eventType":event.event_type,
            "pagePath":event.page_path,
            "createdAt":event.created_at.isoformat()
        } for event in events
    ]})


@api_bp.route("/admin/submissions")
@admin_required
def admin_submissions():
    format_type = request.args.get("format", "json")
    goals = db.session.execute(
        db.select(GoalSubmission).order_by(GoalSubmission.created_at.desc()).limit(500)
    ).scalars().all()
    rows = [{
        "id":goal.id,
        "name":goal.name or "",
        "mainGoal":goal.main_goal,
        "skillsToLearn":goal.skills_to_learn or "",
        "habitsToDevelop":goal.habits_to_develop or "",
        "personalCommitment":goal.personal_commitment,
        "createdAt":goal.created_at.isoformat()
    } for goal in goals]
    if format_type == "csv":
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()) if rows else [
            "id","name","mainGoal","skillsToLearn","habitsToDevelop","personalCommitment","createdAt"
        ])
        writer.writeheader()
        writer.writerows(rows)
        return Response(output.getvalue(), mimetype="text/csv", headers={
            "Content-Disposition":"attachment; filename=2027-goal-submissions.csv"
        })
    return jsonify({"submissions":rows})
