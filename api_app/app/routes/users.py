import logging
from flask import Blueprint, g, jsonify, request
from app.auth import roles_required
from app.extensions import db
from app.logging_config import log_event
from app.models import Employee, VALID_ROLES

users_bp = Blueprint("users", __name__, url_prefix="/api/users")
logger = logging.getLogger("api.users.routes")


@users_bp.get("")
@roles_required("Admin")
def list_users():
    employees = Employee.query.order_by(Employee.id.asc()).all()
    return jsonify({"users": [emp.to_safe_dict() for emp in employees]}), 200


@users_bp.post("")
@roles_required("Admin")
def create_user():
    admin_user: Employee = g.current_user
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be valid JSON."}), 400

    full_name = data.get("full_name", "")
    email = data.get("email", "")
    password = data.get("password", "")
    role = data.get("role", "Employee")

    if not isinstance(full_name, str) or not full_name.strip():
        return jsonify({"error": "full_name is required."}), 400
    if not isinstance(email, str) or "@" not in email.strip():
        return jsonify({"error": "A valid email address is required."}), 400
    if not isinstance(password, str) or len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400
    if not isinstance(role, str) or role not in VALID_ROLES:
        return jsonify({"error": f"Role must be one of: {', '.join(VALID_ROLES)}."}), 400

    normalized_email = email.strip().lower()
    if Employee.query.filter_by(email=normalized_email).first():
        return jsonify({"error": "An account with this email already exists."}), 400

    new_emp = Employee(
        full_name=full_name.strip(),
        email=normalized_email,
        role=role,
        is_active=True,
    )
    new_emp.set_password(password)
    db.session.add(new_emp)
    db.session.commit()

    log_event(
        logger,
        logging.INFO,
        "USER_CREATED",
        "Administrator created user account.",
        actor_id=admin_user.id,
        role=admin_user.role,
        detail={"created_user_id": new_emp.id, "role": new_emp.role},
    )
    return jsonify({"user": new_emp.to_safe_dict(), "message": "User account created."}), 201
