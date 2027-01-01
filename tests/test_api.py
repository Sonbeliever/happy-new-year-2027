import json

import pytest
from backend.app import create_app
from backend.app.extensions import db
from backend.app.services import gemini_wish_generator
from backend.app.services.gemini_wish_generator import GeminiGenerationError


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
    assert b'id="dua-list"' in response.data
    assert b'/js/dua-catalog.js' in response.data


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


def test_generate_wishes_uses_valid_gemini_output(client, monkeypatch):
    messages = [
        f"Maryam, may this unique year {index} bring joy, and Aisha is wishing you well."
        for index in range(1, 7)
    ]
    response_body = {
        "interaction": {
            "status": "completed",
            "steps": [{
                "type": "model_output",
                "content": [{
                    "type": "text",
                    "text": json.dumps({"messages": messages}),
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
        assert "do not include religious quotations" in request_payload["system_instruction"]
        return FakeResponse()

    client.application.config["GEMINI_API_KEY"] = "test-api-key"
    monkeypatch.setattr(gemini_wish_generator, "urlopen", fake_urlopen)

    response = client.post("/api/wishes/generate", json={
        "senderName": "Aisha",
        "recipientName": "Maryam",
        "recipientCategory": "mother",
        "language": "en",
    })

    assert response.status_code == 200
    wishes = response.get_json()["wishes"]
    assert [wish["message"] for wish in wishes] == messages
    assert all(wish["id"] == f"en-{index}" for index, wish in enumerate(wishes, 1))
    assert all(wish["theme"] for wish in wishes)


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
                        "text": json.dumps({"messages": ["Only one message"]}),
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


def test_gemini_rejects_wishes_in_the_wrong_language():
    messages = [
        f"Maryam, may your year {index} bring joy, Aisha is wishing you well."
        for index in range(1, 7)
    ]

    with pytest.raises(GeminiGenerationError, match="wrong language"):
        gemini_wish_generator._validate_messages(
            json.dumps({"messages": messages}),
            "Aisha",
            "Maryam",
            "ha",
        )


def test_gemini_rejects_religious_references():
    messages = [
        f"Maryam, Allah grant joy in the year {index}; Aisha is wishing you well."
        for index in range(1, 7)
    ]

    with pytest.raises(GeminiGenerationError, match="religious content"):
        gemini_wish_generator._validate_messages(
            json.dumps({"messages": messages}),
            "Aisha",
            "Maryam",
            "en",
        )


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
