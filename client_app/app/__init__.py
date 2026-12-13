from datetime import timedelta
import logging
from pathlib import Path
from flask import Flask
from app.config import ClientConfig
from app.logging_config import configure_client_logging, log_client_event
from app.routes import client_bp

logger = logging.getLogger("client.app")
CLIENT_ROOT = Path(__file__).resolve().parent.parent


def create_app(config_class=ClientConfig) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(CLIENT_ROOT / "templates"),
        static_folder=str(CLIENT_ROOT / "static"),
    )
    app.config.from_object(config_class)
    app.permanent_session_lifetime = timedelta(hours=4)

    configure_client_logging(app)
    app.register_blueprint(client_bp)

    log_client_event(
        logger,
        logging.INFO,
        "CLIENT_STARTUP",
        "Flask Client application initialized.",
        detail={"api_base_url": app.config.get("API_BASE_URL")},
    )
    return app
