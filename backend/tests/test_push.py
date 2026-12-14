"""task14 Web Push(SPEC 2.4·5.5): 구독 저장, 보내기, 끝난 구독 지우기, 키가 없으면 보내지 않기."""

import json

from app import db, push
from test_plans import client  # noqa: F401  (fixture)

SUB = {"endpoint": "https://push.example.com/abc", "keys": {"p256dh": "p", "auth": "a"}}


def subs():
    with db.connect() as conn:
        return conn.execute("SELECT user_id, endpoint, keys FROM push_subscriptions ORDER BY id").fetchall()


def test_subscribe_saves_and_updates(client):  # noqa: F811
    assert client.post("/push/subscribe", json=SUB).status_code == 204
    assert client.post("/push/subscribe", json={**SUB, "keys": {"p256dh": "p2", "auth": "a2"}}).status_code == 204  # 같은 기기는 한 줄
    assert subs() == [(1, SUB["endpoint"], json.dumps({"p256dh": "p2", "auth": "a2"}))]
    assert client.post("/push/subscribe", json={"endpoint": "http://plain", "keys": SUB["keys"]}).status_code == 422
    client.headers.pop("Authorization")
    assert client.post("/push/subscribe", json=SUB).status_code == 401


def test_send_delivers_to_every_device_and_drops_gone(client, monkeypatch):  # noqa: F811
    client.post("/push/subscribe", json=SUB)
    client.post("/push/subscribe", json={**SUB, "endpoint": "https://push.example.com/gone"})
    client.post("/push/subscribe", json={**SUB, "endpoint": "https://push.example.com/broken"})
    got = []

    def deliver(subscription, payload):
        if subscription["endpoint"].endswith("gone"):
            raise push.Gone
        if subscription["endpoint"].endswith("broken"):
            raise RuntimeError("timeout")
        got.append((subscription, json.loads(payload)))

    monkeypatch.setattr(push, "enabled", lambda: True)
    monkeypatch.setattr(push, "deliver", deliver)
    assert push.send(1, "곧 내려요", "2정거장 남았어요", "alight-1-0") == 1
    assert got == [(SUB, {"title": "곧 내려요", "body": "2정거장 남았어요", "tag": "alight-1-0"})]
    assert [s[1] for s in subs()] == [SUB["endpoint"], "https://push.example.com/broken"]  # 끝난 구독만 지운다


def test_without_vapid_key_nothing_is_sent(client, monkeypatch):  # noqa: F811
    client.post("/push/subscribe", json=SUB)
    monkeypatch.delenv("VAPID_PUBLIC_KEY", raising=False)
    monkeypatch.setattr(push, "deliver", lambda s, p: (_ for _ in ()).throw(AssertionError("보내면 안 돼요")))
    assert push.enabled() is False and push.send(1, "t", "b", "x") == 0
    assert client.get("/push/key").json() == {"public_key": None}  # 앱은 앱 안 알림으로 대신한다
