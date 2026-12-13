from datetime import date, datetime
import logging
from typing import Optional
from app.extensions import cache, db
from app.logging_config import log_event
from app.models import Employee, LeaveRequest, VALID_STATUSES

logger = logging.getLogger("api.leaves.service")


class ValidationError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ForbiddenError(Exception):
    def __init__(self, message: str, status_code: int = 403):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class NotFoundError(Exception):
    def __init__(self, message: str, status_code: int = 404):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_iso_date(value: object, field_name: str) -> date:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} is required and must be a valid YYYY-MM-DD date.")
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidationError(f"{field_name} must be in YYYY-MM-DD format.") from exc


def _validate_leave_fields(
    leave_type: object,
    start_date_raw: object,
    end_date_raw: object,
    reason: object,
) -> tuple[str, date, date, str]:
    if not isinstance(leave_type, str) or not leave_type.strip():
        raise ValidationError("leave_type is required.")
    if not isinstance(reason, str) or not reason.strip():
        raise ValidationError("reason is required.")

    start_dt = _parse_iso_date(start_date_raw, "start_date")
    end_dt = _parse_iso_date(end_date_raw, "end_date")

    if end_dt < start_dt:
        raise ValidationError("end_date must be on or after start_date.")

    return leave_type.strip(), start_dt, end_dt, reason.strip()


def invalidate_leave_caches(employee_id: int) -> None:
    cache.delete("leaves:admin:all")
    cache.delete(f"leaves:employee:{employee_id}")


def list_leaves_for_user(
    user: Employee,
    status_filter: Optional[str] = None,
    employee_id_filter: Optional[str] = None,
    start_date_filter: Optional[str] = None,
    end_date_filter: Optional[str] = None,
) -> list[dict]:
    if status_filter and status_filter not in VALID_STATUSES:
        raise ValidationError(f"Invalid status filter. Allowed: {', '.join(VALID_STATUSES)}.")

    if user.role == "Admin":
        cache_key = "leaves:admin:all"
        cached_items = cache.get(cache_key)
        if cached_items is None:
            records = LeaveRequest.query.order_by(LeaveRequest.created_at.desc(), LeaveRequest.id.desc()).all()
            cached_items = [r.to_dict() for r in records]
            cache.set(cache_key, cached_items)
        items = list(cached_items)
    else:
        cache_key = f"leaves:employee:{user.id}"
        cached_items = cache.get(cache_key)
        if cached_items is None:
            records = (
                LeaveRequest.query.filter_by(employee_id=user.id)
                .order_by(LeaveRequest.created_at.desc(), LeaveRequest.id.desc())
                .all()
            )
            cached_items = [r.to_dict() for r in records]
            cache.set(cache_key, cached_items)
        items = list(cached_items)

    if status_filter:
        items = [item for item in items if item["status"] == status_filter]

    if user.role == "Admin" and employee_id_filter:
        try:
            emp_id_int = int(employee_id_filter)
            items = [item for item in items if item["employee_id"] == emp_id_int]
        except ValueError as exc:
            raise ValidationError("employee_id filter must be an integer.") from exc

    if start_date_filter:
        parsed_start = _parse_iso_date(start_date_filter, "start_date")
        items = [item for item in items if date.fromisoformat(item["start_date"]) >= parsed_start]

    if end_date_filter:
        parsed_end = _parse_iso_date(end_date_filter, "end_date")
        items = [item for item in items if date.fromisoformat(item["end_date"]) <= parsed_end]

    return items


def create_leave_request(user: Employee, payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be valid JSON.")

    leave_type, start_dt, end_dt, reason = _validate_leave_fields(
        payload.get("leave_type"),
        payload.get("start_date"),
        payload.get("end_date"),
        payload.get("reason"),
    )

    leave = LeaveRequest(
        employee_id=user.id,
        leave_type=leave_type,
        start_date=start_dt,
        end_date=end_dt,
        reason=reason,
        status="Pending",
        admin_comment=None,
    )
    db.session.add(leave)
    db.session.commit()
    invalidate_leave_caches(user.id)

    log_event(
        logger,
        logging.INFO,
        "LEAVE_CREATED",
        "Leave request created.",
        actor_id=user.id,
        role=user.role,
        leave_id=leave.id,
        detail={"leave_type": leave.leave_type, "status": leave.status},
    )
    return leave.to_dict()


def get_leave_for_user(user: Employee, leave_id: int) -> dict:
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        raise NotFoundError("Leave request not found.")
    if user.role != "Admin" and leave.employee_id != user.id:
        log_event(
            logger,
            logging.WARNING,
            "LEAVE_OWNERSHIP_VIOLATION",
            "Employee attempted to view another employee's leave request.",
            actor_id=user.id,
            role=user.role,
            leave_id=leave.id,
        )
        raise ForbiddenError("You do not have permission to view this leave request.")
    return leave.to_dict()


def update_pending_leave(user: Employee, leave_id: int, payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be valid JSON.")

    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        raise NotFoundError("Leave request not found.")

    if leave.employee_id != user.id:
        log_event(
            logger,
            logging.WARNING,
            "LEAVE_UPDATE_OWNERSHIP_VIOLATION",
            "User attempted to update a leave request they do not own.",
            actor_id=user.id,
            role=user.role,
            leave_id=leave.id,
        )
        raise ForbiddenError("You can only edit your own leave requests.")

    if leave.status != "Pending":
        raise ValidationError(f"Cannot edit a leave request that is already {leave.status}.")

    leave_type = payload.get("leave_type", leave.leave_type)
    start_date_raw = payload.get("start_date", leave.start_date.isoformat())
    end_date_raw = payload.get("end_date", leave.end_date.isoformat())
    reason = payload.get("reason", leave.reason)

    clean_type, clean_start, clean_end, clean_reason = _validate_leave_fields(
        leave_type, start_date_raw, end_date_raw, reason
    )

    leave.leave_type = clean_type
    leave.start_date = clean_start
    leave.end_date = clean_end
    leave.reason = clean_reason

    db.session.commit()
    invalidate_leave_caches(user.id)

    log_event(
        logger,
        logging.INFO,
        "LEAVE_UPDATED",
        "Pending leave request updated.",
        actor_id=user.id,
        role=user.role,
        leave_id=leave.id,
    )
    return leave.to_dict()


def cancel_pending_leave(user: Employee, leave_id: int) -> None:
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        raise NotFoundError("Leave request not found.")

    if leave.employee_id != user.id:
        log_event(
            logger,
            logging.WARNING,
            "LEAVE_CANCEL_OWNERSHIP_VIOLATION",
            "User attempted to cancel another employee's leave request.",
            actor_id=user.id,
            role=user.role,
            leave_id=leave.id,
        )
        raise ForbiddenError("You can only cancel your own leave requests.")

    if leave.status != "Pending":
        raise ValidationError(f"Cannot cancel a leave request that is already {leave.status}.")

    owner_id = leave.employee_id
    db.session.delete(leave)
    db.session.commit()
    invalidate_leave_caches(owner_id)

    log_event(
        logger,
        logging.INFO,
        "LEAVE_CANCELLED",
        "Pending leave request cancelled and deleted.",
        actor_id=user.id,
        role=user.role,
        leave_id=leave_id,
    )


def decide_leave_request(admin_user: Employee, leave_id: int, payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be valid JSON.")

    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        raise NotFoundError("Leave request not found.")

    if leave.status != "Pending":
        raise ValidationError(
            f"Decision locked: leave request is already {leave.status} and cannot be changed."
        )

    decision = payload.get("status")
    if decision not in ("Approved", "Rejected"):
        raise ValidationError("Decision status must be either 'Approved' or 'Rejected'.")

    comment = payload.get("admin_comment")
    if comment is not None and not isinstance(comment, str):
        raise ValidationError("admin_comment must be a string.")

    leave.status = decision
    leave.admin_comment = comment.strip() if isinstance(comment, str) and comment.strip() else None

    db.session.commit()
    invalidate_leave_caches(leave.employee_id)

    log_event(
        logger,
        logging.INFO,
        f"LEAVE_{decision.upper()}",
        f"Leave request {decision.lower()} by administrator.",
        actor_id=admin_user.id,
        role=admin_user.role,
        leave_id=leave.id,
        detail={"target_employee_id": leave.employee_id, "status": decision},
    )
    return leave.to_dict()
