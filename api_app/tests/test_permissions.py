from app.extensions import db
from app.models import LeaveRequest


def test_employee_cannot_view_another_employees_leave_by_id(client, users, sample_leaves):
    headers = {"Authorization": f"Bearer {users['emp_one_token']}"}
    other_id = sample_leaves["charlie_leave"].id

    resp = client.get(f"/api/leaves/{other_id}", headers=headers)
    assert resp.status_code == 403


def test_employee_list_only_returns_own_requests(client, users, sample_leaves):
    headers = {"Authorization": f"Bearer {users['emp_one_token']}"}
    resp = client.get("/api/leaves", headers=headers)
    assert resp.status_code == 200
    items = resp.get_json()["leaves"]
    assert len(items) == 1
    assert items[0]["employee_id"] == users["emp_one"].id


def test_employee_cannot_approve_or_reject_leave(client, users, sample_leaves):
    headers = {"Authorization": f"Bearer {users['emp_one_token']}"}
    leave_id = sample_leaves["bob_leave"].id

    resp = client.patch(
        f"/api/leaves/{leave_id}/decision",
        headers=headers,
        json={"status": "Approved", "admin_comment": "Self approve"},
    )
    assert resp.status_code == 403
    stored = db.session.get(LeaveRequest, leave_id)
    assert stored.status == "Pending"


def test_admin_can_view_all_and_approve_pending_leave_and_lock_decision(client, users, sample_leaves):
    admin_headers = {"Authorization": f"Bearer {users['admin_token']}"}
    leave_id = sample_leaves["bob_leave"].id

    all_resp = client.get("/api/leaves", headers=admin_headers)
    assert all_resp.status_code == 200
    assert all_resp.get_json()["count"] == 2

    approve_resp = client.patch(
        f"/api/leaves/{leave_id}/decision",
        headers=admin_headers,
        json={"status": "Approved", "admin_comment": "Enjoy your time off"},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.get_json()["leave"]["status"] == "Approved"

    second_resp = client.patch(
        f"/api/leaves/{leave_id}/decision",
        headers=admin_headers,
        json={"status": "Rejected", "admin_comment": "Changed mind"},
    )
    assert second_resp.status_code == 400
