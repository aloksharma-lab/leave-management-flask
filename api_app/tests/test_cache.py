from app.extensions import cache


def test_cache_populated_and_invalidated_after_mutation(client, users, sample_leaves):
    emp_headers = {"Authorization": f"Bearer {users['emp_one_token']}"}
    admin_headers = {"Authorization": f"Bearer {users['admin_token']}"}

    first_get = client.get("/api/leaves", headers=admin_headers)
    assert first_get.status_code == 200
    assert first_get.get_json()["count"] == 2
    assert cache.get("leaves:admin:all") is not None

    post_resp = client.post(
        "/api/leaves",
        headers=emp_headers,
        json={
            "leave_type": "Sick",
            "start_date": "2027-02-01",
            "end_date": "2027-02-02",
            "reason": "Flu recovery",
        },
    )
    assert post_resp.status_code == 201
    assert cache.get("leaves:admin:all") is None

    second_get = client.get("/api/leaves", headers=admin_headers)
    assert second_get.status_code == 200
    assert second_get.get_json()["count"] == 3
    assert any(item["reason"] == "Flu recovery" for item in second_get.get_json()["leaves"])
