import logging
from flask import Blueprint, g, jsonify, request
from app.auth import auth_required, issue_access_token
from app.logging_config import log_event
from app.models import Employee

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")
logger = logging.getLogger("api.auth.routes")


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = data.get("email", "")
    password = data.get("password", "")

    if not isinstance(email, str) or not email.strip() or not isinstance(password, str) or not password:
        log_event(
            logger,
            logging.WARNING,
            "LOGIN_FAILED",
            "Login attempt with missing email or password.",
            detail="missing_credentials",
        )
        return jsonify({"error": "Email and password are required."}), 400

    normalized_email = email.strip().lower()
    user = Employee.query.filter_by(email=normalized_email).first()

    if not user or not user.is_active or not user.check_password(password):
        log_event(
            logger,
            logging.WARNING,
            "LOGIN_FAILED",
            "Invalid login credentials.",
            actor_id=user.id if user else None,
            detail={"email": normalized_email},
        )
        return jsonify({"error": "Invalid email or password."}), 401

    token = issue_access_token(user)
    log_event(
        logger,
        logging.INFO,
        "LOGIN_SUCCESS",
        "User authenticated successfully.",
        actor_id=user.id,
        role=user.role,
        detail={"email": user.email},
    )
    return jsonify(
        {
            "access_token": token,
            "token_type": "Bearer",
            "user": user.to_safe_dict(),
        }
    ), 200


@auth_bp.get("/me")
@auth_required
def me():
    user: Employee = g.current_user
    return jsonify({"user": user.to_safe_dict()}), 200
