import hmac
import logging
import secrets
from functools import wraps
from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
import requests
from app.logging_config import log_client_event

client_bp = Blueprint("client", __name__)
logger = logging.getLogger("client.routes")


def _get_or_create_csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(32)
        session["csrf_token"] = token
    return token


def _validate_csrf() -> bool:
    if current_app.config.get("WTF_CSRF_ENABLED") is False:
        return True
    expected = session.get("csrf_token", "")
    provided = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token") or ""
    if not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided)


def _api_request(method: str, path: str, *, json_payload=None, params=None):
    token = session.get("api_token")
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    url = f"{current_app.config['API_BASE_URL']}{path}"
    timeout = current_app.config.get("API_TIMEOUT_SECONDS", 10)
    return requests.request(
        method=method,
        url=url,
        json=json_payload,
        params=params,
        headers=headers,
        timeout=timeout,
    )


def _handle_expired_or_unauthorized(resp):
    if resp.status_code == 401:
        user_id = (session.get("user") or {}).get("id")
        session.clear()
        log_client_event(
            logger,
            logging.WARNING,
            "SESSION_TOKEN_EXPIRED",
            "API token rejected/expired; cleared client session.",
            actor_id=user_id,
        )
        return jsonify({"error": "Session expired. Please sign in again.", "redirect": url_for("client.login_page")}), 401
    return None


def page_login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("api_token") or not session.get("user"):
            return redirect(url_for("client.login_page"))
        return fn(*args, **kwargs)

    return wrapper


def ajax_login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("api_token") or not session.get("user"):
            return jsonify({"error": "Authentication required.", "redirect": url_for("client.login_page")}), 401
        return fn(*args, **kwargs)

    return wrapper


@client_bp.app_context_processor
def inject_globals():
    return {
        "csrf_token": _get_or_create_csrf_token(),
        "current_user": session.get("user"),
    }


@client_bp.get("/")
def index():
    user = session.get("user")
    if not session.get("api_token") or not user:
        return redirect(url_for("client.login_page"))
    if user.get("role") == "Admin":
        return redirect(url_for("client.admin_dashboard"))
    return redirect(url_for("client.employee_dashboard"))


@client_bp.get("/login")
def login_page():
    if session.get("api_token") and session.get("user"):
        return redirect(url_for("client.index"))
    return render_template("login.html")


@client_bp.post("/ajax/login")
def ajax_login():
    if not _validate_csrf():
        return jsonify({"error": "Invalid CSRF token."}), 403

    payload = request.get_json(silent=True) or {}
    email = payload.get("email", "")
    password = payload.get("password", "")

    try:
        resp = requests.post(
            f"{current_app.config['API_BASE_URL']}/api/auth/login",
            json={"email": email, "password": password},
            timeout=current_app.config.get("API_TIMEOUT_SECONDS", 10),
        )
    except requests.RequestException as exc:
        log_client_event(logger, logging.ERROR, "API_UNREACHABLE", "Failed to reach API during login.", exc_info=exc)
        return jsonify({"error": "Unable to connect to authentication service."}), 503

    data = resp.json() if resp.content else {}
    if resp.status_code != 200 or "access_token" not in data:
        log_client_event(
            logger,
            logging.WARNING,
            "CLIENT_LOGIN_FAILED",
            "Login failed via client AJAX.",
            detail={"status_code": resp.status_code},
        )
        return jsonify({"error": data.get("error", "Invalid credentials.")}), resp.status_code if resp.status_code in (400, 401) else 401

    session.clear()
    session["api_token"] = data["access_token"]
    session["user"] = data.get("user", {})
    session["csrf_token"] = secrets.token_hex(32)
    session.permanent = True

    user = session["user"]
    log_client_event(
        logger,
        logging.INFO,
        "CLIENT_LOGIN_SUCCESS",
        "Client session established.",
        actor_id=user.get("id"),
        detail={"role": user.get("role")},
    )
    target = url_for("client.admin_dashboard") if user.get("role") == "Admin" else url_for("client.employee_dashboard")
    return jsonify({"message": "Login successful.", "user": user, "redirect": target}), 200


@client_bp.post("/logout")
@client_bp.post("/ajax/logout")
def logout():
    if request.method == "POST" and not _validate_csrf():
        return jsonify({"error": "Invalid CSRF token."}), 403

    user = session.get("user") or {}
    actor_id = user.get("id")
    session.clear()
    log_client_event(logger, logging.INFO, "CLIENT_LOGOUT", "User logged out and session cleared.", actor_id=actor_id)

    if request.path.endswith("/ajax/logout") or request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"message": "Logged out.", "redirect": url_for("client.login_page")}), 200
    return redirect(url_for("client.login_page"))


@client_bp.get("/dashboard")
@page_login_required
def employee_dashboard():
    user = session.get("user")
    if user.get("role") == "Admin":
        return redirect(url_for("client.admin_dashboard"))
    return render_template("employee_dashboard.html")


@client_bp.get("/admin")
@page_login_required
def admin_dashboard():
    user = session.get("user")
    if user.get("role") != "Admin":
        return redirect(url_for("client.employee_dashboard"))
    return render_template("admin_dashboard.html")


@client_bp.get("/ajax/leaves")
@ajax_login_required
def ajax_list_leaves():
    params = {
        k: v
        for k, v in {
            "status": request.args.get("status"),
            "employee_id": request.args.get("employee_id"),
            "start_date": request.args.get("start_date"),
            "end_date": request.args.get("end_date"),
        }.items()
        if v
    }
    try:
        resp = _api_request("GET", "/api/leaves", params=params)
    except requests.RequestException as exc:
        log_client_event(logger, logging.ERROR, "API_REQUEST_FAILED", "Failed to fetch leaves.", exc_info=exc)
        return jsonify({"error": "Unable to load leave requests."}), 502

    expired_resp = _handle_expired_or_unauthorized(resp)
    if expired_resp:
        return expired_resp

    return jsonify(resp.json() if resp.content else {}), resp.status_code


@client_bp.post("/ajax/leaves")
@ajax_login_required
def ajax_create_leave():
    if not _validate_csrf():
        return jsonify({"error": "Invalid CSRF token."}), 403
    payload = request.get_json(silent=True) or {}
    try:
        resp = _api_request("POST", "/api/leaves", json_payload=payload)
    except requests.RequestException as exc:
        log_client_event(logger, logging.ERROR, "API_REQUEST_FAILED", "Failed to create leave.", exc_info=exc)
        return jsonify({"error": "Unable to submit leave request."}), 502

    expired_resp = _handle_expired_or_unauthorized(resp)
    if expired_resp:
        return expired_resp

    return jsonify(resp.json() if resp.content else {}), resp.status_code


@client_bp.put("/ajax/leaves/<int:leave_id>")
@client_bp.patch("/ajax/leaves/<int:leave_id>")
@ajax_login_required
def ajax_update_leave(leave_id: int):
    if not _validate_csrf():
        return jsonify({"error": "Invalid CSRF token."}), 403
    payload = request.get_json(silent=True) or {}
    try:
        resp = _api_request("PATCH", f"/api/leaves/{leave_id}", json_payload=payload)
    except requests.RequestException as exc:
        log_client_event(logger, logging.ERROR, "API_REQUEST_FAILED", "Failed to update leave.", exc_info=exc)
        return jsonify({"error": "Unable to update leave request."}), 502

    expired_resp = _handle_expired_or_unauthorized(resp)
    if expired_resp:
        return expired_resp

    return jsonify(resp.json() if resp.content else {}), resp.status_code


@client_bp.delete("/ajax/leaves/<int:leave_id>")
@ajax_login_required
def ajax_cancel_leave(leave_id: int):
    if not _validate_csrf():
        return jsonify({"error": "Invalid CSRF token."}), 403
    try:
        resp = _api_request("DELETE", f"/api/leaves/{leave_id}")
    except requests.RequestException as exc:
        log_client_event(logger, logging.ERROR, "API_REQUEST_FAILED", "Failed to cancel leave.", exc_info=exc)
        return jsonify({"error": "Unable to cancel leave request."}), 502

    expired_resp = _handle_expired_or_unauthorized(resp)
    if expired_resp:
        return expired_resp

    return jsonify(resp.json() if resp.content else {}), resp.status_code


@client_bp.patch("/ajax/leaves/<int:leave_id>/decision")
@ajax_login_required
def ajax_decide_leave(leave_id: int):
    if not _validate_csrf():
        return jsonify({"error": "Invalid CSRF token."}), 403
    payload = request.get_json(silent=True) or {}
    try:
        resp = _api_request("PATCH", f"/api/leaves/{leave_id}/decision", json_payload=payload)
    except requests.RequestException as exc:
        log_client_event(logger, logging.ERROR, "API_REQUEST_FAILED", "Failed to submit decision.", exc_info=exc)
        return jsonify({"error": "Unable to process leave decision."}), 502

    expired_resp = _handle_expired_or_unauthorized(resp)
    if expired_resp:
        return expired_resp

    return jsonify(resp.json() if resp.content else {}), resp.status_code


@client_bp.get("/ajax/users")
@ajax_login_required
def ajax_list_users():
    try:
        resp = _api_request("GET", "/api/users")
    except requests.RequestException as exc:
        log_client_event(logger, logging.ERROR, "API_REQUEST_FAILED", "Failed to fetch users.", exc_info=exc)
        return jsonify({"error": "Unable to load users."}), 502

    expired_resp = _handle_expired_or_unauthorized(resp)
    if expired_resp:
        return expired_resp

    return jsonify(resp.json() if resp.content else {}), resp.status_code


@client_bp.post("/ajax/users")
@ajax_login_required
def ajax_create_user():
    if not _validate_csrf():
        return jsonify({"error": "Invalid CSRF token."}), 403
    payload = request.get_json(silent=True) or {}
    try:
        resp = _api_request("POST", "/api/users", json_payload=payload)
    except requests.RequestException as exc:
        log_client_event(logger, logging.ERROR, "API_REQUEST_FAILED", "Failed to create user.", exc_info=exc)
        return jsonify({"error": "Unable to create user."}), 502

    expired_resp = _handle_expired_or_unauthorized(resp)
    if expired_resp:
        return expired_resp

    return jsonify(resp.json() if resp.content else {}), resp.status_code
