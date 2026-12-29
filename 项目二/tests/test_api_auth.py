"""用户注册、登录与鉴权接口测试。"""

from __future__ import annotations


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get_json()["data"]["db"] is True


def test_register_success(client):
    resp = client.post(
        "/api/auth/register",
        json={"username": "newbie", "password": "pass1234", "nickname": "新人"},
    )
    body = resp.get_json()
    assert resp.status_code == 201
    assert body["code"] == 201
    assert body["data"]["user"]["username"] == "newbie"
    assert body["data"]["user"]["nickname"] == "新人"
    assert body["data"]["token"]
    assert "password" not in body["data"]["user"]
    assert "password_hash" not in body["data"]["user"]


def test_register_duplicate_username(client):
    payload = {"username": "dup", "password": "pass1234"}
    assert client.post("/api/auth/register", json=payload).status_code == 201
    resp = client.post("/api/auth/register", json=payload)
    assert resp.status_code == 409
    assert "已被占用" in resp.get_json()["message"]


def test_register_username_case_insensitive(client):
    assert client.post(
        "/api/auth/register", json={"username": "CaseUser", "password": "pass1234"}
    ).status_code == 201
    resp = client.post(
        "/api/auth/register", json={"username": "caseuser", "password": "pass1234"}
    )
    assert resp.status_code == 409


def test_register_short_password(client):
    resp = client.post("/api/auth/register", json={"username": "shortpwd", "password": "1234567"})
    assert resp.status_code == 422
    assert "至少 8 位" in resp.get_json()["message"]


def test_register_invalid_username(client):
    resp = client.post("/api/auth/register", json={"username": "ab", "password": "pass1234"})
    assert resp.status_code == 422


def test_register_invalid_email(client):
    resp = client.post(
        "/api/auth/register",
        json={"username": "bademail", "password": "pass1234", "email": "not-an-email"},
    )
    assert resp.status_code == 422


def test_password_stored_as_hash(client, db):
    client.post("/api/auth/register", json={"username": "hashed", "password": "pass1234"})
    stored = db.query_scalar("SELECT password_hash FROM users WHERE username = 'hashed'")
    assert stored != "pass1234"
    assert stored.startswith("pbkdf2:")


def test_login_success(client, user):
    resp = client.post(
        "/api/auth/login", json={"username": "tester", "password": "pass1234"}
    )
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["data"]["user"]["user_id"] == user["user"]["user_id"]
    assert body["data"]["token"]


def test_login_wrong_password(client, user):
    resp = client.post("/api/auth/login", json={"username": "tester", "password": "wrong"})
    assert resp.status_code == 401


def test_login_unknown_user(client):
    resp = client.post("/api/auth/login", json={"username": "ghost", "password": "pass1234"})
    assert resp.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_with_token(client, auth, user):
    resp = client.get("/api/auth/me", headers=auth)
    assert resp.status_code == 200
    assert resp.get_json()["data"]["username"] == "tester"


def test_update_profile(client, auth):
    resp = client.patch("/api/auth/me", json={"nickname": "改过的昵称", "bio": "简介"}, headers=auth)
    assert resp.status_code == 200
    assert resp.get_json()["data"]["nickname"] == "改过的昵称"


def test_update_profile_invalid_nickname(client, auth):
    resp = client.patch("/api/auth/me", json={"nickname": ""}, headers=auth)
    assert resp.status_code == 422
