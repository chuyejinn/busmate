import time
from datetime import datetime

import pytest

from app import clock, plans, prefetch

# 기본은 퇴근 정리 시각(18:00)으로 고정한다. 시각에 따라 배분이 바뀌므로(FR-007) 테스트가 실행 시각을 타지 않게 한다
EVENING = datetime(2026, 12, 14, 18, 0, tzinfo=clock.KST)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: EVENING)


@pytest.fixture(autouse=True)
def wait_background_fill(monkeypatch):
    """GET /plans/{id}·미리 만들기가 시작한 나머지 구간 만들기가 끝난 뒤에 monkeypatch(임시 DB·가짜 LLM)를 되돌린다.
    그러지 않으면 남은 스레드가 저장소 data/의 DB에 쓸 수 있다.
    테스트마다 임시 DB라 계획 번호가 겹치므로 실패 기록도 비운다."""
    plans._failed.clear()
    plans._written.clear()
    monkeypatch.setattr(plans, "FILL_RETRY_SEC", 0)
    yield
    end = time.monotonic() + 10
    while (plans._filling or prefetch._building) and time.monotonic() < end:
        time.sleep(0.02)
    assert not plans._filling, "나머지 구간 만들기가 끝나지 않았어요"
    assert not prefetch._building, "미리 만들기가 끝나지 않았어요"
