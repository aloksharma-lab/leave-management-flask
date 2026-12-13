import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class ClientConfig:
    SECRET_KEY = os.environ.get("CLIENT_SECRET_KEY", "dev-only-client-secret-change-in-prod")
    API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:5001").rstrip("/")
    API_TIMEOUT_SECONDS = float(os.environ.get("API_TIMEOUT_SECONDS", "10"))

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"

    LOG_DIR = Path(os.environ.get("CLIENT_LOG_DIR", BASE_DIR.parent / "logs"))
    LOG_LEVEL = os.environ.get("CLIENT_LOG_LEVEL", "INFO")


class ClientTestConfig(ClientConfig):
    TESTING = True
    WTF_CSRF_ENABLED = False
