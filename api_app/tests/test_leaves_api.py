from app.extensions import db
from app.models import LeaveRequest


def test_create_and_list_own_leave_request(client, users):
    headers = {"Authorization": f"Bearer {users['emp_one_token']}"}
    create_resp = client.post(
        "/api/leaves",
        headers=headers,
        json={
            "leave_type": "Earned",
            "start_date": "2027-01-10",
            "end_date": "2027-01-12",
            "reason": "Planned trip",
            "status": "Approved",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.get_json()["leave"]
    assert created["status"] == "Pending"
    assert created["employee_id"] == users["emp_one"].id

    list_resp = client.get("/api/leaves", headers=headers)
    assert list_resp.status_code == 200
    leaves = list_resp.get_json()["leaves"]
    assert len(leaves) == 1
    assert leaves[0]["id"] == created["id"]


def test_reject_missing_fields_and_invalid_date_range(client, users):
    headers = {"Authorization": f"Bearer {users['emp_one_token']}"}

    missing_resp = client.post(
        "/api/leaves",
        headers=headers,
        json={"leave_type": "Casual", "start_date": "2027-01-10"},
    )
    assert missing_resp.status_code == 400

    invalid_dates_resp = client.post(
        "/api/leaves",
        headers=headers,
        json={
            "leave_type": "Casual",
            "start_date": "2027-01-15",
            "end_date": "2027-01-12",
            "reason": "Date order error",
        },
    )
    assert invalid_dates_resp.status_code == 400


def test_employee_can_update_and_cancel_own_pending_leave(client, users, sample_leaves):
    headers = {"Authorization": f"Bearer {users['emp_one_token']}"}
    leave_id = sample_leaves["bob_leave"].id

    patch_resp = client.patch(
        f"/api/leaves/{leave_id}",
        headers=headers,
        json={"reason": "Updated family travel"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.get_json()["leave"]["reason"] == "Updated family travel"

    del_resp = client.delete(f"/api/leaves/{leave_id}", headers=headers)
    assert del_resp.status_code == 200
    assert db.session.get(LeaveRequest, leave_id) is None
