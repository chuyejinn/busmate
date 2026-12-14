"""task15 기록과 연속 기록(FR-010, SPEC 3.5): 인정 기준, 공부하는 날·쉬는 날·공휴일, 보호권, D+0, 이번 주, 저녁 알림, 설정."""

import json
from datetime import date, datetime

import pytest

from app import clock, constants, db, push, scheduler, stats
from test_plans import client  # noqa: F401  (fixture)

WEEKDAYS = [1, 2, 3, 4, 5]
TODAY = date(2026, 12, 14)  # 월요일(conftest가 시각을 고정한다)


def studied(*days, minutes=10, answered=0):
    return {d: {"minutes": minutes, "listen": minutes, "answered": answered, "correct": answered} for d in days}


def streak(days, today=TODAY, study_days=WEEKDAYS, rest=()):
    return stats.streak_of(days, today, study_days, set(rest))


def test_counted_needs_one_quiz_or_five_minutes_listen():
    assert stats.counted({"minutes": 4, "listen": 4, "answered": 1, "correct": 0})  # 퀴즈 1문제
    assert stats.counted({"minutes": 5, "listen": 5, "answered": 0, "correct": 0})  # 듣기 5분
    assert not stats.counted({"minutes": 4, "listen": 4, "answered": 0, "correct": 0})
    assert not stats.counted(None)


def test_study_days_in_a_row():
    days = studied("2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11")  # 화~금
    assert streak(days) == {"streak": 4, "freezes_left": 2}  # 주말은 쉬는 날, 오늘(월)은 아직 빠진 게 아니다
    assert streak({**days, **studied("2026-12-14")})["streak"] == 5


def test_rest_day_keeps_streak_and_studying_adds_one():
    days = studied("2026-12-11", "2026-12-12")  # 금 + 토(쉬는 날 공부)
    assert streak(days)["streak"] == 2


def test_missed_study_day_uses_a_freeze():
    days = studied("2026-12-08", "2026-12-09", "2026-12-11")  # 목요일을 빠짐
    assert streak(days) == {"streak": 3, "freezes_left": 1}


def test_no_freeze_left_resets_to_zero():
    days = studied("2026-12-07", "2026-12-11")  # 화·수·목 3일을 빠짐: 보호권 2개 쓰고 세 번째에 끊김
    assert streak(days) == {"streak": 1, "freezes_left": 0}
    assert streak(studied("2026-12-07"), today=date(2026, 12, 11)) == {"streak": 0, "freezes_left": 0}


def test_freezes_refill_on_the_first_of_month_without_carry():
    days = studied("2026-11-24", "2026-11-27", "2026-12-01")  # 11월에 2개 다 씀(25·26일), 30일은 못 막아 끊김
    assert streak(days, today=date(2026, 12, 2)) == {"streak": 1, "freezes_left": 2}


def test_holiday_is_a_rest_day():
    days = studied("2026-12-24", "2026-12-28")  # 25일(금) 공휴일
    today = date(2026, 12, 29)
    assert streak(days, today=today, rest=["2026-12-25"]) == {"streak": 2, "freezes_left": 2}
    assert streak(days, today=today) == {"streak": 2, "freezes_left": 1}  # 공휴일을 쉬는 날로 치지 않으면 보호권을 쓴다


def test_changing_study_days_changes_rest_days():
    days = studied("2026-12-11")
    assert streak(days, study_days=[1, 2, 3, 4, 5, 6])["freezes_left"] == 1  # 토요일도 공부하는 날이면 빠진 날


def add_plan(day, minutes, completed=True, title="CNN 풀링층"):
    card = {"studied_minutes": minutes, "listen_minutes": minutes, "correct": 0, "answered": 0, "completed": completed, "learned": []}
    plan = {"segments": [{"kind": "listen", "title": title, "minutes": minutes}], "mode": "evening", "condition": "normal"}
    with db.connect() as conn:
        return conn.execute(
            "INSERT INTO plans (user_id, minutes, condition, plan, created_at, finished_at, summary) VALUES (1, 30, 'normal', ?, ?, ?, ?)",
            (json.dumps(plan), f"{day} 02:00:00", f"{day} 03:00:00", json.dumps(card)),
        ).lastrowid


def add_answers(day, right, wrong):
    with db.connect() as conn:
        for correct in [1] * right + [0] * wrong:
            conn.execute(
                "INSERT INTO answers (user_id, plan_id, quiz_id, concept, mode, answer, correct, input, created_at) "
                "VALUES (1, 1, 0, 'c', 'ear', 'O', ?, 'tap', ?)",
                (correct, f"{day} 03:00:00"),
            )


def test_stats_week_recent_and_streak(client):  # noqa: F811
    add_plan("2026-12-10", 40)
    first = add_plan("2026-12-11", 25, title="배치 정규화")
    add_answers("2026-12-11", 3, 1)
    latest = add_plan("2026-12-14", 12)
    add_answers("2026-12-14", 7, 3)
    got = client.get("/stats").json()
    assert got["streak"] == 3 and got["freezes_left"] == 2 and got["today"] == "2026-12-14" and got["today_counted"] is True
    week = {w["date"]: w for w in got["week"]}
    assert len(got["week"]) == 7 and got["week"][0]["date"] == "2026-12-14"  # 월요일부터
    assert week["2026-12-14"]["state"] == "today" and week["2026-12-14"]["minutes"] == 12
    assert week["2026-12-15"]["state"] == "empty" and week["2026-12-19"]["state"] == "rest"
    assert got["rest_days"] == ["2026-12-19", "2026-12-20"]
    assert got["week_minutes"] == 12 and got["week_accuracy"] == 70
    assert [r["plan_id"] for r in got["recent"]][:2] == [latest, first]
    assert got["recent"][1] == {
        "plan_id": first, "date": "2026-12-11", "minutes": 25, "title": "배치 정규화", "mode": "evening",
        "mode_name": "퇴근 정리", "condition": "normal", "correct": 0, "answered": 0,
    }
    assert {"date": "2026-12-11", "minutes": 25, "listen": 25, "answered": 4, "correct": 3} in got["days"]
    assert got["mode"] == "evening" and got["missions"]["plan_id"] == latest


def test_settings_defaults_save_and_validate(client):  # noqa: F811
    assert client.get("/settings").json() == {
        "voice_id": constants.DEFAULT_VOICE["id"], "quiz_mode_default": "ear", "alert_method": "sound", "playback_rate": 1.0,
        "study_days": [1, 2, 3, 4, 5], "holidays_off": True, "evening_reminder": "18:30",
    }
    got = client.put("/settings", json={"study_days": [6, 1, 1], "evening_reminder": None, "alert_method": "both"}).json()
    assert got["study_days"] == [1, 6] and got["evening_reminder"] is None and got["alert_method"] == "both"
    assert got["voice_id"] == constants.DEFAULT_VOICE["id"]  # 보내지 않은 칸은 그대로
    assert client.put("/settings", json={"quiz_mode_default": "eye", "playback_rate": 1.2, "holidays_off": False}).json()["holidays_off"] is False
    assert client.get("/settings").json()["quiz_mode_default"] == "eye"
    for bad in [{"study_days": [0]}, {"playback_rate": 2.0}, {"evening_reminder": "25:00"}, {"alert_method": "light"}]:
        assert client.put("/settings", json=bad).status_code == 422


def test_settings_keep_working_on_an_old_database(tmp_path, monkeypatch):
    """voice_id만 있던 예전 DB에도 새 칸이 붙는다."""
    import sqlite3

    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE settings (user_id INTEGER PRIMARY KEY, voice_id TEXT NOT NULL)")
    conn.execute("INSERT INTO settings VALUES (1, 'onyx')")
    conn.commit()
    conn.close()
    monkeypatch.setattr(db, "DB_PATH", path)
    from app import settings

    assert settings.get(1)["voice_id"] == "onyx" and settings.get(1)["study_days"] == [1, 2, 3, 4, 5]


def test_study_day_setting_changes_week_rest(client):  # noqa: F811
    client.put("/settings", json={"study_days": [1, 2, 3]})
    week = {w["date"]: w["state"] for w in client.get("/stats").json()["week"]}
    assert week["2026-12-17"] == "rest" and week["2026-12-16"] == "empty"


def test_holidays_are_fetched_once_a_day_and_survive_failure(client, monkeypatch):  # noqa: F811
    calls = []

    def fetch(year):
        calls.append(year)
        return ["2026-12-25"]

    monkeypatch.setattr(stats, "fetch_holidays", fetch)
    assert stats.holidays(2026, TODAY) == {"2026-12-25"}
    assert stats.holidays(2026, TODAY) == {"2026-12-25"} and calls == [2026]  # 같은 날은 캐시
    monkeypatch.setattr(stats, "fetch_holidays", lambda year: (_ for _ in ()).throw(RuntimeError("down")))
    assert stats.holidays(2026, date(2026, 12, 15)) == {"2026-12-25"}  # 못 받으면 가진 것을 쓴다


def test_holiday_api_response_is_parsed(monkeypatch):
    body = {"response": {"body": {"items": {"item": [
        {"locdate": 20261225, "isHoliday": "Y", "dateName": "기독탄신일"},
        {"locdate": 20261224, "isHoliday": "N", "dateName": "기념일"},
    ]}}}}

    class Res:
        def raise_for_status(self):
            pass

        def json(self):
            return body

    seen = {}
    monkeypatch.setenv("DATA_GO_KR_API_KEY", "k")
    monkeypatch.setattr(stats.httpx, "get", lambda url, params, timeout: seen.update(params) or Res())
    assert stats.fetch_holidays(2026) == ["2026-12-25"] and seen["solYear"] == 2026
    monkeypatch.delenv("DATA_GO_KR_API_KEY")
    assert stats.fetch_holidays(2026) == []  # 키가 없으면 부르지 않는다


@pytest.fixture
def sent(client, monkeypatch):  # noqa: F811
    out = []
    monkeypatch.setattr(push, "send", lambda user_id, title, body, tag: out.append((title, body, tag)) or 1)
    return out


def at(monkeypatch, hour, minute, day=14):
    monkeypatch.setattr(clock, "now", lambda: datetime(2026, 12, day, hour, minute, tzinfo=clock.KST))


def test_evening_reminder_once_on_a_study_day_without_record(sent, monkeypatch):
    add_plan("2026-12-11", 10)
    at(monkeypatch, 18, 29)
    scheduler.tick([1])
    assert sent == []  # 18:30 전
    at(monkeypatch, 18, 30)
    scheduler.tick([1])
    scheduler.tick([1])
    assert sent == [(constants.PUSH_COPY["reminder_title"], "퇴근길 10분이면 D+2가 돼요", "evening")]  # 한 번만


def test_no_evening_reminder_when_studied_rest_day_or_off(sent, client, monkeypatch):  # noqa: F811
    at(monkeypatch, 19, 0, day=19)  # 토요일
    scheduler.tick([1])
    at(monkeypatch, 19, 0)
    add_plan("2026-12-14", 10)
    scheduler.tick([1])  # 오늘 이미 공부함
    assert sent == []
    at(monkeypatch, 19, 0, day=15)
    client.put("/settings", json={"evening_reminder": None})
    scheduler.tick([1])
    assert sent == []
    client.put("/settings", json={"evening_reminder": "20:00"})
    scheduler.tick([1])
    assert sent == []  # 바꾼 시각 전
    at(monkeypatch, 20, 0, day=15)
    scheduler.tick([1])
    assert len(sent) == 1
