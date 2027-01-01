import sqlalchemy as sa
from flask_migrate import upgrade

from backend.app import create_app
from backend.app.extensions import db


class MigrationTestConfig:
    TESTING = True
    SECRET_KEY = "migration-test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    ALLOWED_ORIGINS = ["http://localhost"]
    RATELIMIT_ENABLED = False


def test_initial_migration_adds_analytics_without_losing_existing_greetings():
    app = create_app(MigrationTestConfig)
    with app.app_context():
        with db.engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE wishes ("
                "id INTEGER PRIMARY KEY, "
                "public_id VARCHAR(32) NOT NULL UNIQUE)"
            )
            connection.exec_driver_sql(
                "CREATE TABLE visitors (id INTEGER PRIMARY KEY)"
            )
            connection.exec_driver_sql(
                "INSERT INTO wishes (id, public_id) VALUES (17, 'existing-greeting')"
            )

        upgrade(directory="migrations")

        inspector = sa.inspect(db.engine)
        assert {
            "app_settings",
            "greeting_requests",
            "greeting_visits",
            "wishes",
            "visitors",
        }.issubset(set(inspector.get_table_names()))
        wish_columns = {
            column["name"] for column in inspector.get_columns("wishes")
        }
        assert {"selected_card_number", "greeting_url"}.issubset(wish_columns)

        with db.engine.connect() as connection:
            existing_wish = connection.execute(
                sa.text(
                    "SELECT id, public_id, greeting_url "
                    "FROM wishes WHERE id = 17"
                )
            ).one()
        assert existing_wish == (17, "existing-greeting", "/w/existing-greeting")
