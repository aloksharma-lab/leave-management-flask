import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class BaseConfig:
    SECRET_KEY = os.environ.get("API_SECRET_KEY", "dev-only-api-secret-change-in-prod")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-jwt-secret-change-in-prod")
    JWT_ALGORITHM = "HS256"
    JWT_ACCESS_TOKEN_EXPIRES_MINUTES = int(os.environ.get("JWT_EXPIRES_MINUTES", "60"))

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "API_DATABASE_URL", f"sqlite:///{BASE_DIR / 'leave_api.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    CACHE_TYPE = os.environ.get("CACHE_TYPE", "SimpleCache")
    CACHE_DEFAULT_TIMEOUT = int(os.environ.get("CACHE_TTL_SECONDS", "60"))

    LOG_DIR = Path(os.environ.get("API_LOG_DIR", BASE_DIR.parent / "logs"))
    LOG_LEVEL = os.environ.get("API_LOG_LEVEL", "INFO")

    SEED_ADMIN_EMAIL = os.environ.get("SEED_ADMIN_EMAIL", "admin@company.local")
    SEED_ADMIN_PASSWORD = os.environ.get("SEED_ADMIN_PASSWORD", "Admin@12345")
    SEED_ADMIN_NAME = os.environ.get("SEED_ADMIN_NAME", "System Administrator")


class TestConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    CACHE_TYPE = "SimpleCache"
    CACHE_DEFAULT_TIMEOUT = 60
    JWT_ACCESS_TOKEN_EXPIRES_MINUTES = 30
