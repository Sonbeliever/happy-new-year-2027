import uuid
from datetime import datetime, timezone
from backend.app.extensions import db


class AppSetting(db.Model):
    __tablename__ = "app_settings"
    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.String(32), nullable=False)


class Wish(db.Model):
    __tablename__ = "wishes"
    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(32), unique=True, nullable=False, index=True)
    sender_name = db.Column(db.String(80), nullable=False)
    recipient_name = db.Column(db.String(80), nullable=False)
    recipient_category = db.Column(db.String(30), nullable=False)
    language = db.Column(db.String(10), nullable=False)
    wish_category = db.Column(db.String(30), nullable=False)
    personal_message = db.Column(db.String(500), nullable=True)
    generated_message = db.Column(db.String(1000), nullable=False)
    selected_card_number = db.Column(db.Integer, nullable=True)
    greeting_url = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    visits = db.relationship("GreetingVisit", back_populates="wish")

    @staticmethod
    def new_public_id():
        return uuid.uuid4().hex


class GreetingRequest(db.Model):
    __tablename__ = "greeting_requests"
    request_id = db.Column(db.String(36), primary_key=True)
    public_id = db.Column(db.String(32), db.ForeignKey("wishes.public_id"), unique=True, nullable=False)
    request_fingerprint = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class GoalSubmission(db.Model):
    __tablename__ = "goal_submissions"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=True)
    main_goal = db.Column(db.String(300), nullable=False)
    skills_to_learn = db.Column(db.String(300), nullable=True)
    habits_to_develop = db.Column(db.String(300), nullable=True)
    personal_commitment = db.Column(db.String(300), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class Visitor(db.Model):
    __tablename__ = "visitors"
    id = db.Column(db.Integer, primary_key=True)
    anonymous_visitor_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    first_seen_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    last_seen_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    greeting_visits = db.relationship("GreetingVisit", back_populates="visitor")


class PageEvent(db.Model):
    __tablename__ = "page_events"
    id = db.Column(db.Integer, primary_key=True)
    visitor_id = db.Column(db.Integer, db.ForeignKey("visitors.id"), nullable=False, index=True)
    event_type = db.Column(db.String(50), nullable=False, index=True)
    page_path = db.Column(db.String(300), nullable=False)
    metadata_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    visitor = db.relationship("Visitor", backref="page_events")


class ShareEvent(db.Model):
    __tablename__ = "share_events"
    id = db.Column(db.Integer, primary_key=True)
    wish_id = db.Column(db.Integer, db.ForeignKey("wishes.id"), nullable=True, index=True)
    visitor_id = db.Column(db.Integer, db.ForeignKey("visitors.id"), nullable=False, index=True)
    platform = db.Column(db.String(30), nullable=False)
    event_type = db.Column(db.String(50), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class GreetingVisit(db.Model):
    __tablename__ = "greeting_visits"
    id = db.Column(db.Integer, primary_key=True)
    visit_id = db.Column(db.String(36), unique=True, nullable=False, index=True)
    wish_id = db.Column(db.Integer, db.ForeignKey("wishes.id"), nullable=False, index=True)
    visitor_id = db.Column(db.Integer, db.ForeignKey("visitors.id"), nullable=True, index=True)
    visitor_session_id = db.Column(db.String(36), nullable=True)
    visited_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    device_type = db.Column(db.String(24), nullable=True)
    browser = db.Column(db.String(80), nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    ip_consent_at = db.Column(db.DateTime(timezone=True), nullable=True)
    wish = db.relationship("Wish", back_populates="visits")
    visitor = db.relationship("Visitor", back_populates="greeting_visits")
