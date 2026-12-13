from app.extensions import cache, db
from app.models import LeaveRequest


def test_admin_can_create_employee_and_employee_cannot(client, users):
    emp_headers = {"Authorization": f"Bearer {users['emp_one_token']}"}
    admin_headers = {"Authorization": f"Bearer {users['admin_token']}"}

    forbidden_resp = client.post(
        "/api/users",
        headers=emp_headers,
        json={
            "full_name": "Unauthorized New Hire",
            "email": "newhire@company.local",
            "password": "Password@123",
            "role": "Employee",
        },
    )
    assert forbidden_resp.status_code == 403

    created_resp = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "full_name": "New Hire",
            "email": "newhire@company.local",
            "password": "Password@123",
            "role": "Employee",
        },
    )
    assert created_resp.status_code == 201
    created_user = created_resp.get_json()["user"]
    assert created_user["email"] == "newhire@company.local"
    assert created_user["role"] == "Employee"
    assert "password_hash" not in created_user


def test_employee_cache_invalidated_and_isolated_by_user(client, users, sample_leaves):
    emp_one_headers = {"Authorization": f"Bearer {users['emp_one_token']}"}
    emp_two_headers = {"Authorization": f"Bearer {users['emp_two_token']}"}

    r1 = client.get("/api/leaves", headers=emp_one_headers)
    assert r1.status_code == 200
    emp_one_cache_key = f"leaves:employee:{users['emp_one'].id}"
    assert cache.get(emp_one_cache_key) is not None

    r2 = client.get("/api/leaves", headers=emp_two_headers)
    assert r2.status_code == 200
    assert all(item["employee_id"] == users["emp_two"].id for item in r2.get_json()["leaves"])

    created = client.post(
        "/api/leaves",
        headers=emp_one_headers,
        json={
            "leave_type": "Casual",
            "start_date": "2027-03-10",
            "end_date": "2027-03-11",
            "reason": "Family event",
        },
    )
    assert created.status_code == 201
    assert cache.get(emp_one_cache_key) is None

    refreshed = client.get("/api/leaves", headers=emp_one_headers)
    assert refreshed.status_code == 200
    assert any(item["reason"] == "Family event" for item in refreshed.get_json()["leaves"])


def test_invalid_decision_status_rejected_without_altering_record(client, users, sample_leaves):
    admin_headers = {"Authorization": f"Bearer {users['admin_token']}"}
    pending_leave = LeaveRequest.query.filter_by(status="Pending").first()
    assert pending_leave is not None

    resp = client.patch(
        f"/api/leaves/{pending_leave.id}/decision",
        headers=admin_headers,
        json={"status": "Maybe", "admin_comment": "Invalid decision"},
    )
    assert resp.status_code == 400
    stored = db.session.get(LeaveRequest, pending_leave.id)
    assert stored.status == "Pending"
