def test_valid_login_issues_token_and_me_endpoint(client, users):
    resp = client.post(
        "/api/auth/login",
        json={"email": "bob.emp@test.local", "password": "EmpPass!123"},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert "access_token" in body
    assert body["user"]["email"] == "bob.emp@test.local"
    assert body["user"]["role"] == "Employee"
    assert "password_hash" not in body["user"]

    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.get_json()["user"]["id"] == users["emp_one"].id


def test_invalid_login_rejected_with_401(client, users):
    resp = client.post(
        "/api/auth/login",
        json={"email": "bob.emp@test.local", "password": "WrongPassword!"},
    )
    assert resp.status_code == 401
    assert "access_token" not in resp.get_json()


def test_missing_token_rejected_on_protected_route(client):
    resp = client.get("/api/leaves")
    assert resp.status_code == 401
