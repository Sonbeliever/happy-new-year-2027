import html
import csv
import hashlib
import io
import ipaddress
import json
import re
import uuid
from datetime import datetime, timezone
from functools import wraps
from zoneinfo import ZoneInfo
from flask import (
    Blueprint,
    request,
    jsonify,
    current_app,
    session,
    Response,
    stream_with_context,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func
from werkzeug.security import check_password_hash
from backend.app.extensions import db, limiter
from backend.app.models.models import (
    AppSetting,
    Wish,
    GreetingRequest,
    GoalSubmission,
    Visitor,
    PageEvent,
    ShareEvent,
    GreetingVisit,
)
from backend.app.services.dua_catalog import DUAS, SOURCE_NOTE
from backend.app.services.gemini_wish_generator import (
    GeminiGenerationError,
    generate_gemini_wishes,
)
from backend.app.services.wish_generator import generate_wishes
from backend.app.services.visitor_analytics import (
    VISITOR_ANALYTICS_SETTING,
    is_visitor_analytics_enabled,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")
LAGOS_TIMEZONE = ZoneInfo("Africa/Lagos")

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
        if (
            not session.get("admin_authenticated")
            or session.get("admin_role") != "admin"
        ):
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


def _device_and_browser(user_agent):
    agent_text = user_agent.casefold()
    if not agent_text:
        device_type = ""
    elif any(marker in agent_text for marker in ("ipad", "tablet", "kindle", "silk")):
        device_type = "tablet"
    elif "android" in agent_text and "mobile" not in agent_text:
        device_type = "tablet"
    elif any(marker in agent_text for marker in ("mobile", "iphone", "ipod")):
        device_type = "mobile"
    elif any(marker in agent_text for marker in ("windows nt", "macintosh", "x11", "linux")):
        device_type = "desktop"
    else:
        device_type = ""

    browser_tokens = (
        (("edg/", "edga/", "edgios/", "edge/"), "Microsoft Edge"),
        (("opr/", "opera/"), "Opera"),
        (("samsungbrowser/",), "Samsung Internet"),
        (("chromium/",), "Chromium"),
        (("chrome/", "crios/"), "Google Chrome"),
        (("firefox/", "fxios/"), "Mozilla Firefox"),
        (("safari/",), "Safari"),
    )
    browser = next(
        (
            browser_name
            for markers, browser_name in browser_tokens
            if any(marker in agent_text for marker in markers)
        ),
        "",
    )
    return device_type, browser


def _lagos_time(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(LAGOS_TIMEZONE)


@api_bp.route("/health")
def health():
    return jsonify({"status":"ok"})


@api_bp.route("/visitor-analytics/status")
def visitor_analytics_status():
    return jsonify({"enabled": is_visitor_analytics_enabled()})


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
        request_id = data.get("requestId")
        if request_id is not None:
            if not isinstance(request_id, str):
                raise ValueError("Invalid request identifier")
            request_id = str(uuid.UUID(request_id))
        if recipient_category not in CATEGORIES["recipient"]:
            raise ValueError("Invalid recipient category")
        if language not in CATEGORIES["language"]:
            raise ValueError("Invalid language")
        if wish_category not in CATEGORIES["wish"]:
            raise ValueError("Invalid wish category")
        card_number = data.get("cardNumber")
        if card_number is not None and (
            isinstance(card_number, bool)
            or not isinstance(card_number, int)
            or not 1 <= card_number <= 6
        ):
            raise ValueError("Selected card number must be from 1 to 6")
        request_fingerprint = hashlib.sha256(json.dumps(
            [
                sender,
                recipient,
                recipient_category,
                language,
                wish_category,
                personal,
                generated,
                card_number,
            ],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")).hexdigest()
        if request_id:
            previous_request = db.session.get(GreetingRequest, request_id)
            if previous_request:
                if previous_request.request_fingerprint != request_fingerprint:
                    return jsonify({"error": "Request ID was already used"}), 409
                return jsonify({"publicId": previous_request.public_id}), 200
        public_id = Wish.new_public_id()
        wish = Wish(
            public_id=public_id,
            sender_name=sender,
            recipient_name=recipient,
            recipient_category=recipient_category,
            language=language,
            wish_category=wish_category,
            personal_message=personal,
            generated_message=generated,
            selected_card_number=card_number,
            greeting_url=f"/w/{public_id}",
        )
        db.session.add(wish)
        db.session.flush()
        if request_id:
            db.session.add(GreetingRequest(
                request_id=request_id,
                public_id=wish.public_id,
                request_fingerprint=request_fingerprint,
            ))
            try:
                db.session.flush()
            except IntegrityError:
                db.session.rollback()
                previous_request = db.session.get(GreetingRequest, request_id)
                if (
                    previous_request
                    and previous_request.request_fingerprint == request_fingerprint
                ):
                    return jsonify({"publicId": previous_request.public_id}), 200
                if previous_request:
                    return jsonify({"error": "Request ID was already used"}), 409
                raise
        db.session.commit()
        return jsonify({"publicId":wish.public_id}), 201
    except ValueError as error:
        db.session.rollback()
        return jsonify({"error":str(error)}), 400
    except Exception as error:
        db.session.rollback()
        current_app.logger.error(
            "Could not create wish (%s)",
            type(error).__name__,
        )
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


@api_bp.route("/wishes/<public_id>/visits", methods=["POST"])
@limiter.limit("30 per hour")
def record_recipient_visit(public_id):
    if not is_visitor_analytics_enabled():
        return jsonify({"status": "disabled"}), 403
    if not re.fullmatch(r"[a-f0-9]{32}", public_id):
        return jsonify({"error": "Wish not found"}), 404
    wish = db.session.scalar(db.select(Wish).where(Wish.public_id == public_id))
    if not wish:
        return jsonify({"error": "Wish not found"}), 404

    data = request.get_json(silent=True) or {}
    visit_id = data.get("visitId")
    anonymous_visitor_id = data.get("anonymousVisitorId")
    session_id = data.get("sessionId")
    try:
        visit_id = str(uuid.UUID(visit_id))
        anonymous_visitor_id = clean_text(anonymous_visitor_id, 64)
        session_id = str(uuid.UUID(session_id)) if session_id else None
    except (AttributeError, TypeError, ValueError):
        return jsonify({"error": "Invalid visit identifier"}), 400

    existing = db.session.scalar(
        db.select(GreetingVisit).where(GreetingVisit.visit_id == visit_id)
    )
    if existing:
        if existing.wish_id != wish.id:
            return jsonify({"error": "Visit ID was already used"}), 409
        return jsonify({"status": "recorded"}), 200

    visitor = db.session.scalar(
        db.select(Visitor).where(
            Visitor.anonymous_visitor_id == anonymous_visitor_id
        )
    )
    if not visitor:
        visitor = Visitor(anonymous_visitor_id=anonymous_visitor_id)
        db.session.add(visitor)
        db.session.flush()
    else:
        visitor.last_seen_at = datetime.now(timezone.utc)

    device_type, browser = _device_and_browser(request.user_agent.string)

    try:
        db.session.add(GreetingVisit(
            visit_id=visit_id,
            wish_id=wish.id,
            visitor_id=visitor.id,
            visitor_session_id=session_id,
            device_type=device_type,
            browser=browser,
        ))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = db.session.scalar(
            db.select(GreetingVisit).where(GreetingVisit.visit_id == visit_id)
        )
        if existing and existing.wish_id == wish.id:
            return jsonify({"status": "recorded"}), 200
        return jsonify({"error": "Could not record this visit"}), 500
    except Exception as error:
        db.session.rollback()
        current_app.logger.error(
            "Could not record recipient visit (%s)",
            type(error).__name__,
        )
        return jsonify({"error": "Could not record this visit"}), 500
    return jsonify({"status": "recorded"}), 201


@api_bp.route(
    "/wishes/<public_id>/visits/<visit_id>/ip-consent",
    methods=["POST"],
)
@limiter.limit("30 per hour")
def record_recipient_ip_consent(public_id, visit_id):
    if not is_visitor_analytics_enabled():
        return jsonify({"status": "disabled"}), 403
    data = request.get_json(silent=True) or {}
    if data.get("consent") is not True:
        return jsonify({"error": "IP collection requires explicit consent"}), 400
    try:
        visit_id = str(uuid.UUID(visit_id))
        visitor_ip = str(ipaddress.ip_address(request.remote_addr))
    except (AttributeError, TypeError, ValueError):
        return jsonify({"error": "Visitor IP address is unavailable"}), 503

    wish = db.session.scalar(
        db.select(Wish).where(Wish.public_id == public_id)
    )
    if not wish:
        return jsonify({"error": "Visit not found"}), 404
    visit = db.session.scalar(
        db.select(GreetingVisit).where(
            GreetingVisit.visit_id == visit_id,
            GreetingVisit.wish_id == wish.id,
        )
    )
    if not visit:
        return jsonify({"error": "Visit not found"}), 404

    try:
        visit.ip_address = visitor_ip
        visit.ip_consent_at = datetime.now(timezone.utc)
        db.session.commit()
    except Exception as error:
        db.session.rollback()
        current_app.logger.error(
            "Could not save recipient IP consent (%s)",
            type(error).__name__,
        )
        return jsonify({"error": "Could not save IP consent"}), 500
    return jsonify({"status": "consent_recorded"}), 200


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
    if not is_visitor_analytics_enabled():
        return jsonify({"status": "disabled"}), 403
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
    session["admin_role"] = "admin"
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
    recipient_visits = db.session.scalar(
        db.select(func.count()).select_from(GreetingVisit)
    ) or 0
    unique_greeting_links = db.session.scalar(
        db.select(func.count(func.distinct(GreetingVisit.wish_id)))
    ) or 0
    unique_visitor_sessions = db.session.scalar(
        db.select(func.count(func.distinct(GreetingVisit.visitor_session_id)))
        .where(GreetingVisit.visitor_session_id.is_not(None))
    ) or 0
    page_events = db.session.scalar(db.select(func.count()).select_from(PageEvent)) or 0
    whatsapp = db.session.scalar(
        db.select(func.count()).select_from(PageEvent).where(PageEvent.event_type == "whatsapp_share_intent")
    ) or 0
    downloads = db.session.scalar(
        db.select(func.count()).select_from(PageEvent).where(PageEvent.event_type == "card_download")
    ) or 0
    categories = db.session.execute(
        db.select(Wish.recipient_category, func.count(Wish.id))
        .group_by(Wish.recipient_category)
        .order_by(func.count(Wish.id).desc()).limit(10)
    ).all()
    if db.engine.dialect.name == "postgresql":
        greeting_date = func.date(
            func.timezone("Africa/Lagos", Wish.created_at)
        )
    else:
        greeting_date = func.date(Wish.created_at, "+1 hours")
    greetings_by_date = db.session.execute(
        db.select(
            greeting_date,
            func.count(Wish.id),
        )
        .group_by(greeting_date)
        .order_by(greeting_date.desc())
        .limit(30)
    ).all()
    recent = db.session.execute(
        db.select(PageEvent).order_by(PageEvent.created_at.desc()).limit(20)
    ).scalars().all()
    return jsonify({
        "totals":{
            "wishes":wishes,
            "recipientVisits":recipient_visits,
            "uniqueGreetingLinksOpened":unique_greeting_links,
            "uniqueVisitorSessions":unique_visitor_sessions,
            "goals":goals,
            "visitors":visitors,
            "pageEvents":page_events,
            "whatsappShareIntents":whatsapp,
            "cardDownloads":downloads
        },
        "popularCategories":[
            {"category":row[0],"count":row[1]} for row in categories
        ],
        "visitorAnalyticsEnabled": is_visitor_analytics_enabled(),
        "greetingsByDate":[
            {"date":str(row[0]),"count":row[1]} for row in greetings_by_date
        ],
        "recentActivity":[
            {"eventType":event.event_type,"pagePath":event.page_path,"createdAt":event.created_at.isoformat()}
            for event in recent
        ]
    })


@api_bp.route("/admin/visitor-analytics", methods=["PUT"])
@admin_required
def set_visitor_analytics():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("enabled"), bool):
        return jsonify({"error": "A boolean enabled value is required"}), 400

    setting = db.session.get(AppSetting, VISITOR_ANALYTICS_SETTING)
    if setting is None:
        setting = AppSetting(key=VISITOR_ANALYTICS_SETTING)
        db.session.add(setting)
    setting.value = "true" if data["enabled"] else "false"
    try:
        db.session.commit()
    except Exception as error:
        db.session.rollback()
        current_app.logger.error(
            "Could not update visitor analytics setting (%s)",
            type(error).__name__,
        )
        return jsonify({"error": "Could not update visitor analytics"}), 500
    return jsonify({"enabled": data["enabled"]})


def _csv_safe(value):
    if isinstance(value, str) and value.lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + value
    return value


def _csv_response(filename, headers, rows):
    def generate():
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(headers)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
        for row in rows:
            writer.writerow([_csv_safe(value) for value in row])
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)

    return Response(
        stream_with_context(generate()),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@api_bp.route("/admin/greetings.csv")
@admin_required
def admin_greetings_csv():
    base_url = (
        current_app.config.get("PUBLIC_BASE_URL", "").rstrip("/")
    )
    query = db.session.scalars(
        db.select(Wish)
        .order_by(Wish.created_at, Wish.id)
        .execution_options(yield_per=500)
    )

    def rows():
        for wish in query:
            greeting_url = wish.greeting_url or f"/w/{wish.public_id}"
            if greeting_url.startswith("/") and base_url:
                greeting_url = f"{base_url}{greeting_url}"
            yield (
                wish.public_id,
                _lagos_time(wish.created_at).isoformat(),
                html.unescape(wish.sender_name),
                html.unescape(wish.recipient_name),
                wish.recipient_category,
                wish.selected_card_number or "",
                html.unescape(wish.generated_message),
                greeting_url,
            )

    return _csv_response(
        "greeting-records.csv",
        [
            "Greeting ID",
            "Created At",
            "Sender Name",
            "Recipient Name",
            "Relationship Category",
            "Selected Card Number",
            "Selected Message",
            "Greeting URL",
        ],
        rows(),
    )


@api_bp.route("/admin/visits.csv")
@admin_required
def admin_recipient_visits_csv():
    query = db.session.execute(
        db.select(GreetingVisit, Wish)
        .join(Wish, GreetingVisit.wish_id == Wish.id)
        .order_by(GreetingVisit.visited_at, GreetingVisit.id)
        .execution_options(yield_per=500)
    )

    def rows():
        for visit, wish in query:
            yield (
                visit.visit_id,
                wish.public_id,
                _lagos_time(visit.visited_at).date().isoformat(),
                _lagos_time(visit.visited_at).time().isoformat(),
                html.unescape(wish.sender_name),
                html.unescape(wish.recipient_name),
                visit.ip_address or "",
                visit.device_type or "",
                visit.browser or "",
                html.unescape(wish.generated_message),
                visit.visitor_session_id or "",
                (
                    _lagos_time(visit.ip_consent_at).isoformat()
                    if visit.ip_consent_at else ""
                ),
            )

    return _csv_response(
        "recipient-visits.csv",
        [
            "Visit ID",
            "Greeting ID",
            "Visit Date",
            "Visit Time",
            "Sender Name",
            "Recipient Name",
            "Visitor IP Address",
            "Device Type",
            "Browser",
            "Selected Message",
            "Visitor Session ID",
            "IP Consent At",
        ],
        rows(),
    )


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
