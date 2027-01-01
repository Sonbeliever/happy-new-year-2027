from backend.app import create_app
from flask_migrate import upgrade


def main():
    app = create_app()
    with app.app_context():
        upgrade(directory="migrations")
    print("Database migrations applied.")


if __name__ == "__main__":
    main()
