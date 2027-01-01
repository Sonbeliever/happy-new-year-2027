from flask import Blueprint, send_from_directory, current_app, abort, Response
from backend.app.models.models import Wish
from backend.app.extensions import db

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


@main_bp.route("/w/<public_id>")
def personalized_wish(public_id):
    wish = db.session.scalar(db.select(Wish).where(Wish.public_id == public_id))
    if not wish:
        abort(404)
    with open(f"{current_app.static_folder}/wish.html", "r", encoding="utf-8") as file:
        template = file.read()
    recipient = wish.recipient_name.replace('"', "&quot;")
    sender = wish.sender_name.replace('"', "&quot;")
    message = wish.generated_message.replace('"', "&quot;").replace("\n", " ")
    template = template.replace("{{recipient_name}}", recipient)
    template = template.replace("{{sender_name}}", sender)
    template = template.replace("{{generated_message}}", message)
    return Response(template, mimetype="text/html")
