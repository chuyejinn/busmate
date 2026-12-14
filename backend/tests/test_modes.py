"""출근 확인 / 퇴근 정리 자동 모드(FR-007, SPEC 3.3, task11)."""

from datetime import datetime

import pytest

from app import clock, db, llm, plans
from test_plans import create, fake_agent, with_material, client  # noqa: F401


def at(hour, minute=0):
    return datetime(2026, 12, 14, hour, minute, tzinfo=clock.KST)


def seg(kind, minutes, title="구간"):
    return {"kind": kind, "title": title, "script": "요지", "source_pages": [], "minutes": minutes}


def morning_plan(found, minutes=70):
    src = [found[0]["source"]] if found else []
    return {
        "reason": "어제 배운 것을 퀴즈로 먼저 확인해요",
        "segments": [
            {**seg("quiz", 35, "어제 오답 퀴즈"), "source_pages": src},
            {**seg("listen", 28, "틀린 것 다시 듣기"), "source_pages": src},
            seg("summary", 7, "정리"),
        ],
        "quiz": [{"concept": f"개념{i}", "source_pages": src} for i in range(5)],
    }


def evening_plan(found, minutes=70):
    src = [found[0]["source"]] if found else []
    return {
        "reason": "오늘 배운 단원을 듣기로 정리해요",
        "segments": [
            {**seg("listen", 49, "오늘 단원 요약"), "source_pages": src},
            {**seg("quiz", 14, "짧은 퀴즈"), "source_pages": src},
            seg("summary", 7, "정리"),
        ],
        "quiz": [{"concept": f"개념{i}", "source_pages": src} for i in range(3)],
    }


def test_mode_switches_at_15():
    assert plans._mode(at(14, 59)) == "morning"
    assert plans._mode(at(15, 0)) == "evening"


def test_split_minutes_follow_spec():
    assert plans.split_minutes("morning", 70) == {"quiz": 35, "listen": 28, "summary": 7}
    assert plans.split_minutes("evening", 70) == {"listen": 49, "quiz": 14, "summary": 7}


@pytest.mark.parametrize(
    "mode,listen,quiz,summary,ok",
    [
        ("morning", 28, 35, 7, True),
        ("morning", 35, 28, 7, True),  # 퀴즈 40% → 10%포인트 안
        ("morning", 40, 23, 7, False),  # 퀴즈 33% → 벗어남
        ("evening", 49, 14, 7, True),
        ("evening", 28, 35, 7, False),  # 출근 배분을 퇴근에 쓰면 안 됨
        ("evening", 5, 2, 1, True),  # 짧은 이동은 1분까지 봐준다
    ],
)
def test_split_problem_within_10_points(mode, listen, quiz, summary, ok):
    segments = [seg("quiz", quiz), seg("listen", listen), seg("summary", summary)]
    assert (plans.split_problem(mode, segments) is None) == ok


def test_morning_plan_follows_quiz_first_split(with_material, monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: at(14, 59))
    monkeypatch.setattr(llm, "run_claude", fake_agent(morning_plan))
    plan_id = create(with_material)[-1]["plan_id"]
    plan = with_material.get(f"/plans/{plan_id}").json()
    assert plan["mode"] == "morning"
    assert plan["segments"][0]["kind"] == "quiz"


def test_evening_rejects_morning_split_then_accepts_fix(with_material, monkeypatch):
    log = []

    def run(system, prompt, execute):
        assert "모드: 퇴근 정리" in prompt and "listen 약 49분" in prompt
        execute("get_wrong_concepts", {"limit": 5})
        found = execute("search_materials", {"query": "pooling layer", "k": 3})["results"]
        log.append(execute("save_plan", {"plan": morning_plan(found)}))
        log.append(execute("save_plan", {"plan": evening_plan(found)}))

    monkeypatch.setattr(llm, "run_claude", run)
    plan_id = create(with_material)[-1]["plan_id"]
    assert "퇴근 정리 모드 배분" in log[0]["error"]
    assert log[1]["saved"]
    assert with_material.get(f"/plans/{plan_id}").json()["mode"] == "evening"


def test_morning_needs_quiz_first(with_material, monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: at(8))
    log = []

    def listen_first(found):
        p = morning_plan(found)
        p["segments"] = [p["segments"][1], p["segments"][0], p["segments"][2]]
        return p

    def run(system, prompt, execute):
        assert "모드: 출근 확인" in prompt and "quiz 약 35분" in prompt
        execute("get_wrong_concepts", {"limit": 5})
        found = execute("search_materials", {"query": "pooling layer", "k": 3})["results"]
        log.append(execute("save_plan", {"plan": listen_first(found)}))
        log.append(execute("save_plan", {"plan": morning_plan(found)}))

    monkeypatch.setattr(llm, "run_claude", run)
    create(with_material)
    assert "첫 구간이 퀴즈" in log[0]["error"]
    assert log[1]["saved"]


def test_morning_prompt_names_yesterday_units(with_material, monkeypatch):
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO plans (user_id, minutes, condition, plan, units, created_at) "
            "VALUES (1, 70, 'normal', '{}', '[\"3장 CNN\"]', '2026-12-13 23:00:00')"  # UTC 23시 = KST 14일 8시(오늘)
        )
        conn.execute(
            "INSERT INTO plans (user_id, minutes, condition, plan, units, created_at) "
            "VALUES (1, 70, 'normal', '{}', '[\"2장 MLP\"]', '2026-12-13 09:00:00')"  # KST 13일 18시(어제)
        )
    prompt = plans._prompt({"minutes": 70, "condition": "normal"}, at(8), 1)
    assert "어제 공부한 단원: 2장 MLP." in prompt
    assert "3장 CNN" not in prompt


def test_evening_prompt_uses_topic_as_today_unit():
    prompt = plans._prompt({"minutes": 70, "condition": "normal", "topic": "3장 CNN"}, at(19), 1)
    assert "주제: 3장 CNN" in prompt and "오늘 배운 단원은 위 주제예요" in prompt


def test_morning_prompt_with_chosen_topic_skips_yesterday_units():
    """홈에서 단원을 고르면 아침에도 그 단원만 다룬다(어제 단원 안내를 넣지 않는다)."""
    from datetime import datetime

    from app import plans

    text = plans._prompt({"minutes": 40, "condition": "normal", "topic": "3장 CNN"}, datetime(2026, 12, 14, 8, 0), 1)
    assert "주제: 3장 CNN" in text and "이 단원 내용으로만" in text and "어제 공부" not in text
