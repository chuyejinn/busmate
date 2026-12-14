import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

PASSWORD = "test-password"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "busmate.db")
    monkeypatch.setenv("APP_PASSWORD", PASSWORD)
    return TestClient(app)


def login(client):
    return client.post("/auth/login", json={"password": PASSWORD})


def test_correct_password_returns_token(client):
    res = login(client)
    assert res.status_code == 200
    token = res.json()["token"]
    assert isinstance(token, str) and token
    with db.connect() as conn:
        row = conn.execute("SELECT user_id FROM sessions WHERE token = ?", (token,)).fetchone()
    assert row == (1,)


def test_wrong_password_is_401(client):
    res = client.post("/auth/login", json={"password": "wrong"})
    assert res.status_code == 401
    assert "token" not in res.json()


def test_empty_app_password_never_logs_in(client, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "")
    assert client.post("/auth/login", json={"password": ""}).status_code == 401


@pytest.mark.parametrize("path", ["/materials", "/plans/1", "/settings", "/auth/logout"])
def test_protected_api_without_token_is_401(client, path):
    assert client.get(path).status_code == 401
    assert client.post(path).status_code == 401


def test_wrong_token_is_401(client):
    res = client.get("/materials", headers={"Authorization": "Bearer not-a-token"})
    assert res.status_code == 401


def test_valid_token_passes_auth(client):
    token = login(client).json()["token"]
    res = client.get("/materials", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code != 401


def test_health_is_removed(client):
    token = login(client).json()["token"]
    res = client.get("/health", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 404


def test_logout_then_same_token_is_401(client):
    token = login(client).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/materials", headers=headers).status_code == 401
    assert client.post("/auth/logout", headers=headers).status_code == 401
