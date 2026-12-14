"""task12 피곤 모드(FR-008, SPEC 3.4): 30%만, 이미 맞힌 쉬운 개념 3개, 퀴즈 구간 없음 + 선택 한 문제, 0.85배, 먼저 권하기."""

import json
from datetime import datetime

from app import clock, constants, db, llm, plans, stats, tools
from test_plans import client, create, fake_generate, with_material  # noqa: F401  (fixture)

EASY = ["풀링층", "커널", "배치 정규화"]


def add_right_answers(concepts):
    with db.connect() as conn:
        for c in concepts:
            conn.execute(
                "INSERT INTO answers (user_id, plan_id, quiz_id, concept, mode, answer, correct, input) VALUES (1, 1, 0, ?, 'ear', 'O', 1, 'tap')",
                (c,),
            )


def tired_plan(found, minutes, titles=EASY, quiz_segment=False, quiz_n=1):
    src = [found[0]["source"]] if found else []
    summary = 1
    listen = minutes - summary
    per = [listen // len(titles) + (1 if i < listen % len(titles) else 0) for i in range(len(titles))]
    segments = [{"kind": "listen", "title": t, "script": "다시 들어요", "source_pages": src, "minutes": m} for t, m in zip(titles, per)]
    if quiz_segment:
        segments[-1]["kind"] = "quiz"
    segments.append({"kind": "summary", "title": "정리", "script": "정리해요", "source_pages": [], "minutes": summary})
    return {"reason": "피곤한 날이라 쉬운 것만 들어요", "segments": segments, "quiz": [{"concept": f"개념{i}", "source_pages": src} for i in range(quiz_n)]}


def tired_agent(make, log):
    def run(system, prompt, execute):
        log.append(prompt)
        execute("get_easy_concepts", {"limit": 3})
        found = execute("search_materials", {"query": "pooling layer", "k": 3})["results"]
        for plan in make(found):
            result = execute("save_plan", {"plan": plan})
            log.append(result)
        assert result.get("saved"), result

    return run


def make(c, monkeypatch, plans_of, minutes=70):
    log = []
    monkeypatch.setattr(llm, "run_claude", tired_agent(plans_of, log))
    events = create(c, minutes, "tired")
    assert "plan_id" in events[-1], events
    return c.get(f"/plans/{events[-1]['plan_id']}").json(), log, events


def test_tired_minutes_is_about_30_percent():
    assert plans.tired_minutes(70) == 21
    assert plans.tired_minutes(5) == 3  # 너무 짧아지지 않게


def test_easy_concepts_are_right_and_not_in_wrong_notes(client):  # noqa: F811
    add_right_answers(["풀링층", "커널", "패딩"])
    with db.connect() as conn:
        conn.execute("INSERT INTO wrong_concepts (user_id, concept) VALUES (1, '패딩')")  # 다시 틀린 개념은 쉽지 않다
    assert [c["concept"] for c in tools.get_easy_concepts(1, 3)] == ["커널", "풀링층"]


def test_tired_plan_is_30_percent_easy_only_no_quiz_segment(with_material, monkeypatch):  # noqa: F811
    add_right_answers(EASY)
    plan, log, events = make(with_material, monkeypatch, lambda found: [tired_plan(found, 21)])
    assert "피곤 모드" in log[0] and "21분" in log[0]
    real = [s for s in plan["segments"] if not s.get("optional")]
    assert sum(s["minutes"] for s in real) == 21 and plan["minutes"] == 21 and plan["trip_minutes"] == 70
    assert all(s["kind"] != "quiz" for s in real)  # 기본 퀴즈 없음
    listen = [s for s in real if s["kind"] == "listen"]
    assert {t for t in EASY if any(t in s["title"] for s in listen)} == set(EASY)  # 새 개념 0, 쉬운 개념 3
    optional = [s for s in plan["segments"] if s.get("optional")]
    assert len(optional) == 1 and optional[0]["kind"] == "quiz" and plan["segments"][-1] is not None
    assert optional[0]["title"] == constants.VOICE_COPY["one_more_title"] and optional[0]["quiz_ids"] == [0]
    assert plan["quiz_count"] == 1 and plan["playback_rate"] == constants.TIRED_RATE
    assert events[0]["text"] == constants.VOICE_COPY["steps"]["easy_found"](3)


def test_tired_rejects_quiz_segment_new_concept_and_full_length(with_material, monkeypatch):  # noqa: F811
    add_right_answers(EASY)
    tries = lambda found: [  # noqa: E731
        tired_plan(found, 70),  # 30%가 아니라 전체 분
        tired_plan(found, 21, quiz_segment=True),  # 퀴즈 구간
        tired_plan(found, 21, quiz_n=2),  # 퀴즈 개념 2개
        tired_plan(found, 21, titles=["풀링층", "커널", "처음 보는 트랜스포머"]),  # 새 개념
        tired_plan(found, 21, titles=["풀링층", "커널"]),  # 쉬운 개념 2개뿐
        tired_plan(found, 21),
    ]
    _, log, _ = make(with_material, monkeypatch, tries)
    errors = [r.get("error", "") for r in log[1:]]
    assert "합계" in errors[0] and "퀴즈 구간" in errors[1] and "1개만" in errors[2]
    assert "새 개념 없이" in errors[3] and "3개를 모두" in errors[4] and errors[5] == ""


def test_tired_first_use_without_right_answers_is_allowed(with_material, monkeypatch):  # noqa: F811
    plan, _, events = make(with_material, monkeypatch, lambda found: [tired_plan(found, 21, titles=["CNN 기초"])])
    assert events[0]["text"] == constants.VOICE_COPY["steps"]["easy_none"]
    assert plan["condition"] == "tired"


def test_tired_script_is_shorter_for_long_pauses(with_material, monkeypatch):  # noqa: F811
    add_right_answers(EASY)
    prompts = []

    def generate(system, prompt, schema=None):
        prompts.append(prompt)
        return fake_generate()(system, prompt, schema)

    monkeypatch.setattr(llm, "generate", generate)
    make(with_material, monkeypatch, lambda found: [tired_plan(found, 21)])
    script = next(p for p in prompts if "구간 제목" in p)
    want = constants.FIRST_LISTEN_MINUTES * round(constants.CHARS_PER_MINUTE * constants.TIRED_CHARS_RATIO)
    assert f"약 {want}자" in script and "천천히" in script


def test_normal_plan_has_no_slow_rate(with_material, monkeypatch):  # noqa: F811
    from test_plans import fake_agent

    monkeypatch.setattr(llm, "run_claude", fake_agent())
    plan = with_material.get(f"/plans/{create(with_material)[-1]['plan_id']}").json()
    assert plan["playback_rate"] is None and not any(s.get("optional") for s in plan["segments"])


def add_finished(day, stopped):
    card = {"studied_minutes": 3, "stopped_early": stopped, "learned": []}
    plan = {"segments": [{"kind": "listen", "title": "t", "minutes": 3}], "mode": "evening", "condition": "normal"}
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO plans (user_id, minutes, condition, plan, finished_at, summary) VALUES (1, 30, 'normal', ?, ?, ?)",
            (json.dumps(plan), f"{day} 03:00:00", json.dumps(card)),
        )


def test_suggest_tired_after_22(client, monkeypatch):  # noqa: F811
    assert client.get("/stats").json()["suggest_tired"] is False  # 18시
    monkeypatch.setattr(clock, "now", lambda: datetime(2026, 12, 14, 22, 5, tzinfo=clock.KST))
    assert client.get("/stats").json()["suggest_tired"] is True


def test_suggest_tired_after_two_days_stopped_early(client):  # noqa: F811
    add_finished("2026-12-10", True)
    assert stats.suggest_tired(1, clock.now()) is False  # 하루만
    add_finished("2026-12-11", True)
    assert stats.suggest_tired(1, clock.now()) is True
    add_finished("2026-12-12", False)  # 끝까지 들은 날이 끼면 권하지 않는다
    assert stats.suggest_tired(1, clock.now()) is False
