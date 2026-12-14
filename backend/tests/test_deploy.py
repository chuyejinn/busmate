import importlib

import pytest
from fastapi.testclient import TestClient

from app import db

FRONT = "https://busmate.example.vercel.app"


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    # CORS_ORIGINS는 앱을 만들 때 읽으므로 환경 변수를 넣고 main을 다시 불러온다. None이면 설정하지 않는다.
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "busmate.db")
    monkeypatch.setenv("APP_PASSWORD", "test-password")
    from app import main

    def make(origins):
        if origins is None:
            monkeypatch.delenv("CORS_ORIGINS", raising=False)
        else:
            monkeypatch.setenv("CORS_ORIGINS", origins)
        importlib.reload(main)
        return TestClient(main.app), main.app

    yield make
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    importlib.reload(main)


@pytest.fixture
def client(make_client):
    return make_client(f"{FRONT}, https://other.example.com")[0]


def test_preflight_from_front_domain_is_allowed_without_token(client):
    res = client.options(
        "/materials",
        headers={
            "Origin": FRONT,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == FRONT
    assert "authorization" in res.headers["access-control-allow-headers"].lower()
    # 토큰 방식이라 쿠키를 쓰지 않는다
    assert "access-control-allow-credentials" not in res.headers


def test_401_carries_cors_header_so_front_can_read_it(client):
    res = client.get("/materials", headers={"Origin": FRONT})
    assert res.status_code == 401
    assert res.headers["access-control-allow-origin"] == FRONT


def test_wrong_token_401_carries_cors_header(client):
    res = client.get("/materials", headers={"Origin": FRONT, "Authorization": "Bearer nope"})
    assert res.status_code == 401
    assert res.headers["access-control-allow-origin"] == FRONT


def test_login_from_front_domain(client):
    res = client.post("/auth/login", json={"password": "test-password"}, headers={"Origin": FRONT})
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == FRONT


def test_other_origin_is_not_allowed(client):
    res = client.get("/materials", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in res.headers
    res = client.options(
        "/materials", headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "GET"}
    )
    assert res.status_code == 400


@pytest.mark.parametrize("origins", [f"{FRONT}/", f" , ,{FRONT}/ ,"])
def test_trailing_slash_and_blank_entries_in_cors_origins(make_client, origins):
    # 배포 설정에서 주소 끝에 '/'나 빈 항목을 넣어도 브라우저 Origin(끝 '/' 없음)과 맞아야 한다
    client, _ = make_client(origins)
    res = client.get("/materials", headers={"Origin": FRONT})
    assert res.headers.get("access-control-allow-origin") == FRONT


def test_unset_cors_origins_adds_no_header_and_still_401(make_client):
    client, _ = make_client(None)
    res = client.get("/materials", headers={"Origin": FRONT})
    assert res.status_code == 401
    assert "access-control-allow-origin" not in res.headers


def test_every_get_route_needs_login_on_deploy(make_client):
    # FR-006: 배포 설정(CORS 허용)에서도 비밀번호 없이 부를 수 있는 API가 없어야 한다
    client, app = make_client(FRONT)
    open_paths = {"/auth/login", "/docs", "/openapi.json", "/redoc", "/docs/oauth2-redirect"}
    paths = [
        r.path
        for r in app.routes
        if "GET" in getattr(r, "methods", set()) and "{" not in r.path and r.path not in open_paths
    ]
    assert paths
    bad = [(p, client.get(p, headers={"Origin": FRONT}).status_code) for p in paths]
    assert all(code == 401 for _, code in bad), bad
