import pytest
from backend.app import create_app
from backend.app.extensions import db


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    ALLOWED_ORIGINS = ["http://localhost"]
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


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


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
    assert b"&lt;script&gt;alert(2)&lt;/script&gt;" in page.data
    assert b"<script>" not in page.data


def test_create_page_starts_with_categories_and_only_two_name_fields(client):
    response = client.get("/create")

    assert response.status_code == 200
    assert b'data-category="father"' in response.data
    assert b'data-category="teacher"' in response.data
    assert b'name="senderName"' in response.data
    assert b'name="recipientName"' in response.data
    assert b'name="personalMessage"' not in response.data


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
    assert all("Maryam" in wish["message"] and "Aisha" in wish["message"] for wish in wishes)
    assert all("care and kindness" in wish["message"] for wish in wishes)
    assert "useful knowledge" in wishes[2]["message"]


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
