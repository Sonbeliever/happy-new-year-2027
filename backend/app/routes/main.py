import html
import re
from urllib.parse import quote

from flask import Blueprint, send_from_directory, current_app, abort, Response, request
from backend.app.models.models import Wish
from backend.app.extensions import db
from backend.app.services.share_image import create_share_image
from backend.app.services.occasion_greetings import build_welcome
from backend.app.services.visitor_analytics import is_visitor_analytics_enabled

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    return send_from_directory(current_app.static_folder, "index.html")


@main_bp.route("/create")
def create():
    return send_from_directory(current_app.static_folder, "create.html")


@main_bp.route("/admin")
def admin():
    return send_from_directory(current_app.static_folder, "admin.html")


@main_bp.route("/w/<public_id>/preview.png")
def wish_share_preview(public_id):
    if not re.fullmatch(r"[a-f0-9]{32}", public_id):
        abort(404)
    wish = db.session.scalar(db.select(Wish).where(Wish.public_id == public_id))
    if not wish:
        abort(404)
    image = create_share_image(
        wish.public_id,
        html.unescape(wish.recipient_name),
        html.unescape(wish.sender_name),
        wish.recipient_category,
    )
    return Response(
        image.getvalue(),
        mimetype="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@main_bp.route("/w/<public_id>")
def personalized_wish(public_id):
    wish = db.session.scalar(db.select(Wish).where(Wish.public_id == public_id))
    if not wish:
        abort(404)
    with open(f"{current_app.static_folder}/wish.html", "r", encoding="utf-8") as file:
        template = file.read()
    recipient_value = html.unescape(wish.recipient_name)
    sender_value = html.unescape(wish.sender_name)
    saved_message = html.unescape(wish.generated_message)
    title, separator, message = saved_message.partition("\n")
    if not separator:
        message = title
        title = "A New Year wish for you"
    base_url = (
        current_app.config.get("PUBLIC_BASE_URL")
        or current_app.config.get("SERVER_NAME")
        or "http://localhost:5000"
    ).rstrip("/")
    if (
        current_app.config.get("APP_ENV") == "production"
        and base_url.startswith("http://")
    ):
        base_url = "https://" + base_url[len("http://"):]
    cache_buster = request.args.get("v", "")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,32}", cache_buster):
        cache_buster = ""
    wish_url = f"{base_url}/w/{wish.public_id}"
    image_url = f"{wish_url}/preview.png"
    if cache_buster:
        version_query = f"?v={quote(cache_buster)}"
        wish_url += version_query
        image_url += version_query
    description = " ".join(message.split())[:250]
    welcome = build_welcome(
        recipient_value,
        sender_value,
        wish.recipient_category,
    )
    supplication_notice = ""
    if wish.wish_category in {"personal_dua", "custom"}:
        supplication_notice = (
            "Original personal supplication — not a verified religious quotation."
        )
    replacements = {
        "{{recipient_name}}": recipient_value,
        "{{sender_name}}": sender_value,
        "{{recipient_category}}": wish.recipient_category,
        "{{public_id}}": wish.public_id,
        "{{visit_tracking_enabled}}": str(
            is_visitor_analytics_enabled()
        ).lower(),
        "{{welcome_message}}": welcome["message"],
        "{{wish_title}}": title,
        "{{generated_message}}": message,
        "{{supplication_notice}}": supplication_notice,
        "{{og_title}}": f"A special New Year 2027 wish for {recipient_value}",
        "{{og_description}}": description,
        "{{og_url}}": wish_url,
        "{{og_image}}": image_url,
    }
    for placeholder, value in replacements.items():
        template = template.replace(placeholder, html.escape(value, quote=True))
    return Response(template, mimetype="text/html")
