import csv
import json
import uuid
from io import BytesIO, StringIO

import pytest
from PIL import Image
from backend.app import create_app
from backend.app.extensions import db
from backend.app.models.models import (
    AppSetting,
    GreetingRequest,
    GreetingVisit,
    PageEvent,
    Visitor,
    Wish,
)
from backend.app.services import gemini_wish_generator
from backend.app.services.gemini_wish_generator import GeminiGenerationError
from backend.app.services.visitor_analytics import VISITOR_ANALYTICS_SETTING
from werkzeug.security import generate_password_hash


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    ALLOWED_ORIGINS = ["http://localhost"]
    PUBLIC_BASE_URL = "https://happy-new-year.example"
    RATELIMIT_ENABLED = False


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def set_visitor_analytics(app, enabled):
    with app.app_context():
        setting = db.session.get(AppSetting, VISITOR_ANALYTICS_SETTING)
        if setting is None:
            setting = AppSetting(key=VISITOR_ANALYTICS_SETTING)
            db.session.add(setting)
        setting.value = "true" if enabled else "false"
        db.session.commit()


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_dua_catalog_includes_cited_arabic_and_meanings(client):
    response = client.get("/api/duas")

    assert response.status_code == 200
    result = response.get_json()
    assert [dua["reference"] for dua in result["duas"]] == [
        "Qur'an 2:201",
        "Qur'an 25:74",
        "Qur'an 3:8",
    ]
    assert all(dua["arabic"] for dua in result["duas"])
    assert all(set(dua["meanings"]) == {"en", "ha"} for dua in result["duas"])
    assert all(dua["source_url"].startswith("https://quran.com/") for dua in result["duas"])
    assert "paraphrases" in result["sourceNote"]


def test_create_and_get_wish(client):
    response = client.post("/api/wishes", json={
        "senderName":"Aisha",
        "recipientName":"Maryam",
        "recipientCategory":"family",
        "language":"en",
        "wishCategory":"blessings",
        "personalMessage":"I am grateful for you.",
        "generatedMessage":"Dear Maryam, may 2027 bring blessings."
    })
    assert response.status_code == 201
    public_id = response.get_json()["publicId"]
    assert len(public_id) == 32

    fetched = client.get(f"/api/wishes/{public_id}")
    assert fetched.status_code == 200
    assert fetched.get_json()["recipientName"] == "Maryam"
    assert fetched.get_json()["generatedMessage"] == "Dear Maryam, may 2027 bring blessings."


def test_greeting_creation_is_reported_and_idempotent(client, app):
    request_id = str(uuid.uuid4())
    payload = {
        "senderName": "Aisha & Sam",
        "recipientName": "Maryam",
        "recipientCategory": "mother",
        "language": "en",
        "wishCategory": "blessings",
        "personalMessage": "",
        "generatedMessage": "Chosen card\nMay your year be bright, Maryam.",
        "cardNumber": 4,
        "requestId": request_id,
    }

    created = client.post("/api/wishes", json=payload)
    retried = client.post("/api/wishes", json=payload)

    assert created.status_code == 201
    assert retried.status_code == 200
    assert retried.get_json()["publicId"] == created.get_json()["publicId"]
    with app.app_context():
        wishes = db.session.scalars(db.select(Wish)).all()
        assert len(wishes) == 1
        assert len(db.session.scalars(db.select(GreetingRequest)).all()) == 1
        assert wishes[0].sender_name == "Aisha &amp; Sam"
        assert wishes[0].recipient_name == "Maryam"
        assert wishes[0].recipient_category == "mother"
        assert wishes[0].selected_card_number == 4
        assert wishes[0].generated_message == payload["generatedMessage"]
        assert wishes[0].greeting_url == f"/w/{created.get_json()['publicId']}"

    changed_payload = dict(payload, cardNumber=3)
    conflict = client.post("/api/wishes", json=changed_payload)
    assert conflict.status_code == 409


def test_recipient_visits_record_device_and_only_collect_ip_with_consent(
    client, app
):
    set_visitor_analytics(app, True)
    created = client.post("/api/wishes", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "mother",
        "language": "en",
        "wishCategory": "blessings",
        "personalMessage": "",
        "generatedMessage": "A chosen message.",
    })
    public_id = created.get_json()["publicId"]
    visit_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    anonymous_visitor_id = str(uuid.uuid4())
    visit_url = f"/api/wishes/{public_id}/visits"
    client.environ_base["REMOTE_ADDR"] = "198.51.100.24"

    visit = client.post(
        visit_url,
        json={
            "visitId": visit_id,
            "sessionId": session_id,
            "anonymousVisitorId": anonymous_visitor_id,
        },
        headers={
            "User-Agent": (
                "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
                "Mobile/15E148 Safari/604.1"
            )
        },
    )
    retry = client.post(
        visit_url,
        json={
            "visitId": visit_id,
            "sessionId": session_id,
            "anonymousVisitorId": anonymous_visitor_id,
        },
    )
    declined = client.post(
        f"{visit_url}/{visit_id}/ip-consent",
        json={"consent": False},
    )

    assert visit.status_code == 201
    assert retry.status_code == 200
    assert declined.status_code == 400
    with app.app_context():
        visits = db.session.scalars(db.select(GreetingVisit)).all()
        assert len(visits) == 1
        assert visits[0].ip_address is None
        assert visits[0].device_type == "mobile"
        assert visits[0].browser == "Safari"
        assert visits[0].visitor_session_id == session_id

    consented = client.post(
        f"{visit_url}/{visit_id}/ip-consent",
        json={"consent": True},
    )
    assert consented.status_code == 200
    with app.app_context():
        visit_record = db.session.scalar(
            db.select(GreetingVisit).where(GreetingVisit.visit_id == visit_id)
        )
        assert visit_record.ip_address == "198.51.100.24"
        assert visit_record.ip_consent_at is not None

    second_visit_id = str(uuid.uuid4())
    second_visit = client.post(
        visit_url,
        json={
            "visitId": second_visit_id,
            "sessionId": session_id,
            "anonymousVisitorId": anonymous_visitor_id,
        },
    )
    assert second_visit.status_code == 201
    with app.app_context():
        assert db.session.scalar(
            db.select(db.func.count()).select_from(GreetingVisit)
        ) == 2

    page = client.get(f"/w/{public_id}")
    assert page.status_code == 200
    assert b"Decline IP collection" in page.data
    assert b"Allow IP for this visit" in page.data


def test_admin_analytics_and_csv_exports_are_protected_and_database_backed(
    client, app
):
    set_visitor_analytics(app, True)
    assert client.get("/api/admin/analytics").status_code == 401
    assert client.get("/api/admin/greetings.csv").status_code == 401
    assert client.get("/api/admin/visits.csv").status_code == 401

    created = client.post("/api/wishes", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "mother",
        "language": "en",
        "wishCategory": "blessings",
        "personalMessage": "",
        "generatedMessage": "Chosen greeting message.",
        "cardNumber": 2,
    })
    public_id = created.get_json()["publicId"]
    visit_id = str(uuid.uuid4())
    session_id = str(uuid.uuid4())
    client.environ_base["REMOTE_ADDR"] = "198.51.100.27"
    visit_response = client.post(
        f"/api/wishes/{public_id}/visits",
        json={
            "visitId": visit_id,
            "sessionId": session_id,
            "anonymousVisitorId": str(uuid.uuid4()),
        },
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0"
            )
        },
    )
    assert visit_response.status_code == 201
    assert client.post(
        f"/api/wishes/{public_id}/visits/{visit_id}/ip-consent",
        json={"consent": True},
    ).status_code == 200

    app.config["ADMIN_USERNAME"] = "admin"
    app.config["ADMIN_PASSWORD_HASH"] = generate_password_hash("test-password")
    login = client.post(
        "/api/admin/login",
        json={"username": "admin", "password": "test-password"},
    )
    assert login.status_code == 200

    analytics = client.get("/api/admin/analytics").get_json()
    assert analytics["totals"]["wishes"] == 1
    assert analytics["totals"]["recipientVisits"] == 1
    assert analytics["totals"]["uniqueGreetingLinksOpened"] == 1
    assert analytics["totals"]["uniqueVisitorSessions"] == 1
    assert analytics["popularCategories"] == [{"category": "mother", "count": 1}]
    assert analytics["greetingsByDate"][0]["count"] == 1

    greeting_export = client.get("/api/admin/greetings.csv")
    greeting_rows = list(csv.reader(StringIO(greeting_export.get_data(as_text=True))))
    assert greeting_export.headers["Content-Disposition"].startswith("attachment;")
    assert greeting_rows[0] == [
        "Greeting ID",
        "Created At",
        "Sender Name",
        "Recipient Name",
        "Relationship Category",
        "Selected Card Number",
        "Selected Message",
        "Greeting URL",
    ]
    assert greeting_rows[1][0] == public_id
    assert greeting_rows[1][2:7] == [
        "Aisha",
        "Maryam",
        "mother",
        "2",
        "Chosen greeting message.",
    ]
    assert greeting_rows[1][7] == f"https://happy-new-year.example/w/{public_id}"

    visits_export = client.get("/api/admin/visits.csv")
    visit_rows = list(csv.reader(StringIO(visits_export.get_data(as_text=True))))
    assert visit_rows[0] == [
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
    ]
    assert visit_rows[1][0:2] == [visit_id, public_id]
    assert visit_rows[1][4:10] == [
        "Aisha",
        "Maryam",
        "198.51.100.27",
        "desktop",
        "Google Chrome",
        "Chosen greeting message.",
    ]


def test_admin_can_enable_and_disable_visitor_analytics(client, app):
    created = client.post("/api/wishes", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "mother",
        "language": "en",
        "wishCategory": "blessings",
        "personalMessage": "",
        "generatedMessage": "Chosen greeting message.",
    })
    public_id = created.get_json()["publicId"]
    visit_url = f"/api/wishes/{public_id}/visits"
    visit_payload = {
        "visitId": str(uuid.uuid4()),
        "sessionId": str(uuid.uuid4()),
        "anonymousVisitorId": str(uuid.uuid4()),
    }

    assert client.get("/api/visitor-analytics/status").get_json() == {
        "enabled": False
    }
    assert b'data-visit-tracking="false"' in client.get(
        f"/w/{public_id}"
    ).data
    assert client.post(visit_url, json=visit_payload).status_code == 403
    assert client.post(
        "/api/events",
        json={
            "anonymousVisitorId": str(uuid.uuid4()),
            "eventType": "homepage_visit",
            "pagePath": "/",
            "metadata": {},
        },
    ).status_code == 403
    with app.app_context():
        assert db.session.scalar(
            db.select(db.func.count()).select_from(GreetingVisit)
        ) == 0
        assert db.session.scalar(
            db.select(db.func.count()).select_from(PageEvent)
        ) == 0
        assert db.session.scalar(
            db.select(db.func.count()).select_from(Visitor)
        ) == 0

    assert client.put(
        "/api/admin/visitor-analytics",
        json={"enabled": True},
    ).status_code == 401
    app.config["ADMIN_USERNAME"] = "admin"
    app.config["ADMIN_PASSWORD_HASH"] = generate_password_hash("test-password")
    assert client.post(
        "/api/admin/login",
        json={"username": "admin", "password": "test-password"},
    ).status_code == 200
    enabled = client.put(
        "/api/admin/visitor-analytics",
        json={"enabled": True},
    )
    assert enabled.status_code == 200
    assert enabled.get_json()["enabled"] is True
    assert b'data-visit-tracking="true"' in client.get(
        f"/w/{public_id}"
    ).data
    assert client.post(visit_url, json=visit_payload).status_code == 201

    disabled = client.put(
        "/api/admin/visitor-analytics",
        json={"enabled": False},
    )
    assert disabled.status_code == 200
    assert disabled.get_json()["enabled"] is False
    assert client.get("/api/visitor-analytics/status").get_json() == {
        "enabled": False
    }
    assert b'data-visit-tracking="false"' in client.get(
        f"/w/{public_id}"
    ).data
    assert client.post(
        visit_url,
        json={**visit_payload, "visitId": str(uuid.uuid4())},
    ).status_code == 403
    assert client.post(
        "/api/events",
        json={
            "anonymousVisitorId": str(uuid.uuid4()),
            "eventType": "homepage_visit",
            "pagePath": "/",
            "metadata": {},
        },
    ).status_code == 403
    assert client.post(
        f"{visit_url}/{visit_payload['visitId']}/ip-consent",
        json={"consent": True},
    ).status_code == 403
    with app.app_context():
        assert db.session.scalar(
            db.select(db.func.count()).select_from(GreetingVisit)
        ) == 1
        assert db.session.scalar(
            db.select(db.func.count()).select_from(PageEvent)
        ) == 0


def test_csv_export_escapes_spreadsheet_formulas():
    from backend.app.routes.api import _csv_safe

    assert _csv_safe("=1+1") == "'=1+1"
    assert _csv_safe("  @SUM(A1:A2)") == "'  @SUM(A1:A2)"


def test_personalized_wish_renders_escaped_user_content(client):
    response = client.post("/api/wishes", json={
        "senderName":"<script>alert(1)</script>",
        "recipientName":"<img src=x>",
        "recipientCategory":"family",
        "language":"en",
        "wishCategory":"blessings",
        "personalMessage":"",
        "generatedMessage":"<script>alert(2)</script>"
    })
    assert response.status_code == 201

    public_id = response.get_json()["publicId"]
    page = client.get(f"/w/{public_id}")

    assert page.status_code == 200
    assert b'id="welcome-stage"' in page.data
    assert b'id="envelope"' in page.data
    assert b'id="wish-reveal"' in page.data
    assert b'id="continue-to-letter"' in page.data
    assert b"{{welcome_message}}" not in page.data
    assert page.data.index(b'id="welcome-stage"') < page.data.index(b'id="envelope"')
    assert b'id="audio-toggle"' in page.data
    assert b'data-visit-tracking="false"' in page.data
    assert b'id="welcome-audio"' in page.data
    assert b'id="letter-audio"' in page.data
    assert b"Play celebration sound" not in page.data
    assert b"&lt;script&gt;alert(2)&lt;/script&gt;" in page.data
    assert b"<script>" not in page.data


def test_branding_footer_is_present_without_exposing_backend_credentials(client):
    created = client.post("/api/wishes", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "friend",
        "language": "en",
        "wishCategory": "blessings",
        "personalMessage": "",
        "generatedMessage": "A chosen message.",
    })
    public_id = created.get_json()["publicId"]
    pages = [
        client.get("/"),
        client.get("/create"),
        client.get(f"/w/{public_id}"),
    ]

    for page in pages:
        assert page.status_code == 200
        assert b"POWERED BY" in page.data
        assert b"CODEX CYBERSQUAD" in page.data

    frontend_script = client.get("/js/wish-page.js")
    assert frontend_script.status_code == 200


def test_personalized_wish_has_unique_open_graph_metadata_and_png(client):
    response = client.post("/api/wishes", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "mother",
        "language": "en",
        "wishCategory": "personal_dua",
        "personalMessage": "",
        "generatedMessage": "A Gentle New Beginning\nMay this year bring you peace, Maryam. With love, Aisha.",
    })
    public_id = response.get_json()["publicId"]

    page = client.get(f"/w/{public_id}")
    assert page.status_code == 200
    assert f'property="og:title" content="A special New Year 2027 wish for Maryam"'.encode() in page.data
    assert b'property="og:description"' in page.data
    assert b'property="og:type" content="website"' in page.data
    assert f'property="og:url" content="https://happy-new-year.example/w/{public_id}"'.encode() in page.data
    assert f'property="og:image" content="https://happy-new-year.example/w/{public_id}/preview.png"'.encode() in page.data
    assert b'data-recipient-category="mother"' in page.data
    assert b'name="twitter:card" content="summary_large_image"' in page.data
    assert b"not a verified religious quotation" in page.data

    refreshed_page = client.get(f"/w/{public_id}?v=refresh-2")
    assert f'og:url" content="https://happy-new-year.example/w/{public_id}?v=refresh-2"'.encode() in refreshed_page.data
    assert f'og:image" content="https://happy-new-year.example/w/{public_id}/preview.png?v=refresh-2"'.encode() in refreshed_page.data

    image = client.get(f"/w/{public_id}/preview.png")
    assert image.status_code == 200
    assert image.mimetype == "image/png"
    assert image.headers["Cache-Control"] == "public, max-age=86400"
    assert Image.open(BytesIO(image.data)).size == (1200, 630)


def test_open_graph_metadata_escapes_names(client):
    response = client.post("/api/wishes", json={
        "senderName": 'Aisha "Test"',
        "recipientName": "<Maryam>",
        "recipientCategory": "mother",
        "language": "en",
        "wishCategory": "personal_dua",
        "personalMessage": "",
        "generatedMessage": "A Warm New Year\nMay your year be bright.",
    })
    public_id = response.get_json()["publicId"]
    page = client.get(f"/w/{public_id}")

    assert b'&lt;Maryam&gt;' in page.data
    assert b'<Maryam>' not in page.data
    assert b'Aisha &quot;Test&quot;' in page.data
    assert b'data-recipient-category="mother"' in page.data


@pytest.mark.parametrize("category", [
    "loved_one", "family", "father", "mother", "friend", "brother",
    "sister", "mentor", "teacher", "colleague", "general",
])
def test_category_preview_images_are_generated(client, category):
    response = client.post("/api/wishes", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": category,
        "language": "en",
        "wishCategory": "blessings",
        "personalMessage": "",
        "generatedMessage": "A Warm New Year\nMay your year be bright.",
    })
    public_id = response.get_json()["publicId"]
    page = client.get(f"/w/{public_id}")
    image = client.get(f"/w/{public_id}/preview.png")

    assert f'data-recipient-category="{category}"'.encode() in page.data
    assert image.status_code == 200
    assert Image.open(BytesIO(image.data)).size == (1200, 630)


def test_create_page_starts_with_categories_and_only_two_name_fields(client):
    response = client.get("/create")

    assert response.status_code == 200
    assert b'data-category="father"' in response.data
    assert b'data-category="teacher"' in response.data
    assert b'name="senderName"' in response.data
    assert b'name="recipientName"' in response.data
    assert b'name="personalMessage"' not in response.data
    assert b"Verified Quranic duas" not in response.data
    assert b'id="wish-category"' in response.data
    assert b'id="custom-instructions"' in response.data


def test_specific_relationship_category_is_accepted(client):
    response = client.post("/api/wishes", json={
        "senderName":"Aisha",
        "recipientName":"Maryam",
        "recipientCategory":"mother",
        "language":"en",
        "wishCategory":"blessings",
        "personalMessage":"",
        "generatedMessage":"May the new year bring you peace."
    })

    assert response.status_code == 201


def test_generate_wishes_returns_six_distinct_relationship_aware_messages(client):
    response = client.post("/api/wishes/generate", json={
        "senderName":"Aisha",
        "recipientName":"Maryam",
        "recipientCategory":"mother",
        "language":"en"
    })

    assert response.status_code == 200
    wishes = response.get_json()["wishes"]
    assert len(wishes) == 6
    assert len({wish["message"] for wish in wishes}) == 6
    assert len({wish["title"] for wish in wishes}) == 6
    assert len({wish["style"] for wish in wishes}) == 6
    assert response.get_json()["source"] == "local"
    assert all("Maryam" in wish["message"] and "Aisha" in wish["message"] for wish in wishes)
    assert all("care and kindness" in wish["message"] for wish in wishes)
    assert "useful knowledge" in wishes[2]["message"]


def test_generate_wishes_uses_valid_gemini_output(client, monkeypatch):
    expected_wishes = [
        {
            "title": title,
            "message": message,
        }
        for title, message in [
            ("A Bright Beginning", "As this bright new year begins, Maryam, may joy find you. Aisha is sending you love and wishing you peace."),
            ("A Quiet Hope", "With every sunrise ahead, Maryam, may your hopes grow stronger. Aisha wishes you lasting happiness and calm."),
            ("A Joyful Toast", "Here is to fresh adventures, Maryam, and to laughter filling your days. Aisha sends warm wishes for a wonderful year."),
            ("A Gentle Promise", "Through each changing season, Maryam, may kindness and courage stay beside you. Aisha hopes your year is full of good things."),
            ("A Golden Memory", "Remember all the good you carry, Maryam, and let it light your next steps. Aisha wishes you a beautiful year ahead."),
            ("A Bold New Chapter", "Step into this new chapter, Maryam, with confidence and an open heart. Aisha is cheering you on toward a joyful year."),
        ]
    ]
    response_body = {
        "interaction": {
            "status": "completed",
            "steps": [{
                "type": "model_output",
                "content": [{
                    "type": "text",
                    "text": json.dumps({"wishes": expected_wishes}),
                }],
            }],
        }
    }

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps(response_body).encode("utf-8")

    def fake_urlopen(request, timeout):
        assert request.full_url == (
            "https://generativelanguage.googleapis.com/v1beta/interactions"
        )
        assert timeout == 12
        assert "test-api-key" not in request.full_url
        request_payload = json.loads(request.data.decode("utf-8"))
        assert request_payload["response_format"]["mime_type"] == "application/json"
        prompt = json.loads(request_payload["input"])
        assert prompt["desired_wish_or_prayer"] == "personal_dua"
        assert prompt["custom_instructions"] == "Keep the personal prayer hopeful."
        assert "six genuinely distinct" in request_payload["system_instruction"]
        return FakeResponse()

    client.application.config["GEMINI_API_KEY"] = "test-api-key"
    monkeypatch.setattr(gemini_wish_generator, "urlopen", fake_urlopen)

    response = client.post("/api/wishes/generate", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "mother",
        "wishCategory": "personal_dua",
        "customInstructions": "Keep the personal prayer hopeful.",
        "language": "en",
    })

    assert response.status_code == 200
    cards = response.get_json()["wishes"]
    assert response.get_json()["source"] == "gemini"
    assert [wish["message"] for wish in cards] == [
        wish["message"] for wish in expected_wishes
    ]
    assert [wish["title"] for wish in cards] == [
        wish["title"] for wish in expected_wishes
    ]
    assert len({wish["message"] for wish in cards}) == 6
    assert len({wish["title"] for wish in cards}) == 6
    assert all(wish["id"] == f"en-{index}" for index, wish in enumerate(cards, 1))
    assert all(wish["theme"] for wish in cards)
    assert all(wish["style"] for wish in cards)


def test_generate_wishes_falls_back_when_gemini_times_out(client, monkeypatch):
    def timeout(*_args, **_kwargs):
        raise TimeoutError("request timed out")

    client.application.config["GEMINI_API_KEY"] = "test-api-key"
    monkeypatch.setattr(gemini_wish_generator, "urlopen", timeout)

    response = client.post("/api/wishes/generate", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "general",
        "language": "en",
    })

    assert response.status_code == 200
    assert response.get_json()["source"] == "local"
    wishes = response.get_json()["wishes"]
    assert len(wishes) == 6
    assert wishes[0]["message"].startswith(
        "Dear Maryam, I am glad to celebrate this new year with you."
    )
    assert "May 2027 bring you steady blessings" in wishes[0]["message"]


def test_generate_wishes_falls_back_on_invalid_gemini_response(client, monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps({
                "status": "completed",
                "steps": [{
                    "type": "model_output",
                    "content": [{
                        "type": "text",
                        "text": json.dumps({"wishes": [{"title": "Short", "message": "Only one message"}]}),
                    }],
                }],
            }).encode("utf-8")

    client.application.config["GEMINI_API_KEY"] = "test-api-key"
    monkeypatch.setattr(
        gemini_wish_generator,
        "urlopen",
        lambda *_args, **_kwargs: FakeResponse(),
    )

    response = client.post("/api/wishes/generate", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "general",
        "language": "en",
    })

    assert response.status_code == 200
    assert len(response.get_json()["wishes"]) == 6
    assert "May 2027 bring you steady blessings" in (
        response.get_json()["wishes"][0]["message"]
    )


def test_custom_wish_requires_instructions(client):
    response = client.post("/api/wishes/generate", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "friend",
        "wishCategory": "custom",
        "language": "en",
    })

    assert response.status_code == 400
    assert "custom wish or supplication request" in response.get_json()["error"]


def test_gemini_rejects_wishes_in_the_wrong_language():
    wishes = [
        {
            "title": f"Bright Hope {index}",
            "message": message,
        }
        for index, message in enumerate([
            "As the new year begins, Maryam, may joy arrive; Aisha is wishing you peace.",
            "With every sunrise, Maryam, may hope grow; Aisha is sending warm wishes.",
            "Here is to a bright year, Maryam; Aisha hopes happiness follows you.",
            "Through every season, Maryam, may you thrive; Aisha is cheering you on.",
            "Remember your strength, Maryam; Aisha wishes you a year full of joy.",
            "Step into tomorrow, Maryam; Aisha hopes your new year is wonderful.",
        ], 1)
    ]

    with pytest.raises(GeminiGenerationError, match="wrong language"):
        gemini_wish_generator._validate_wishes(
            json.dumps({"wishes": wishes}),
            "Aisha",
            "Maryam",
            "ha",
        )


def test_gemini_rejects_religious_references():
    wishes = [
        {
            "title": f"Bright Hope {index}",
            "message": f"According to the Quran, Maryam, this year brings joy {index}; Aisha sends love and wishes you a happy year.",
        }
        for index in range(1, 7)
    ]

    with pytest.raises(GeminiGenerationError, match="invalid wish"):
        gemini_wish_generator._validate_wishes(
            json.dumps({"wishes": wishes}),
            "Aisha",
            "Maryam",
            "en",
        )


def test_gemini_rejects_near_duplicate_messages():
    wishes = [
        {
            "title": f"Different Title {index}",
            "message": (
                f"{opening}, Maryam, may your wonderful new year bring lasting "
                "joy, success, happiness, peace, laughter, hope, courage, "
                "health, prosperity, kindness, warmth, and countless good "
                "moments. Aisha is wishing you every beautiful blessing."
            ),
        }
        for index, opening in enumerate([
            "As the new year begins",
            "When the new year begins",
            "While the new year begins",
            "Because the new year begins",
            "Although the new year begins",
            "Since the new year begins",
        ], 1)
    ]

    with pytest.raises(GeminiGenerationError, match="duplicate wishes"):
        gemini_wish_generator._validate_wishes(
            json.dumps({"wishes": wishes}),
            "Aisha",
            "Maryam",
            "en",
        )


def test_gemini_allows_original_personal_supplication_without_religious_claims():
    wishes = [
        {
            "title": title,
            "message": message,
        }
        for title, message in [
            ("A Bright Beginning", "As this year opens, Maryam, I offer an original personal prayer for peace and hope. Aisha is wishing you well."),
            ("A Quiet Hope", "With every sunrise, Maryam, may this personal supplication bring comfort and kindness. Aisha sends you love."),
            ("A Joyful Toast", "Here is to your hopes, Maryam; may this original prayer bring you calm and strength. Aisha is cheering you on."),
            ("A Gentle Promise", "Through each new season, Maryam, may your personal prayer for goodness be met with peace. Aisha wishes you joy."),
            ("A Golden Memory", "Remember your inner strength, Maryam, and carry this personal supplication for hope with you. Aisha sends warm wishes."),
            ("A Bold New Chapter", "Step into tomorrow, Maryam, with this original personal prayer for happiness. Aisha hopes your year shines."),
        ]
    ]

    cards = gemini_wish_generator._validate_wishes(
        json.dumps({"wishes": wishes}),
        "Aisha",
        "Maryam",
        "en",
    )

    assert len(cards) == 6
    assert len({card["title"] for card in cards}) == 6
    assert all("original" in card["message"] or "personal" in card["message"] for card in cards)


@pytest.mark.parametrize("language", ["en", "ha", "ar"])
def test_generate_wishes_supports_all_languages(client, language):
    response = client.post("/api/wishes/generate", json={
        "senderName":"Aisha",
        "recipientName":"Maryam",
        "recipientCategory":"general",
        "language":language
    })

    assert response.status_code == 200
    wishes = response.get_json()["wishes"]
    assert len(wishes) == 6
    assert len({wish["message"] for wish in wishes}) == 6


def test_invalid_wish_rejected(client):
    response = client.post("/api/wishes", json={
        "senderName":"",
        "recipientName":"Maryam",
        "recipientCategory":"unknown",
        "language":"en",
        "wishCategory":"success",
        "generatedMessage":"Test"
    })
    assert response.status_code == 400


def test_goal_submission(client):
    response = client.post("/api/goals", json={
        "name":"Hassan",
        "mainGoal":"Learn software engineering",
        "skillsToLearn":"Python",
        "habitsToDevelop":"Daily planning",
        "personalCommitment":"Practice consistently"
    })
    assert response.status_code == 201
