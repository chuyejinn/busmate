"""Web Push(SPEC 2.4, 5.5): 구독 저장과 보내기. VAPID 키와 pywebpush가 없으면 보내지 않고 앱 안 알림으로 대신한다(DEC-091)."""

import json
import logging
import os

from app import db

log = logging.getLogger(__name__)


def public_key() -> str | None:
    return os.getenv("VAPID_PUBLIC_KEY") or None


def subscribe(user_id: int, endpoint: str, keys: dict) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO push_subscriptions (user_id, endpoint, keys) VALUES (?, ?, ?) "
            "ON CONFLICT(endpoint) DO UPDATE SET user_id = excluded.user_id, keys = excluded.keys",
            (user_id, endpoint, json.dumps(keys)),
        )


class Gone(Exception):
    """구독이 끝났다(404·410). 저장한 구독을 지운다."""


def deliver(subscription: dict, payload: str) -> None:
    """푸시 서버로 한 건 보낸다. 테스트는 이 함수를 가짜로 바꾼다."""
    from pywebpush import WebPushException, webpush  # 선택 설치(DEC-091)

    try:
        webpush(
            subscription_info=subscription,
            data=payload,
            vapid_private_key=os.environ["VAPID_PRIVATE_KEY"],
            vapid_claims={"sub": os.getenv("VAPID_SUBJECT", "mailto:busmate@example.com")},
            ttl=600,
        )
    except WebPushException as e:
        if e.response is not None and e.response.status_code in (404, 410):
            raise Gone from e
        raise


def enabled() -> bool:
    if not (public_key() and os.getenv("VAPID_PRIVATE_KEY")):
        return False
    try:
        import pywebpush  # noqa: F401
    except ImportError:
        return False
    return True


def send(user_id: int, title: str, body: str, tag: str) -> int:
    """이 사용자의 모든 기기로 보낸다. 보낸 수를 돌려준다. 실패해도 예외를 올리지 않는다."""
    with db.connect() as conn:
        rows = conn.execute("SELECT id, endpoint, keys FROM push_subscriptions WHERE user_id = ?", (user_id,)).fetchall()
    if not rows or not enabled():
        return 0
    payload = json.dumps({"title": title, "body": body, "tag": tag}, ensure_ascii=False)
    sent = 0
    for row_id, endpoint, keys in rows:
        try:
            deliver({"endpoint": endpoint, "keys": json.loads(keys)}, payload)
            sent += 1
        except Gone:
            with db.connect() as conn:
                conn.execute("DELETE FROM push_subscriptions WHERE id = ?", (row_id,))
        except Exception:
            log.exception("푸시를 보내지 못함")
    return sent
