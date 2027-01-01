import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from backend.app import create_app
from backend.app.extensions import db
from backend.app.services import gemini_wish_generator, occasion_greetings
from backend.app.services.gemini_wish_generator import GeminiGenerationError


class OccasionTestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    ALLOWED_ORIGINS = ["http://localhost"]
    OCCASION_COUNTRY = "NG"
    OCCASION_TIMEZONE = "Africa/Lagos"
    OCCASION_HOLIDAY_API_URL = ""
    OCCASION_HIJRI_API_URL = ""
    GEMINI_API_KEY = ""


@pytest.fixture()
def app():
    app = create_app(OccasionTestConfig)
    with app.app_context():
        db.create_all()
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture(autouse=True)
def clear_provider_cache():
    with occasion_greetings._CACHE_LOCK:
        occasion_greetings._CACHE.clear()


def test_new_year_welcome_uses_local_nigeria_date_and_time(app):
    with app.app_context():
        result = occasion_greetings.build_welcome(
            "Aisha",
            "Ibrahim",
            "friend",
            datetime(2027, 1, 1, 8, 30, tzinfo=ZoneInfo("Africa/Lagos")),
        )

    assert result["occasion"] == "New Year's Day"
    assert result["occasion_source"] == "maintained-fallback"
    assert result["local_date"] == "2027-01-01"
    assert result["local_time"] == "08:30"
    assert result["timezone"] == "Africa/Lagos"
    assert "Good morning, Aisha!" in result["message"]
    assert "Happy New Year 2027!" in result["message"]


@pytest.mark.parametrize(
    ("hour", "expected"),
    [
        (8, "Good morning, Maryam!"),
        (13, "Good afternoon, Maryam!"),
        (18, "Good evening, Maryam!"),
        (22, "A peaceful night to you, Maryam!"),
    ],
)
def test_ordinary_day_welcome_uses_local_time_period(app, hour, expected):
    with app.app_context():
        result = occasion_greetings.build_welcome(
            "Maryam",
            "Aisha",
            "mother",
            datetime(2027, 7, 14, hour, 0, tzinfo=ZoneInfo("Africa/Lagos")),
        )

    assert result["occasion"] is None
    assert expected in result["message"]
    assert "special message waiting" in result["message"]


def test_public_holiday_provider_supplies_nigerian_democracy_day(app, monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps([{
                "date": "2027-06-12",
                "localName": "Democracy Day",
                "name": "Democracy Day",
                "types": ["Public"],
            }]).encode("utf-8")

    def fake_urlopen(request, timeout):
        assert request.full_url == "https://holidays.test/2027/NG"
        assert timeout == 2.5
        return FakeResponse()

    monkeypatch.setattr(occasion_greetings, "urlopen", fake_urlopen)
    app.config["OCCASION_HOLIDAY_API_URL"] = "https://holidays.test/{year}/{country}"

    with app.app_context():
        result = occasion_greetings.build_welcome(
            "Aisha",
            "Ibrahim",
            "family",
            datetime(2027, 6, 12, 9, 0, tzinfo=ZoneInfo("Africa/Lagos")),
        )

    assert result["occasion"] == "Nigeria Democracy Day"
    assert result["occasion_source"] == "public-holiday-calendar"
    assert "Happy Nigeria Democracy Day!" in result["message"]


def test_nigerian_mothers_day_fallback_uses_mothering_sunday(app):
    with app.app_context():
        result = occasion_greetings.build_welcome(
            "Aisha",
            "Ibrahim",
            "family",
            datetime(2027, 3, 7, 10, 0, tzinfo=ZoneInfo("Africa/Lagos")),
        )

    assert result["occasion"] == "Mother's Day"
    assert result["occasion_source"] == "maintained-fallback"


def test_eid_is_detected_only_from_hijri_calendar_provider(app, monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return json.dumps({
                "code": 200,
                "data": {"hijri": {"day": "1", "month": {"number": 10}}},
            }).encode("utf-8")

    def fake_urlopen(request, timeout):
        assert request.full_url == (
            "https://hijri.test/15-03-2027?country=NG"
        )
        return FakeResponse()

    monkeypatch.setattr(occasion_greetings, "urlopen", fake_urlopen)
    app.config["OCCASION_HIJRI_API_URL"] = (
        "https://hijri.test/{date}?country={country}"
    )

    with app.app_context():
        result = occasion_greetings.build_welcome(
            "Muhammad",
            "Aisha",
            "friend",
            datetime(2027, 3, 15, 10, 0, tzinfo=ZoneInfo("Africa/Lagos")),
        )

    assert result["occasion"] == "Eid al-Fitr"
    assert result["occasion_source"] == "aladhan-hijri-calendar"
    assert "Eid Mubarak!" in result["message"]


def test_verified_occasion_and_local_time_are_passed_to_gemini(app, monkeypatch):
    received = {}

    def fake_generate_gemini_welcome(**kwargs):
        received.update(kwargs)
        return "Good morning, Aisha! Happy New Year's Day! Wishing you joy and peace."

    monkeypatch.setattr(
        occasion_greetings,
        "generate_gemini_welcome",
        fake_generate_gemini_welcome,
    )
    app.config["GEMINI_API_KEY"] = "test-key"

    with app.app_context():
        result = occasion_greetings.build_welcome(
            "Aisha",
            "Ibrahim",
            "friend",
            datetime(2027, 1, 1, 8, 30, tzinfo=ZoneInfo("Africa/Lagos")),
        )

    assert received["occasion"] == "New Year's Day"
    assert received["local_date"] == "2027-01-01"
    assert received["local_time"] == "08:30"
    assert received["timezone_name"] == "Africa/Lagos"
    assert received["time_period"] == "morning"
    assert result["message"] == (
        "Good morning, Aisha! Happy New Year's Day! Wishing you joy and peace."
    )


def test_gemini_welcome_uses_verified_context_and_time_specific_greeting(monkeypatch):
    welcome = (
        "Good morning, Aisha! Happy New Year's Day! May today bring you "
        "peace, fresh hope, and many reasons to smile."
    )
    response_body = {
        "interaction": {
            "status": "completed",
            "steps": [{
                "type": "model_output",
                "content": [{
                    "type": "text",
                    "text": json.dumps({"welcome": welcome}),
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
        assert request.get_header("X-goog-api-key") == "test-key"
        assert timeout == 4
        request_payload = json.loads(request.data.decode("utf-8"))
        prompt = json.loads(request_payload["input"])
        assert prompt["verified_occasion"] == "New Year's Day"
        assert prompt["local_date"] == "2027-01-01"
        assert prompt["time_period"] == "morning"
        return FakeResponse()

    monkeypatch.setattr(gemini_wish_generator, "urlopen", fake_urlopen)
    result = gemini_wish_generator.generate_gemini_welcome(
        recipient_name="Aisha",
        sender_name="Ibrahim",
        relationship="friend",
        occasion="New Year's Day",
        local_date="2027-01-01",
        local_time="08:30",
        timezone_name="Africa/Lagos",
        time_period="morning",
        api_key="test-key",
        model="gemini-test",
        timeout=4,
    )

    assert result == welcome


def test_provider_failure_uses_known_gregorian_fallback(app, monkeypatch):
    def provider_timeout(*_args, **_kwargs):
        raise TimeoutError("calendar provider timeout")

    monkeypatch.setattr(occasion_greetings, "urlopen", provider_timeout)
    app.config["OCCASION_HOLIDAY_API_URL"] = "https://holidays.test/{year}/{country}"
    app.config["OCCASION_HIJRI_API_URL"] = (
        "https://hijri.test/{date}?country={country}"
    )

    with app.app_context():
        result = occasion_greetings.build_welcome(
            "Aisha",
            "Ibrahim",
            "friend",
            datetime(2027, 1, 1, 8, 30, tzinfo=ZoneInfo("Africa/Lagos")),
        )

    assert result["occasion"] == "New Year's Day"
    assert result["occasion_source"] == "maintained-fallback"
    assert "Happy New Year 2027!" in result["message"]
