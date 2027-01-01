import os
from flask import Flask, send_from_directory
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from backend.app.extensions import db, migrate, limiter
from backend.config import Config


def create_app(config_class=Config):
    app = Flask(
        __name__,
        static_folder="../../frontend",
        static_url_path=""
    )
    app.config.from_object(config_class)
    if app.config.get("APP_ENV") == "production":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    CORS(app, resources={r"/api/*": {"origins": app.config["ALLOWED_ORIGINS"]}})

    from backend.app.routes.main import main_bp
    from backend.app.routes.api import api_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)

    return app
