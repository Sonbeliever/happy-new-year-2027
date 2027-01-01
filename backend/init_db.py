from backend.app import create_app
from backend.app.extensions import db


def main():
    app = create_app()
    with app.app_context():
        db.create_all()
    print("Database tables checked; missing tables were created.")


if __name__ == "__main__":
    main()
