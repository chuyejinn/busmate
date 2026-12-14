"""서버가 1분마다 하는 일(SPEC 5.1·3.5): 이동 중인 계획의 위치 확인(하차 알림 푸시), 저녁 알림.
앱이 꺼져 있어도 알림이 가도록 서버에서 돈다. 테스트는 tick()을 직접 부른다."""

import logging
import threading

from app import clock, push, stats, trip
from app.constants import PUSH_COPY

log = logging.getLogger(__name__)
TICK_SEC = 60
_stop = threading.Event()


def tick(user_ids: list[int]) -> None:
    for user_id, plan_id in trip.active_plans():
        try:
            trip.position(user_id, plan_id)  # 2정거장 전이면 안에서 푸시를 한 번 보낸다
        except Exception:
            log.exception("위치 확인 실패(계획 %d)", plan_id)
    now = clock.now()
    for user_id in user_ids:
        try:
            n = stats.reminder_due(user_id, now)
            if n is not None:
                push.send(user_id, PUSH_COPY["reminder_title"], PUSH_COPY["reminder_body"](n), "evening")
        except Exception:
            log.exception("저녁 알림 실패")


def _loop(user_ids: list[int]) -> None:
    while not _stop.wait(TICK_SEC):
        tick(user_ids)


def start(user_ids: list[int]) -> None:
    _stop.clear()
    threading.Thread(target=_loop, args=(user_ids,), daemon=True).start()


def stop() -> None:
    _stop.set()
