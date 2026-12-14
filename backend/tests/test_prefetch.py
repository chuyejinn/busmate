"""task8 계획 미리 만들기·재사용(FR-002, SPEC 4.1 미리 만들기·비용 제한, SPEC 9 POST /plans/prefetch, DEC-020)."""

import asyncio
import json
import re
import threading
import time

from fastapi.testclient import TestClient

from app import db, llm, plans, prefetch, tts
from app.main import app
from test_plans import client, create, events_of, fake_agent, good_plan, never_called, with_material  # noqa: F401  (fixture)


def counting_agent(calls, gate=None):
    def run(system, prompt, execute):
        calls.append(prompt)
        if gate is not None:
            assert gate.wait(5)
        minutes = int(re.search(r"이동 (\d+)분", prompt)[1])
        fake_agent(lambda found: good_plan(found, minutes))(system, prompt, execute)

    return run


def post_prefetch(c, **body):
    res = c.post("/plans/prefetch", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def wait_prefetch(timeout=5.0):
    end = time.monotonic() + timeout
    while prefetch._building and time.monotonic() < end:
        time.sleep(0.02)
    assert not prefetch._building, "미리 만들기가 끝나지 않았어요"


def wait_filling(timeout=5.0):
    end = time.monotonic() + timeout
    while plans._filling and time.monotonic() < end:
        time.sleep(0.02)


def rows():
    with db.connect() as conn:
        return conn.execute("SELECT id, minutes, condition, route_id, plan_id, status FROM prefetches ORDER BY id").fetchall()


def age(minutes):
    """미리 만든 기록을 minutes분 전으로 옮긴다(30분 규칙 확인용)."""
    with db.connect() as conn:
        conn.execute("UPDATE prefetches SET created_at = datetime(created_at, ?)", (f"-{minutes} minutes",))


def plan_exists(plan_id):
    with db.connect() as conn:
        return conn.execute("SELECT 1 FROM plans WHERE id = ?", (plan_id,)).fetchone() is not None


def audio_ids(plan):
    ids = [s["audio_id"] for s in plan["segments"] if s["kind"] in plans.PLAYABLE]  # 퀴즈 구간은 문제마다 mp3
    for q in plan["quiz"]:
        ids += [q["ear"]["audio_id"], q["eye"]["audio_id"], q["explanation_audio_id"]]
    return ids


def prefetched(c, calls, monkeypatch, minutes=70, condition="fresh"):
    """이전 계획(minutes분·condition)을 하나 만든 뒤 홈 진입으로 미리 만들기를 끝낸다. 미리 만든 plan_id."""
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    monkeypatch.setattr(llm, "run_openai", never_called)
    assert "plan_id" in create(c, minutes, condition)[-1]
    assert post_prefetch(c, condition="normal") == {"plan_id": None, "ready": False}  # 뒤에서 만드는 중
    wait_prefetch()
    out = post_prefetch(c, condition="normal")  # 같은 조건이면 새로 만들지 않고 그 계획을 알려 준다
    assert out["ready"] is True and out["plan_id"]
    return out["plan_id"]


def test_prefetch_needs_login(client):  # noqa: F811
    assert TestClient(app).post("/plans/prefetch", json={}).status_code == 401


def test_prefetch_uses_latest_plan_minutes_and_normal(with_material, monkeypatch):  # noqa: F811
    calls = []
    plan_id = prefetched(with_material, calls, monkeypatch, minutes=70, condition="fresh")
    assert len(calls) == 2  # 이전 계획 1번 + 미리 만들기 1번(다시 물어도 새로 만들지 않음)
    assert "이동 70분" in calls[1] and "컨디션: normal" in calls[1]
    wait_filling()
    plan = with_material.get(f"/plans/{plan_id}").json()
    assert plan["minutes"] == 70 and plan["condition"] == "normal"
    wait_filling()
    with db.connect() as conn:
        saved = json.loads(conn.execute("SELECT plan FROM plans WHERE id = ?", (plan_id,)).fetchone()[0])
    assert all(audio_ids(saved))  # 뒤에서 모든 구간·퀴즈 mp3까지 만든다(SPEC 4.1 구현 결정)


def test_prefetch_route_id_is_optional_and_kept(with_material, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    create(with_material, 70, "normal")
    post_prefetch(with_material, route_id=3, condition="normal")
    wait_prefetch()
    assert rows()[-1][1:4] == (70, "normal", 3)


def test_no_previous_plan_makes_nothing(with_material, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "run_claude", never_called)
    monkeypatch.setattr(llm, "run_openai", never_called)
    assert post_prefetch(with_material, condition="normal") == {"plan_id": None, "ready": False}
    assert not prefetch._building
    assert rows() == []


def test_same_condition_within_30_minutes_reuses_plan(with_material, monkeypatch):  # noqa: F811
    calls = []
    plan_id = prefetched(with_material, calls, monkeypatch)
    started = time.monotonic()
    events = create(with_material, 70, "normal")
    assert time.monotonic() - started < 3
    assert events == [{"plan_id": plan_id}]  # 진행 단계 없이 바로 계획(SPEC 4.1)
    assert len(calls) == 2  # 새로 만들지 않음
    assert rows()[-1][5] == "used"
    # 끝내기 전에 다시 출발하면(앱 새로고침 등) 같은 계획, 끝낸 뒤에는 새 계획(DEC-081)
    assert create(with_material, 70, "normal") == [{"plan_id": plan_id}]
    assert with_material.post(f"/plans/{plan_id}/finish", json={}).status_code == 200
    assert create(with_material, 70, "normal")[-1]["plan_id"] != plan_id
    assert len(calls) == 3


def test_different_condition_makes_new_plan(with_material, monkeypatch):  # noqa: F811
    calls = []
    plan_id = prefetched(with_material, calls, monkeypatch)
    events = create(with_material, 70, "fresh")
    assert [e["step"] for e in events if "step" in e] == [1, 2, 3, 4, 5]
    assert events[-1]["plan_id"] != plan_id
    events = create(with_material, 80, "normal")  # 이동 분이 달라도 새로
    assert events[-1]["plan_id"] != plan_id
    assert len(calls) == 4


def test_after_30_minutes_prefetched_plan_is_deleted_and_made_again(with_material, monkeypatch):  # noqa: F811
    calls = []
    plan_id = prefetched(with_material, calls, monkeypatch)
    wait_filling()
    with db.connect() as conn:
        old_audio = audio_ids(json.loads(conn.execute("SELECT plan FROM plans WHERE id = ?", (plan_id,)).fetchone()[0]))
    age(31)
    assert post_prefetch(with_material, condition="normal") == {"plan_id": None, "ready": False}  # 새로 만들기 시작
    assert not plan_exists(plan_id)  # 출발하지 않은 계획은 30분 뒤 삭제
    assert not any((tts.AUDIO_PATH / f"{a}.mp3").exists() for a in old_audio)
    wait_prefetch()
    assert len(calls) == 3
    new = post_prefetch(with_material, condition="normal")
    assert new["ready"] and new["plan_id"] != plan_id


def test_after_30_minutes_departure_makes_new_plan(with_material, monkeypatch):  # noqa: F811
    calls = []
    plan_id = prefetched(with_material, calls, monkeypatch)
    age(31)
    events = create(with_material, 70, "normal")
    assert [e["step"] for e in events if "step" in e] == [1, 2, 3, 4, 5]
    assert events[-1]["plan_id"] != plan_id
    assert not plan_exists(plan_id)


def test_used_plan_is_not_deleted_after_30_minutes(with_material, monkeypatch):  # noqa: F811
    calls = []
    plan_id = prefetched(with_material, calls, monkeypatch)
    assert create(with_material, 70, "normal") == [{"plan_id": plan_id}]
    age(31)
    post_prefetch(with_material, condition="normal")
    wait_prefetch()
    assert plan_exists(plan_id)


def test_fifth_prefetch_in_a_day_makes_nothing(with_material, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    create(with_material, 70, "normal")
    for _ in range(4):
        post_prefetch(with_material, condition="normal")
        wait_prefetch()
        age(31)  # 30분이 지나 다시 만들 수 있게
    assert len(calls) == 5  # 이전 계획 1 + 미리 만들기 4
    assert post_prefetch(with_material, condition="normal") == {"plan_id": None, "ready": False}
    assert not prefetch._building
    assert len(calls) == 5


def test_yesterday_prefetches_do_not_count(with_material, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    create(with_material, 70, "normal")
    with db.connect() as conn:
        for _ in range(4):
            conn.execute(
                "INSERT INTO prefetches (user_id, minutes, condition, status, created_at) "
                "VALUES (1, 70, 'normal', 'deleted', datetime('now', '-1 day'))"
            )
    post_prefetch(with_material, condition="normal")
    wait_prefetch()
    assert len(calls) == 2


def test_departure_while_prefetch_runs_waits_for_it(with_material, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    create(with_material, 70, "normal")
    gate = threading.Event()
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls, gate))
    post_prefetch(with_material, condition="normal")
    threading.Timer(0.3, gate.set).start()
    events = create(with_material, 70, "normal")  # 미리 만드는 중이면 그것을 기다려 쓴다
    wait_prefetch()
    assert len(calls) == 2
    # 기다리는 동안 미리 만들기의 실제 진행 단계를 보여 주고(빈 화면 아님), 끝나면 그 계획(사용자 확인 14:20)
    assert sorted(e["step"] for e in events if "step" in e) == [1, 2, 3, 4, 5]
    assert events[-1] == {"plan_id": rows()[-1][4]}
    assert rows()[-1][5] == "used"


def test_departure_joining_midway_replays_done_steps(with_material, monkeypatch):  # noqa: F811
    """홈에서 10초쯤 머물다 출발: 이미 끝난 단계는 바로, 남은 단계는 나오는 대로 보낸다."""
    with db.connect() as conn:
        row_id = conn.execute(
            "INSERT INTO prefetches (user_id, minutes, condition, status) VALUES (1, 70, 'normal', 'building')"
        ).lastrowid
    done = [{"step": 1, "text": "a", "detail": ""}, {"step": 2, "text": "b", "detail": ""}]
    prefetch._building.add(row_id)
    prefetch._progress[row_id] = list(done)

    def finish():
        time.sleep(0.3)
        prefetch._progress[row_id] += [{"step": s, "text": "c", "detail": ""} for s in (3, 4, 5)] + [{"plan_id": 42}]
        with db.connect() as conn:
            conn.execute("UPDATE prefetches SET status = 'ready', plan_id = 42 WHERE id = ?", (row_id,))
        prefetch._building.discard(row_id)
        prefetch._progress.pop(row_id)

    async def scenario():
        async def connected():
            return False

        out = []
        async for chunk in prefetch.plan_events(1, {"minutes": 70, "condition": "normal"}, connected):
            out.append(json.loads(chunk[len("data: "):]))
            if len(out) == 2:
                threading.Thread(target=finish).start()
        return out

    events = asyncio.run(scenario())
    assert [e.get("step") for e in events[:-1]] == [1, 2, 3, 4, 5]
    assert events[-1] == {"plan_id": 42}  # 마지막 {plan_id}는 한 번만


def get_status(c, **params):
    res = c.get("/plans/prefetch", params=params)
    assert res.status_code == 200, res.text
    return res.json()


def test_prefetch_status_needs_login(client):  # noqa: F811
    assert TestClient(app).get("/plans/prefetch").status_code == 401


def test_prefetch_status_without_previous_plan(with_material, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "run_claude", never_called)
    assert get_status(with_material) == {"plan_id": None, "ready": False, "building": False}
    assert rows() == []


def test_prefetch_status_follows_building_then_ready_without_making(with_material, monkeypatch):  # noqa: F811
    """홈 표시용 재조회(DEC-083): 만드는 중 → 준비됨. 재조회는 새로 만들지도, 하루 횟수를 늘리지도 않는다."""
    calls = []
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    create(with_material, 70, "normal")
    gate = threading.Event()
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls, gate))
    assert post_prefetch(with_material, condition="normal") == {"plan_id": None, "ready": False}
    for _ in range(3):
        assert get_status(with_material, condition="normal") == {"plan_id": None, "ready": False, "building": True}
    gate.set()
    wait_prefetch()
    plan_id = rows()[-1][4]
    assert get_status(with_material) == {"plan_id": plan_id, "ready": True, "building": False}  # 기본 컨디션 보통
    assert get_status(with_material, condition="tired") == {"plan_id": None, "ready": False, "building": False}
    assert len(calls) == 2 and len(rows()) == 1
    age(31)
    assert get_status(with_material) == {"plan_id": None, "ready": False, "building": False}


def test_prefetch_status_after_failure_is_nothing(with_material, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    create(with_material, 70, "normal")

    def fail(system, prompt, execute):
        raise llm.LLMRefused("no")

    monkeypatch.setattr(llm, "run_claude", fail)
    post_prefetch(with_material, condition="normal")
    wait_prefetch()
    assert get_status(with_material) == {"plan_id": None, "ready": False, "building": False}


def test_prefetch_failure_lets_departure_make_new_plan(with_material, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    create(with_material, 70, "normal")

    def fail(system, prompt, execute):
        raise llm.LLMRefused("no")

    monkeypatch.setattr(llm, "run_claude", fail)
    post_prefetch(with_material, condition="normal")
    wait_prefetch()
    assert rows()[-1][5] == "failed"
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    events = create(with_material, 70, "normal")
    assert [e["step"] for e in events if "step" in e][:1] == [1]


def test_departure_disconnect_while_waiting_leaves_prefetch(with_material, monkeypatch):  # noqa: F811
    calls = []
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls))
    create(with_material, 70, "normal")
    gate = threading.Event()
    monkeypatch.setattr(llm, "run_claude", counting_agent(calls, gate))
    post_prefetch(with_material, condition="normal")

    async def scenario():
        async def is_disconnected():
            return True

        return [chunk async for chunk in prefetch.plan_events(1, {"minutes": 70, "condition": "normal"}, is_disconnected)]

    assert asyncio.run(scenario()) == []
    gate.set()
    wait_prefetch()
    assert rows()[-1][5] == "ready"  # 앱이 떠나도 미리 만들기는 계속된다


def test_prefetch_sse_is_still_event_stream(with_material, monkeypatch):  # noqa: F811
    calls = []
    plan_id = prefetched(with_material, calls, monkeypatch)
    res = with_material.post("/plans", json={"minutes": 70, "condition": "normal"})
    assert events_of(res) == [{"plan_id": plan_id}]


def test_prefetch_status_hides_plan_already_used(with_material, monkeypatch):  # noqa: F811
    """출발에 쓴(used) 계획은 홈에 '다음 계획이 준비됐어요'로 띄우지 않는다(2026-12-10 프로젝트 담당 결정)."""
    calls = []
    plan_id = prefetched(with_material, calls, monkeypatch)
    assert get_status(with_material)["plan_id"] == plan_id
    assert create(with_material, 70, "normal") == [{"plan_id": plan_id}]
    assert get_status(with_material) == {"plan_id": None, "ready": False, "building": False}
    assert post_prefetch(with_material, condition="normal") == {"plan_id": None, "ready": False}
    assert len(calls) == 2  # 새로 만들지도 않는다
