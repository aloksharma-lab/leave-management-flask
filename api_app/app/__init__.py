import logging
from flask import Flask, jsonify
from app.config import BaseConfig
from app.extensions import cache, db
from app.logging_config import configure_logging, log_event
from app.models import Employee
from app.routes import auth_bp, leaves_bp, users_bp

logger = logging.getLogger("api.app")


def seed_initial_admin(app: Flask) -> None:
    admin_email = app.config["SEED_ADMIN_EMAIL"].strip().lower()
    admin_password = app.config["SEED_ADMIN_PASSWORD"]
    admin_name = app.config["SEED_ADMIN_NAME"]

    existing = Employee.query.filter_by(email=admin_email).first()
    if not existing:
        admin = Employee(
            full_name=admin_name,
            email=admin_email,
            role="Admin",
            is_active=True,
        )
        admin.set_password(admin_password)
        db.session.add(admin)
        db.session.commit()
        log_event(
            logger,
            logging.INFO,
            "ADMIN_SEEDED",
            "Seeded default administrator account.",
            actor_id=admin.id,
            role="Admin",
            detail={"email": admin.email},
        )


def create_app(config_class=BaseConfig) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    configure_logging(app)

    db.init_app(app)
    cache.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(leaves_bp)
    app.register_blueprint(users_bp)

    @app.errorhandler(404)
    def handle_404(_err):
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(405)
    def handle_405(_err):
        return jsonify({"error": "Method not allowed."}), 405

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        log_event(
            logger,
            logging.ERROR,
            "UNHANDLED_EXCEPTION",
            "Unhandled server error occurred.",
            exc_info=exc,
        )
        return jsonify({"error": "An internal server error occurred."}), 500

    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING"):
            seed_initial_admin(app)

    log_event(
        logger,
        logging.INFO,
        "APP_STARTUP",
        "Flask Leave API initialized.",
        detail={
            "testing": bool(app.config.get("TESTING")),
            "cache_type": app.config.get("CACHE_TYPE"),
            "cache_ttl": app.config.get("CACHE_DEFAULT_TIMEOUT"),
        },
    )
    return app
