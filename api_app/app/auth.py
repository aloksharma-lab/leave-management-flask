from datetime import datetime, timedelta, timezone
from functools import wraps
import logging
import jwt
from flask import current_app, g, jsonify, request
from app.extensions import db
from app.logging_config import log_event
from app.models import Employee

logger = logging.getLogger("api.auth")


class AuthError(Exception):
    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def issue_access_token(employee: Employee) -> str:
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=current_app.config["JWT_ACCESS_TOKEN_EXPIRES_MINUTES"])
    payload = {
        "sub": str(employee.id),
        "role": employee.role,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    token = jwt.encode(
        payload,
        current_app.config["JWT_SECRET_KEY"],
        algorithm=current_app.config["JWT_ALGORITHM"],
    )
    return token if isinstance(token, str) else token.decode("utf-8")


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            current_app.config["JWT_SECRET_KEY"],
            algorithms=[current_app.config["JWT_ALGORITHM"]],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("Access token has expired.", 401) from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError("Invalid access token.", 401) from exc


def _extract_bearer_token() -> str:
    auth_header = request.headers.get("Authorization", "").strip()
    if not auth_header:
        raise AuthError("Missing Authorization header.", 401)
    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise AuthError("Malformed Bearer token.", 401)
    return parts[1]


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            token = _extract_bearer_token()
            payload = decode_access_token(token)
            user_id = int(payload["sub"])
            user = db.session.get(Employee, user_id)
            if not user or not user.is_active:
                log_event(
                    logger,
                    logging.WARNING,
                    "AUTH_TOKEN_REJECTED",
                    "Token referenced inactive or missing user.",
                    actor_id=user_id,
                    detail="inactive_or_missing_user",
                )
                return jsonify({"error": "Authentication failed."}), 401
            g.current_user = user
            g.token_payload = payload
        except AuthError as exc:
            log_event(
                logger,
                logging.WARNING,
                "AUTH_TOKEN_INVALID",
                exc.message,
                detail="token_validation_failed",
            )
            return jsonify({"error": exc.message}), exc.status_code
        except (ValueError, KeyError):
            return jsonify({"error": "Invalid token claims."}), 401

        return fn(*args, **kwargs)

    return wrapper


def roles_required(*allowed_roles: str):
    def decorator(fn):
        @wraps(fn)
        @auth_required
        def wrapper(*args, **kwargs):
            user: Employee = g.current_user
            if user.role not in allowed_roles:
                log_event(
                    logger,
                    logging.WARNING,
                    "AUTHZ_DENIED",
                    f"Role '{user.role}' denied access to endpoint requiring {allowed_roles}.",
                    actor_id=user.id,
                    role=user.role,
                    detail={"path": request.path, "method": request.method},
                )
                return jsonify({"error": "Forbidden: insufficient permissions."}), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator
