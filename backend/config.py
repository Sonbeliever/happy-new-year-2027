import os
from dotenv import load_dotenv

load_dotenv()


def normalize_database_url(database_url):
    if database_url.startswith("postgres://"):
        database_url = "postgresql://" + database_url[len("postgres://"):]
    if database_url.startswith("postgresql://"):
        database_url = "postgresql+psycopg://" + database_url[len("postgresql://"):]
    return database_url


APP_ENV = os.getenv("APP_ENV", "development").lower()
secret_key = os.getenv("SECRET_KEY")
if not secret_key:
    if APP_ENV == "production":
        raise RuntimeError("SECRET_KEY must be set in production")
    secret_key = "development-only-change-me"


class Config:
    APP_ENV = APP_ENV
    SECRET_KEY = secret_key
    SQLALCHEMY_DATABASE_URI = normalize_database_url(
        os.getenv("DATABASE_URL", "sqlite:///new_year.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
    ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH")
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://localhost:5000").rstrip("/")
    ALLOWED_ORIGINS = [
        origin.strip()
        for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5000").split(",")
        if origin.strip()
    ]
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() in {
        "1", "true", "yes"
    }
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-helium").strip() or "gemini-helium"
    GEMINI_TIMEOUT_SECONDS = 12
    WELCOME_GEMINI_TIMEOUT_SECONDS = float(
        os.getenv("WELCOME_GEMINI_TIMEOUT_SECONDS", "4")
    )
    OCCASION_COUNTRY = os.getenv("OCCASION_COUNTRY", "NG").strip().upper() or "NG"
    OCCASION_TIMEZONE = (
        os.getenv("OCCASION_TIMEZONE", "Africa/Lagos").strip() or "Africa/Lagos"
    )
    OCCASION_HOLIDAY_API_URL = os.getenv(
        "OCCASION_HOLIDAY_API_URL",
        "https://date.nager.at/api/v3/PublicHolidays/{year}/{country}",
    )
    OCCASION_HIJRI_API_URL = os.getenv(
        "OCCASION_HIJRI_API_URL",
        "https://api.aladhan.com/v1/gToH/{date}?country={country}&method=3",
    )
