from unittest.mock import MagicMock, patch


def test_unauthenticated_user_redirected_from_dashboard_and_denied_ajax(client):
    page_resp = client.get("/dashboard")
    assert page_resp.status_code == 302
    assert "/login" in page_resp.headers["Location"]

    ajax_resp = client.get("/ajax/leaves")
    assert ajax_resp.status_code == 401


def test_login_sets_session_and_logout_clears_session(client):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = b'{"access_token":"mock-jwt-token","user":{"id":2,"full_name":"Bob","email":"bob@test.local","role":"Employee"}}'
    mock_resp.json.return_value = {
        "access_token": "mock-jwt-token",
        "user": {"id": 2, "full_name": "Bob", "email": "bob@test.local", "role": "Employee"},
    }

    with patch("app.routes.requests.post", return_value=mock_resp):
        login_resp = client.post(
            "/ajax/login",
            json={"email": "bob@test.local", "password": "secret"},
        )
    assert login_resp.status_code == 200

    with client.session_transaction() as sess:
        assert sess.get("api_token") == "mock-jwt-token"
        assert sess.get("user", {}).get("role") == "Employee"

    logout_resp = client.post("/ajax/logout")
    assert logout_resp.status_code == 200

    with client.session_transaction() as sess:
        assert "api_token" not in sess
        assert "user" not in sess


def test_authenticated_ajax_leaves_forwards_bearer_token(client):
    with client.session_transaction() as sess:
        sess["api_token"] = "session-stored-token"
        sess["user"] = {"id": 2, "full_name": "Bob", "role": "Employee"}

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.content = b'{"leaves":[],"count":0}'
    mock_resp.json.return_value = {"leaves": [], "count": 0}

    with patch("app.routes.requests.request", return_value=mock_resp) as mock_req:
        resp = client.get("/ajax/leaves")

    assert resp.status_code == 200
    assert mock_req.called
    sent_headers = mock_req.call_args.kwargs["headers"]
    assert sent_headers["Authorization"] == "Bearer session-stored-token"
