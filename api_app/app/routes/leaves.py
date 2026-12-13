import logging
from flask import Blueprint, g, jsonify, request
from app.auth import auth_required, roles_required
from app.models import Employee
from app.services.leave_service import (
    ForbiddenError,
    NotFoundError,
    ValidationError,
    cancel_pending_leave,
    create_leave_request,
    decide_leave_request,
    get_leave_for_user,
    list_leaves_for_user,
    update_pending_leave,
)

leaves_bp = Blueprint("leaves", __name__, url_prefix="/api/leaves")
logger = logging.getLogger("api.leaves.routes")


@leaves_bp.get("")
@auth_required
def get_leaves():
    user: Employee = g.current_user
    try:
        items = list_leaves_for_user(
            user=user,
            status_filter=request.args.get("status"),
            employee_id_filter=request.args.get("employee_id"),
            start_date_filter=request.args.get("start_date"),
            end_date_filter=request.args.get("end_date"),
        )
        return jsonify({"leaves": items, "count": len(items)}), 200
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@leaves_bp.post("")
@roles_required("Employee")
def post_leave():
    user: Employee = g.current_user
    payload = request.get_json(silent=True)
    try:
        created = create_leave_request(user, payload)
        return jsonify({"leave": created, "message": "Leave request submitted."}), 201
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@leaves_bp.get("/<int:leave_id>")
@auth_required
def get_single_leave(leave_id: int):
    user: Employee = g.current_user
    try:
        item = get_leave_for_user(user, leave_id)
        return jsonify({"leave": item}), 200
    except NotFoundError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    except ForbiddenError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@leaves_bp.put("/<int:leave_id>")
@leaves_bp.patch("/<int:leave_id>")
@roles_required("Employee")
def update_leave(leave_id: int):
    user: Employee = g.current_user
    payload = request.get_json(silent=True)
    try:
        updated = update_pending_leave(user, leave_id, payload)
        return jsonify({"leave": updated, "message": "Leave request updated."}), 200
    except NotFoundError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    except ForbiddenError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@leaves_bp.delete("/<int:leave_id>")
@roles_required("Employee")
def delete_leave(leave_id: int):
    user: Employee = g.current_user
    try:
        cancel_pending_leave(user, leave_id)
        return jsonify({"message": "Leave request cancelled."}), 200
    except NotFoundError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    except ForbiddenError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code


@leaves_bp.patch("/<int:leave_id>/decision")
@roles_required("Admin")
def decide_leave(leave_id: int):
    admin_user: Employee = g.current_user
    payload = request.get_json(silent=True)
    try:
        updated = decide_leave_request(admin_user, leave_id, payload)
        return jsonify({"leave": updated, "message": f"Leave request {updated['status'].lower()}."}), 200
    except NotFoundError as exc:
        return jsonify({"error": exc.message}), exc.status_code
    except ValidationError as exc:
        return jsonify({"error": exc.message}), exc.status_code
