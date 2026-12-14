import asyncio
import json
import threading
import time
import types

import anthropic
import httpx
import openai
import pytest
from fastapi.testclient import TestClient

from app import constants, db, llm, materials, plans, tools, tts
from app.main import app
from test_materials import fake_embed, make_pdf, upload

PASSWORD = "test-password"
NOT_IN_BOOK = "교재에 없음"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "busmate.db")
    monkeypatch.setattr(materials, "CHROMA_PATH", tmp_path / "chroma")
    monkeypatch.setattr(materials, "embed", fake_embed)
    monkeypatch.setattr(tts, "AUDIO_PATH", tmp_path / "audio")
    monkeypatch.setattr(tts, "synthesize", lambda text, voice: b"ID3fake-mp3")
    monkeypatch.setattr(llm, "generate", fake_generate())
    monkeypatch.setenv("APP_PASSWORD", PASSWORD)
    c = TestClient(app)
    token = c.post("/auth/login", json={"password": PASSWORD}).json()["token"]
    c.headers["Authorization"] = f"Bearer {token}"
    return c


@pytest.fixture
def with_material(client):
    upload(client, "cnn.pdf", make_pdf(["convolution kernel size", "pooling layer weights", "batch norm"]))
    return client


FIRST_SCRIPT = "풀링층은 특징 지도의 크기를 줄여요. 맥스 풀링은 가장 큰 값만 골라요."
QUIZ_ITEM = {
    "ear": {"type": "ox", "question": "풀링층에는 가중치가 있다", "choices": [], "answer": "X"},
    "eye": {"question": "2×2 맥스 풀링 뒤 크기는?", "choices": ["반", "그대로", "두 배", "채널 반"], "answer": 0},
    "explanation": "풀링은 고르기만 해요",
}


def fake_generate(script=FIRST_SCRIPT, quiz_item=QUIZ_ITEM, provider="claude", log=None):
    """개요 뒤 상세 LLM 호출(첫 구간 스크립트·퀴즈 내용)을 가짜로. schema가 없으면 스크립트."""

    def generate(system, prompt, schema=None):
        if log is not None:
            log.append("quiz" if schema else "script")
        if schema is None:
            return script, provider
        return {"quiz": [dict(quiz_item) for _ in range(10)]}, provider

    return generate


def good_plan(found, minutes=70, quiz_n=2, first_title="CNN 풀링층"):
    """에이전트가 save_plan으로 넘기는 개요(구간 요지·퀴즈 개념만)."""
    src = [found[0]["source"]] if found else []
    # 퇴근 정리 배분(듣기 70 / 퀴즈 20 / 정리 10, FR-007). conftest가 시각을 18시로 고정한다
    quiz_min = max(round(minutes * 0.2), 1)
    summary_min = max(round(minutes * 0.1), 1)
    listen_min = minutes - quiz_min - summary_min
    quiz = [{"concept": f"개념{i}", "source_pages": src} for i in range(quiz_n)]
    return {
        "reason": "새 개념을 먼저 듣고 퀴즈로 확인해요",
        "segments": [
            {"kind": "listen", "title": first_title, "script": "풀링층의 요지예요.", "source_pages": src, "minutes": listen_min},
            {"kind": "quiz", "title": "퀴즈", "script": "퀴즈를 풀어요", "source_pages": src, "minutes": quiz_min},
            {"kind": "summary", "title": "정리", "script": "오늘 배운 것을 정리해요", "source_pages": [], "minutes": summary_min},
        ],
        "quiz": quiz,
    }


def fake_agent(make_plan=good_plan, log=None):
    def run(system, prompt, execute):
        execute("get_wrong_concepts", {"limit": 5})
        found = execute("search_materials", {"query": "pooling layer", "k": 3})["results"]
        result = execute("save_plan", {"plan": make_plan(found)})
        if log is not None:
            log.append(result)
        assert result.get("saved"), result

    return run


def failing(exc):
    def run(system, prompt, execute):
        raise exc

    return run


def never_called(system, prompt, execute):
    raise AssertionError("이 공급자는 불리면 안 돼요")


def events_of(res):
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")
    return [json.loads(line[len("data: "):]) for line in res.text.splitlines() if line.startswith("data: ")]


def create(client, minutes=70, condition="normal"):
    return events_of(client.post("/plans", json={"minutes": minutes, "condition": condition}))


def add_summary_card(learned):
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO plans (user_id, minutes, condition, plan, finished_at, summary) "
            "VALUES (1, 30, 'normal', '{}', CURRENT_TIMESTAMP, ?)",
            (json.dumps({"learned": learned}, ensure_ascii=False),),
        )


def plan_count():
    with db.connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM plans WHERE summary IS NULL").fetchone()[0]


# --- G22: 쪽 사이로 이어지는 내용 ---


def test_neighbor_pages_with_same_title_are_bundled(client):
    pages = [f"page {i} topic{i}" for i in range(1, 51)]
    pages[46] = "CNN training steps\n1. forward\n2. loss\n3. backward"
    pages[47] = "CNN training steps\n4. update\n5. repeat"
    upload(client, "cnn.pdf", make_pdf(pages))
    found = tools.search_materials(1, "CNN training steps forward", 1)
    assert found[0]["source_pages"] == [47, 48]
    assert found[0]["source"] == "cnn.pdf 47–48쪽"
    assert "forward" in found[0]["text"] and "update" in found[0]["text"]
    # 저장·검색 API는 쪽 단위 그대로
    assert client.get("/materials/search", params={"q": "CNN training steps forward", "k": 1}).json()[0]["page"] in (47, 48)


def test_neighbor_pages_with_continuing_numbers_are_bundled(client):
    pages = ["intro", "Steps part A\n1. one\n2. two\n3. three", "Other title\n4. four\n5. five", "unrelated end"]
    upload(client, "steps.pdf", make_pdf(pages))
    found = tools.search_materials(1, "Steps part A one two three", 1)
    assert found[0]["source_pages"] == [2, 3]


def test_unrelated_neighbors_are_not_bundled(client):
    upload(client, "cnn.pdf", make_pdf(["alpha topic", "beta topic", "gamma topic"]))
    found = tools.search_materials(1, "beta", 1)
    assert found[0]["source_pages"] == [2]
    assert found[0]["source"] == "cnn.pdf 2쪽"


# --- SSE·계획 JSON ---


def test_sse_five_steps_in_order_then_plan_id(with_material, monkeypatch):
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    monkeypatch.setattr(llm, "run_openai", never_called)
    events = create(with_material)
    steps = [e for e in events if "step" in e]
    assert [e["step"] for e in steps] == [1, 2, 3, 4, 5]
    for e in steps:
        assert set(e) == {"step", "text", "detail"}
        assert e["text"]
    # 교재 3쪽(제목이 달라 묶이지 않음)을 찾은 실제 결과, 상세는 파일별로 묶는다
    assert steps[1]["text"] == constants.VOICE_COPY["steps"]["pages_found"](3)
    assert steps[1]["detail"] == "cnn.pdf 1, 2, 3쪽"
    assert steps[4]["detail"] == f"{constants.DEFAULT_VOICE['name']} 목소리"
    assert "plan_id" in events[-1]


def test_steps_are_sent_even_when_tools_come_out_of_order(with_material, monkeypatch):
    def run(system, prompt, execute):
        found = execute("search_materials", {"query": "pooling", "k": 3})["results"]
        execute("get_wrong_concepts", {"limit": 5})
        assert execute("save_plan", {"plan": good_plan(found)})["saved"]

    monkeypatch.setattr(llm, "run_claude", run)
    events = create(with_material)
    assert [e["step"] for e in events if "step" in e] == [2, 1, 3, 4, 5]


def make_run(minutes, wrong=None):
    run = plans.Run(1, {"minutes": minutes, "condition": "normal"}, lambda e: None, threading.Event())
    run.wrong_names = wrong or []
    run.searched = True
    run.found = {"cnn.pdf 2쪽": {"unit": "u", "source_pages": [2]}}
    return run


FOUND = [{"source": "cnn.pdf 2쪽"}]


def plan_with_total(total):
    """합계만 바꾸고 종류별 비율(퇴근 정리 배분, FR-007)은 그대로 둔다."""
    plan = good_plan(FOUND)
    quiz_min, summary_min = round(total * 0.2), round(total * 0.1)
    for seg, minutes in zip(plan["segments"], (total - quiz_min - summary_min, quiz_min, summary_min)):
        seg["minutes"] = minutes
    return plan


@pytest.mark.parametrize("total,ok", [(62, False), (63, True), (77, True), (78, False)])
def test_70_minutes_boundaries(client, total, ok):
    problem = make_run(70).check_plan(plan_with_total(total))
    assert (problem is None) == ok, problem


@pytest.mark.parametrize("minutes,quiz_n,ok", [(9, 2, False), (9, 3, True), (9, 4, False), (10, 2, True)])
def test_short_trip_boundaries(client, minutes, quiz_n, ok):
    plan = good_plan(FOUND, minutes=minutes, quiz_n=quiz_n)
    problem = make_run(minutes).check_plan(plan)
    assert (problem is None) == ok, problem


def test_first_segment_length_is_not_checked_in_outline(client):
    """개요의 script는 요지만: 첫 구간 길이로 계획 전체를 다시 쓰게 하지 않는다(PRD 9.4 G24)."""
    plan = good_plan(FOUND)
    plan["segments"][0]["script"] = "짧은 요지예요."
    assert make_run(70).check_plan(plan) is None


def test_save_plan_tool_takes_outline_only():
    plan = next(t for t in tools.TOOLS if t["name"] == "save_plan")["parameters"]["properties"]["plan"]
    assert plan["properties"]["quiz"]["items"]["required"] == ["concept", "source_pages"]
    assert set(plan["properties"]["quiz"]["items"]["properties"]) == {"concept", "source_pages"}


def test_plan_json_follows_spec_and_is_readable(with_material, monkeypatch):
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    plan_id = create(with_material)[-1]["plan_id"]
    res = with_material.get(f"/plans/{plan_id}")
    assert res.status_code == 200
    plan = res.json()
    assert plan["plan_id"] == plan_id
    assert plan["llm_provider"] == "claude"
    assert plan["condition"] == "normal"
    for key in ("mode", "listen_minutes", "quiz_count", "segments", "quiz", "reason"):
        assert key in plan
    assert plan["quiz_count"] == len(plan["quiz"])
    assert plan["segments"][0]["audio_id"]  # 첫 구간 mp3까지
    assert all(s["audio_id"] is None for s in plan["segments"][1:])
    for s in plan["segments"]:
        assert s["source_pages"], s
    assert plan["segments"][-1]["source_pages"] == [NOT_IN_BOOK]
    assert set(plan["quiz"][0]["ear"]) >= {"type", "question", "answer", "audio_id"}
    assert len(plan["quiz"][0]["eye"]["choices"]) == 4


def test_get_plan_needs_login_and_404(with_material):
    assert with_material.get("/plans/999").status_code == 404
    assert TestClient(app).get("/plans/1").status_code == 401
    assert TestClient(app).post("/plans", json={"minutes": 70, "condition": "normal"}).status_code == 401


def test_70_minutes_total_must_be_63_to_77(with_material, monkeypatch):
    log = []

    def plans_in_order():
        bad = iter([True])

        def make(found):
            plan = good_plan(found)
            if next(bad, False):
                plan["segments"][0]["minutes"] += 20  # 합계 90분
            return plan

        return make

    make = plans_in_order()

    def run(system, prompt, execute):
        execute("get_wrong_concepts", {"limit": 5})
        found = execute("search_materials", {"query": "pooling", "k": 3})["results"]
        first = execute("save_plan", {"plan": make(found)})
        log.append(first)
        second = execute("save_plan", {"plan": make(found)})
        log.append(second)

    monkeypatch.setattr(llm, "run_claude", run)
    plan_id = create(with_material, minutes=70)[-1]["plan_id"]
    assert "error" in log[0] and "63" in log[0]["error"]
    assert log[1]["saved"]
    plan = with_material.get(f"/plans/{plan_id}").json()
    assert 63 <= sum(s["minutes"] for s in plan["segments"]) <= 77


def test_short_trip_needs_three_quiz(with_material, monkeypatch):
    log = []

    def run(system, prompt, execute):
        execute("get_wrong_concepts", {"limit": 5})
        found = execute("search_materials", {"query": "pooling", "k": 3})["results"]
        log.append(execute("save_plan", {"plan": good_plan(found, minutes=8, quiz_n=2)}))
        log.append(execute("save_plan", {"plan": good_plan(found, minutes=8, quiz_n=3)}))

    monkeypatch.setattr(llm, "run_claude", run)
    plan_id = create(with_material, minutes=8)[-1]["plan_id"]
    assert "error" in log[0]
    plan = with_material.get(f"/plans/{plan_id}").json()
    assert plan["quiz_count"] == 3


def test_wrong_concept_must_be_first_segment(with_material, monkeypatch):
    with db.connect() as conn:
        conn.execute("INSERT INTO wrong_concepts (user_id, concept) VALUES (1, '풀링층 가중치')")
    log = []
    seen = {}

    def run(system, prompt, execute):
        seen["wrong"] = execute("get_wrong_concepts", {"limit": 5})
        found = execute("search_materials", {"query": "pooling", "k": 3})["results"]
        log.append(execute("save_plan", {"plan": good_plan(found, first_title="새 개념")}))
        log.append(execute("save_plan", {"plan": good_plan(found, first_title="풀링층 가중치 다시 보기")}))

    monkeypatch.setattr(llm, "run_claude", run)
    events = create(with_material)
    assert seen["wrong"]["concepts"][0]["concept"] == "풀링층 가중치"
    assert "error" in log[0]
    assert events[0]["step"] == 1 and "1개" in events[0]["text"] and "풀링층 가중치" in events[0]["detail"]
    plan = with_material.get(f"/plans/{events[-1]['plan_id']}").json()
    assert plan["segments"][0]["title"].startswith("풀링층 가중치")


def test_source_pages_must_come_from_search(with_material, monkeypatch):
    log = []

    def make(found):
        plan = good_plan(found)
        plan["segments"][0]["source_pages"] = ["cnn.pdf 99쪽"]
        return plan

    def run(system, prompt, execute):
        execute("get_wrong_concepts", {"limit": 5})
        found = execute("search_materials", {"query": "pooling", "k": 3})["results"]
        log.append(execute("save_plan", {"plan": make(found)}))
        log.append(execute("save_plan", {"plan": good_plan(found)}))

    monkeypatch.setattr(llm, "run_claude", run)
    create(with_material)
    assert "error" in log[0] and "99" in log[0]["error"]


def test_save_plan_before_steps_is_rejected(with_material, monkeypatch):
    log = []

    def run(system, prompt, execute):
        log.append(execute("save_plan", {"plan": good_plan([])}))
        fake_agent()(system, prompt, execute)

    monkeypatch.setattr(llm, "run_claude", run)
    events = create(with_material)
    assert "error" in log[0]
    assert [e["step"] for e in events if "step" in e] == [1, 2, 3, 4, 5]


def test_no_wrong_concepts_uses_next_unit(with_material, monkeypatch):
    seen = {}

    def run(system, prompt, execute):
        seen["units"] = execute("list_units", {})
        fake_agent()(system, prompt, execute)

    monkeypatch.setattr(llm, "run_claude", run)
    events = create(with_material)
    assert seen["units"]["next_unit"] == {"file_name": "cnn.pdf", "unit": "cnn.pdf"}
    assert "없어요" in events[0]["text"]


def test_next_unit_follows_units_saved_by_save_plan(client):
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO materials (user_id, file_name, pages_total, units) VALUES (1, 'a.pdf', 3, ?)",
            (json.dumps(["U1", "U2", "U3"]),),
        )
    run = make_run(70)
    run.found = {"a.pdf 2쪽": {"unit": "U2", "source_pages": [2]}}
    run.save_plan(good_plan([{"source": "a.pdf 2쪽"}]))
    with db.connect() as conn:
        conn.execute("UPDATE plans SET finished_at = CURRENT_TIMESTAMP WHERE id = ?", (run.plan_id,))
    assert tools.list_units(1)["next_unit"] == {"file_name": "a.pdf", "unit": "U3"}


# --- LLM 대체 (PRD 9.4 Q8) ---


def api_error(cls, status):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls("fail", response=httpx.Response(status, request=request), body=None)


def test_claude_failure_falls_back_to_openai(with_material, monkeypatch):
    monkeypatch.setattr(llm, "run_claude", failing(llm.LLMUnavailable("credit")))
    monkeypatch.setattr(llm, "run_openai", fake_agent())
    plan_id = create(with_material)[-1]["plan_id"]
    assert with_material.get(f"/plans/{plan_id}").json()["llm_provider"] == "openai"


def test_claude_sdk_errors_become_unavailable(monkeypatch):
    class FakeMessages:
        def stream(self, **kwargs):
            raise api_error(anthropic.RateLimitError, 429)

    class FakeClient:
        messages = FakeMessages()

    monkeypatch.setattr(llm, "claude_client", lambda: FakeClient())
    with pytest.raises(llm.LLMUnavailable):
        llm.run_claude("sys", "prompt", lambda name, args: {})


def test_run_claude_loop_uses_model_and_tool_results(monkeypatch):
    seen = []
    block = types.SimpleNamespace
    finals = iter([
        block(stop_reason="tool_use", content=[block(type="tool_use", id="t1", name="get_wrong_concepts", input={"limit": 3})]),
        block(stop_reason="tool_use", content=[block(type="tool_use", id="t2", name="save_plan", input={"plan": {}})]),
    ])

    class Stream:
        def __init__(self, kw):
            seen.append(json.loads(json.dumps(kw, default=str)))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return next(finals)

    fake = types.SimpleNamespace(messages=types.SimpleNamespace(stream=lambda **kw: Stream(kw)))
    monkeypatch.setattr(llm, "claude_client", lambda: fake)
    llm.run_claude("s", "p", lambda n, a: {"saved": True} if n == "save_plan" else {"concepts": []})
    assert seen[0]["model"] == constants.CLAUDE_MODEL
    assert {t["name"] for t in seen[0]["tools"]} == {"get_wrong_concepts", "get_easy_concepts", "search_materials", "list_units", "save_plan"}
    result = seen[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result" and result["tool_use_id"] == "t1"


def test_run_openai_loop_uses_same_tools_and_fallback_model(monkeypatch):
    seen = []
    turns = iter([
        [("a", "get_wrong_concepts", '{"limit": 5}'), ("b", "search_materials", "{bad")],
        [("c", "save_plan", '{"plan": {}}')],
    ])

    def message(calls):
        tool_calls = [types.SimpleNamespace(id=i, function=types.SimpleNamespace(name=n, arguments=a)) for i, n, a in calls]
        msg = types.SimpleNamespace(refusal=None, content=None, tool_calls=tool_calls)
        msg.model_dump = lambda exclude_none=True: {"role": "assistant", "tool_calls": [{"id": i} for i, _, _ in calls]}
        return msg

    class Completions:
        def create(self, **kw):
            seen.append(kw)
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message(next(turns)))])

    monkeypatch.setattr(llm, "openai_client", lambda: types.SimpleNamespace(chat=types.SimpleNamespace(completions=Completions())))
    called = []

    def execute(name, args):
        called.append(name)
        return {"saved": True} if name == "save_plan" else {"concepts": []}

    llm.run_openai("s", "p", execute)
    assert called == ["get_wrong_concepts", "save_plan"]  # 잘못된 JSON 인자는 실행하지 않는다
    assert seen[0]["model"] == constants.OPENAI_FALLBACK_MODEL
    assert {t["function"]["name"] for t in seen[0]["tools"]} == {"get_wrong_concepts", "get_easy_concepts", "search_materials", "list_units", "save_plan"}
    assert {m["tool_call_id"] for m in seen[1]["messages"] if m.get("role") == "tool"} == {"a", "b"}


def test_run_openai_error_is_unavailable(monkeypatch):
    class Completions:
        def create(self, **kw):
            raise openai.APIConnectionError(request=httpx.Request("POST", "https://x"))

    monkeypatch.setattr(llm, "openai_client", lambda: types.SimpleNamespace(chat=types.SimpleNamespace(completions=Completions())))
    with pytest.raises(llm.LLMUnavailable):
        llm.run_openai("s", "p", lambda n, a: {})


def test_claude_refusal_does_not_fall_back(with_material, monkeypatch):
    monkeypatch.setattr(llm, "run_claude", failing(llm.LLMRefused("refusal")))
    monkeypatch.setattr(llm, "run_openai", never_called)
    events = create(with_material)
    assert events[-1]["error"] == "generation_failed"
    assert plan_count() == 0


def test_claude_refusal_stop_reason_raises(monkeypatch):
    class Final:
        stop_reason = "refusal"
        content = []

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return Final()

    class FakeClient:
        class messages:
            @staticmethod
            def stream(**kwargs):
                return Stream()

    monkeypatch.setattr(llm, "claude_client", lambda: FakeClient())
    with pytest.raises(llm.LLMRefused):
        llm.run_claude("sys", "prompt", lambda name, args: {})


def test_claude_uses_tool_blocks_after_thinking(monkeypatch):
    class Block:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    final = Block(
        stop_reason="tool_use",
        content=[
            Block(type="thinking", thinking="", signature="x"),
            Block(type="text", text="계획을 저장할게요"),
            Block(type="tool_use", id="t1", name="save_plan", input={"plan": {}}),
        ],
    )

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return final

    class FakeClient:
        class messages:
            @staticmethod
            def stream(**kwargs):
                return Stream()

    calls = []
    monkeypatch.setattr(llm, "claude_client", lambda: FakeClient())
    llm.run_claude("sys", "prompt", lambda name, args: calls.append(name) or {"saved": True})
    assert calls == ["save_plan"]


def test_both_fail_uses_recent_summary_card(with_material, monkeypatch):
    add_summary_card([
        {"text": "풀링은 크기를 줄여요", "source_pages": ["cnn.pdf 2쪽"]},
        {"text": "맥스 풀링은 가중치가 없어요", "source_pages": ["cnn.pdf 2쪽"]},
        {"text": "커널이 특징을 찾아요", "source_pages": ["cnn.pdf 1쪽"]},
    ])
    monkeypatch.setattr(llm, "run_claude", failing(llm.LLMUnavailable("down")))
    monkeypatch.setattr(llm, "run_openai", failing(llm.LLMUnavailable("down")))
    events = create(with_material)
    plan = with_material.get(f"/plans/{events[-1]['plan_id']}").json()
    assert plan["llm_provider"] is None
    seg = plan["segments"][0]
    assert "풀링은 크기를 줄여요" in seg["script"]
    assert seg["source_pages"] == ["cnn.pdf 2쪽", "cnn.pdf 1쪽"]
    assert seg["audio_id"]


def test_both_fail_without_card_is_generation_failed(with_material, monkeypatch):
    monkeypatch.setattr(llm, "run_claude", failing(llm.LLMUnavailable("down")))
    monkeypatch.setattr(llm, "run_openai", failing(llm.LLMUnavailable("down")))
    events = create(with_material)
    assert events[-1]["error"] == "generation_failed" and events[-1]["text"]
    assert plan_count() == 0


def test_no_materials(client, monkeypatch):
    monkeypatch.setattr(llm, "run_claude", never_called)
    events = create(client)
    assert events == [events[-1]] and events[-1]["error"] == "no_materials"


def test_tts_failure_keeps_plan_without_audio(with_material, monkeypatch):
    def boom(text, voice):
        raise RuntimeError("tts down")

    monkeypatch.setattr(tts, "synthesize", boom)
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    events = create(with_material)
    assert events[-2]["step"] == 5
    plan = with_material.get(f"/plans/{events[-1]['plan_id']}").json()
    assert plan["segments"][0]["audio_id"] is None


# --- 취소 (G6) ---


def test_disconnect_stops_and_saves_nothing(with_material, monkeypatch):
    go_on = threading.Event()
    finished = threading.Event()
    results = []

    def run(system, prompt, execute):
        try:
            execute("get_wrong_concepts", {"limit": 5})
            go_on.wait(5)
            found = execute("search_materials", {"query": "pooling", "k": 3})["results"]
            results.append(execute("save_plan", {"plan": good_plan(found)}))
        finally:
            finished.set()

    monkeypatch.setattr(llm, "run_claude", run)
    monkeypatch.setattr(llm, "run_openai", never_called)

    async def scenario():
        disconnected = False

        async def is_disconnected():
            return disconnected

        stream = plans.plan_events(1, {"minutes": 70, "condition": "normal"}, is_disconnected)
        first = await stream.__anext__()
        assert json.loads(first[len("data: "):])["step"] == 1
        disconnected = True
        rest = [chunk async for chunk in stream]
        go_on.set()
        return rest

    rest = asyncio.run(scenario())
    assert finished.wait(5)
    assert rest == []
    assert results == []  # 끊긴 뒤 도구는 더 실행되지 않는다
    assert plan_count() == 0


def test_cancel_after_first_audio_deletes_plan_and_mp3(with_material, monkeypatch):
    cancel = threading.Event()
    events = []

    def synthesize(text, voice):
        cancel.set()  # 첫 음성을 만든 직후 앱이 취소함
        return b"ID3fake-mp3"

    monkeypatch.setattr(tts, "synthesize", synthesize)
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    plans.build_plan(1, {"minutes": 70, "condition": "normal"}, events.append, cancel)
    assert not any("plan_id" in e for e in events)
    assert plan_count() == 0
    assert not list(tts.AUDIO_PATH.glob("*.mp3"))


def test_tts_chunks_keep_text_and_stay_small():
    # 조각을 동시에 만들려고 200자 이하로 나눈다. 문장 사이 공백·줄바꿈도 그대로 남긴다.
    for length in (300, 3000, 3573, 4500):
        text = ("합성곱 신경망은 이미지의 지역 특징을 필터로 뽑아내요. 풀링은 크기를 줄여요!\n" * 200)[:length]
        parts = tts._chunks(text)
        assert "".join(parts) == text
        assert all(len(p) <= tts.MAX_INPUT for p in parts)
        if length > tts.MAX_INPUT:
            assert len(parts) >= 2
    long_sentence = "가" * 1200
    assert "".join(tts._chunks(long_sentence)) == long_sentence
    assert tts.MAX_INPUT == 200  # 첫 구간 4분(1200자)이 6조각 안팎(PRD 9.4 G24 ⑪)


def test_tts_parts_are_made_concurrently_and_joined_in_order(monkeypatch):
    text = "가나다라마바사. " * 200  # 1800자 → 여러 조각
    parts = tts._chunks(text)
    assert len(parts) >= 3
    barrier = threading.Barrier(len(parts), timeout=5)
    seen = []

    class Speech:
        def create(self, model, voice, input, response_format):
            seen.append((model, voice, response_format))
            barrier.wait()  # 순서대로 만들면 여기서 시간 초과
            return types.SimpleNamespace(content=input.encode())

    fake = types.SimpleNamespace(audio=types.SimpleNamespace(speech=Speech()))
    monkeypatch.setattr(tts.openai, "OpenAI", lambda **kw: fake)
    assert tts.synthesize(text, "marin") == "".join(parts).encode()
    assert seen[0] == (constants.TTS_MODEL, "marin", "mp3")


# --- 30초 구조: 개요 → 첫 구간 스크립트·퀴즈 동시 → TTS (PRD 9.4 G24) ---


def test_details_fill_spec_plan_from_outline(with_material, monkeypatch):
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    plan_id = create(with_material)[-1]["plan_id"]
    plan = with_material.get(f"/plans/{plan_id}").json()
    assert plan["segments"][0]["script"] == FIRST_SCRIPT  # 첫 구간 전체 글은 따로 만든다
    assert plan["segments"][2]["script"] == "퀴즈를 풀어요"  # 나머지는 개요의 요지 그대로(1은 첫 구간을 나눈 뒷부분)
    q = plan["quiz"][0]
    assert q["concept"] == "개념0" and q["source_pages"] == plan["segments"][0]["source_pages"]
    assert set(q) == {"concept", "ear", "eye", "explanation", "explanation_audio_id", "source_pages"}
    assert q["ear"] == {"type": "ox", "question": "풀링층에는 가중치가 있다", "answer": "X", "audio_id": None}
    assert q["eye"]["choices"] == ["반", "그대로", "두 배", "채널 반"] and q["eye"]["audio_id"] is None
    assert q["explanation"] == "풀링은 고르기만 해요"
    assert plan["quiz_count"] == 2


def test_script_and_quiz_are_made_concurrently(with_material, monkeypatch):
    barrier = threading.Barrier(2, timeout=5)

    def generate(system, prompt, schema=None):
        barrier.wait()  # 하나씩 부르면 시간 초과로 실패
        return fake_generate()(system, prompt, schema)

    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    plan = with_material.get(f"/plans/{create(with_material)[-1]['plan_id']}").json()
    assert plan["segments"][0]["script"] == FIRST_SCRIPT and plan["quiz"][0]["explanation"]


def test_steps_3_4_after_outline_and_5_after_tts(with_material, monkeypatch):
    order = []
    monkeypatch.setattr(llm, "generate", fake_generate(log=order))
    monkeypatch.setattr(tts, "synthesize", lambda text, voice: order.append("tts") or b"ID3")
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    plans.build_plan(1, {"minutes": 70, "condition": "normal"}, lambda e: order.append(e.get("step", e)), threading.Event())
    assert order.index(3) < order.index(4) < order.index("script")
    assert order.index(4) < order.index("quiz")
    assert order.index("script") < order.index("tts") < order.index(5)
    assert "plan_id" in order[-1]


def test_short_first_script_is_kept_without_rewrite(with_material, monkeypatch):
    log = []
    monkeypatch.setattr(llm, "generate", fake_generate(script="짧아요."))
    monkeypatch.setattr(llm, "run_claude", fake_agent(log=log))
    plan_id = create(with_material)[-1]["plan_id"]
    assert len(log) == 1 and log[0]["saved"]
    assert with_material.get(f"/plans/{plan_id}").json()["segments"][0]["script"] == "짧아요."


def test_details_by_openai_mark_provider(with_material, monkeypatch):
    monkeypatch.setattr(llm, "generate", fake_generate(provider="openai"))
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    plan_id = create(with_material)[-1]["plan_id"]
    assert with_material.get(f"/plans/{plan_id}").json()["llm_provider"] == "openai"


def test_detail_failure_uses_card_and_drops_outline(with_material, monkeypatch):
    add_summary_card([{"text": "풀링은 크기를 줄여요", "source_pages": ["cnn.pdf 2쪽"]}])

    def generate(system, prompt, schema=None):
        raise llm.LLMUnavailable("both down")

    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    events = create(with_material)
    plan = with_material.get(f"/plans/{events[-1]['plan_id']}").json()
    assert plan["llm_provider"] is None
    assert plan["segments"][0]["title"] == constants.VOICE_COPY["card_title"]
    assert plan_count() == 1  # 개요 계획은 지웠다
    assert [e["step"] for e in events if "step" in e][-1] == 5


def test_quiz_without_four_eye_choices_fails_details(with_material, monkeypatch):
    bad = {**QUIZ_ITEM, "eye": {"question": "?", "choices": ["a", "b"], "answer": 0}}
    monkeypatch.setattr(llm, "generate", fake_generate(quiz_item=bad))
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    events = create(with_material)
    assert events[-1]["error"] == "generation_failed"  # 정리 카드도 없음
    assert plan_count() == 0


def test_generate_falls_back_to_openai_but_not_on_refusal(monkeypatch):
    monkeypatch.setattr(llm, "claude_generate", lambda s, p, schema: (_ for _ in ()).throw(llm.LLMUnavailable("credit")))
    monkeypatch.setattr(llm, "openai_generate", lambda s, p, schema: "대체 글")
    assert llm.generate("s", "p") == ("대체 글", "openai")
    monkeypatch.setattr(llm, "claude_generate", lambda s, p, schema: (_ for _ in ()).throw(llm.LLMRefused("refusal")))
    monkeypatch.setattr(llm, "openai_generate", never_called)
    with pytest.raises(llm.LLMRefused):
        llm.generate("s", "p")
    monkeypatch.setattr(llm, "claude_generate", lambda s, p, schema: {"quiz": []})
    assert llm.generate("s", "p", {"type": "object"}) == ({"quiz": []}, "claude")


def test_claude_generate_uses_model_and_json_schema(monkeypatch):
    seen = []
    block = types.SimpleNamespace

    class Stream:
        def __init__(self, kw):
            seen.append(kw)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            text = '{"quiz": []}' if "format" in seen[-1]["output_config"] else "스크립트예요"
            return block(stop_reason="end_turn", content=[block(type="thinking", thinking=""), block(type="text", text=text)])

    monkeypatch.setattr(llm, "claude_client", lambda: block(messages=block(stream=lambda **kw: Stream(kw))))
    assert llm.claude_generate("s", "p", None) == "스크립트예요"
    schema = {"type": "object", "properties": {"quiz": {"type": "array"}}}
    assert llm.claude_generate("s", "p", schema) == {"quiz": []}
    assert seen[0]["model"] == constants.CLAUDE_MODEL and "tools" not in seen[0]
    assert seen[0]["output_config"] == {"effort": "low"}  # 글쓰기는 생각을 줄여 빠르게(G24 ⑪)
    assert seen[1]["output_config"] == {"effort": "low", "format": {"type": "json_schema", "schema": schema}}


def test_claude_generate_refusal_and_errors(monkeypatch):
    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return types.SimpleNamespace(stop_reason="refusal", content=[])

    monkeypatch.setattr(llm, "claude_client", lambda: types.SimpleNamespace(messages=types.SimpleNamespace(stream=lambda **kw: Stream())))
    with pytest.raises(llm.LLMRefused):
        llm.claude_generate("s", "p", None)

    def boom(**kw):
        raise api_error(anthropic.InternalServerError, 529)

    monkeypatch.setattr(llm, "claude_client", lambda: types.SimpleNamespace(messages=types.SimpleNamespace(stream=boom)))
    with pytest.raises(llm.LLMUnavailable):
        llm.claude_generate("s", "p", None)


def test_openai_generate_uses_fallback_model_and_json_schema(monkeypatch):
    seen = []

    class Completions:
        def create(self, **kw):
            seen.append(kw)
            content = '{"quiz": []}' if "response_format" in kw else "글이에요"
            msg = types.SimpleNamespace(refusal=None, content=content)
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    monkeypatch.setattr(llm, "openai_client", lambda: types.SimpleNamespace(chat=types.SimpleNamespace(completions=Completions())))
    assert llm.openai_generate("s", "p", None) == "글이에요"
    assert llm.openai_generate("s", "p", {"type": "object"}) == {"quiz": []}
    assert seen[0]["model"] == constants.OPENAI_FALLBACK_MODEL
    assert seen[1]["response_format"]["json_schema"]["schema"] == {"type": "object"}


def test_server_start_warms_up_embedding_model(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "busmate.db")
    monkeypatch.setattr(materials, "embed", lambda texts: calls.append(texts) or fake_embed(texts))
    with TestClient(app):
        pass
    assert calls  # 첫 계획 요청이 bge-m3 로드를 기다리지 않게 서버 시작 때 불러 둔다


# --- 회차 3: 첫 구간 길이 상한, 생성 중 취소, 퀴즈 실패 먼저 확인 (PRD 9.4 G24 ⑪) ---


def test_long_first_listen_segment_is_split_at_cap(with_material, monkeypatch):
    prompts = []
    base = fake_generate()

    def generate(system, prompt, schema=None):
        if schema is None:
            prompts.append(prompt)
        return base(system, prompt, schema)

    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(llm, "run_claude", fake_agent())  # 첫 listen 구간 55분
    plan = with_material.get(f"/plans/{create(with_material)[-1]['plan_id']}").json()
    cap = constants.FIRST_LISTEN_MINUTES
    first, second = plan["segments"][:2]
    assert first["minutes"] == cap and first["kind"] == "listen"
    assert second["kind"] == "listen" and second["minutes"] == 49 - cap
    assert second["title"] == first["title"] and second["source_pages"] == first["source_pages"]
    assert second["script"] == "풀링층의 요지예요." and second["audio_id"] is None
    assert sum(s["minutes"] for s in plan["segments"]) == 70
    assert plan["listen_minutes"] == 49
    assert f"약 {cap * constants.CHARS_PER_MINUTE}자" in prompts[0]
    assert f"{cap}분" in plans.SYSTEM  # 에이전트에게도 첫 구간 상한을 알린다


def test_short_first_listen_segment_is_kept(with_material, monkeypatch):
    def make(found):
        p = good_plan(found)
        p["segments"][0]["minutes"] = 3
        p["segments"].insert(1, {**p["segments"][0], "title": "합성곱", "minutes": 46})
        return p

    monkeypatch.setattr(llm, "run_claude", fake_agent(make_plan=make))
    plan = with_material.get(f"/plans/{create(with_material)[-1]['plan_id']}").json()
    assert [s["minutes"] for s in plan["segments"]] == [3, 46, 14, 7]


def _run_in_thread(cancel, events):
    t = threading.Thread(target=plans.build_plan, args=(1, {"minutes": 70, "condition": "normal"}, events.append, cancel))
    t.start()
    return t


def test_cancel_during_script_call_deletes_outline_without_waiting(with_material, monkeypatch):
    cancel, started, release = threading.Event(), threading.Event(), threading.Event()
    base = fake_generate()

    def generate(system, prompt, schema=None):
        if schema is None:
            started.set()
            release.wait(10)  # 느린 첫 구간 글
        return base(system, prompt, schema)

    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    events = []
    t = _run_in_thread(cancel, events)
    assert started.wait(5)
    assert plan_count() == 1  # 개요는 저장됨
    cancel.set()
    t.join(3)
    try:
        assert not t.is_alive()  # LLM 호출이 끝나기를 기다리지 않는다
        assert plan_count() == 0
    finally:
        release.set()
    time.sleep(0.3)
    assert not any("plan_id" in e or e.get("step") == 5 for e in events)
    assert not list(tts.AUDIO_PATH.glob("*.mp3"))  # 늦게 끝난 호출이 mp3를 남기지 않는다


def test_cancel_during_tts_deletes_outline_and_leaves_no_mp3(with_material, monkeypatch):
    cancel, started, release = threading.Event(), threading.Event(), threading.Event()

    def synthesize(text, voice):
        started.set()
        release.wait(10)
        return b"ID3late"

    monkeypatch.setattr(tts, "synthesize", synthesize)
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    events = []
    t = _run_in_thread(cancel, events)
    assert started.wait(5)
    cancel.set()
    t.join(3)
    try:
        assert not t.is_alive()
        assert plan_count() == 0
    finally:
        release.set()
    time.sleep(0.3)
    assert not list(tts.AUDIO_PATH.glob("*.mp3"))


def test_quiz_failure_is_noticed_before_script_finishes(with_material, monkeypatch):
    add_summary_card([{"text": "풀링은 크기를 줄여요", "source_pages": ["cnn.pdf 2쪽"]}])
    release = threading.Event()

    def generate(system, prompt, schema=None):
        if schema:
            raise llm.LLMUnavailable("quiz down")
        release.wait(10)  # 첫 구간 글은 오래 걸림
        return FIRST_SCRIPT, "claude"

    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    events = []
    t = _run_in_thread(threading.Event(), events)
    t.join(3)
    try:
        assert not t.is_alive()  # 글이 끝나기 전에 정리 카드로 갔다
    finally:
        release.set()
    assert "plan_id" in events[-1]
    with db.connect() as conn:
        rows = conn.execute("SELECT plan FROM plans WHERE summary IS NULL").fetchall()
    assert len(rows) == 1 and json.loads(rows[0][0])["segments"][0]["title"] == constants.VOICE_COPY["card_title"]


@pytest.mark.parametrize(
    "item",
    [
        {k: v for k, v in QUIZ_ITEM.items() if k != "eye"},  # eye 없음
        {**QUIZ_ITEM, "ear": {"type": "two", "question": "?", "choices": ["가"], "answer": "가"}},  # two는 보기 2개
        {**QUIZ_ITEM, "ear": {"type": "ox", "question": "?", "choices": [], "answer": "예"}},  # ox 답은 O/X
    ],
)
def test_bad_quiz_output_goes_to_summary_card(with_material, monkeypatch, item):
    add_summary_card([{"text": "풀링은 크기를 줄여요", "source_pages": ["cnn.pdf 2쪽"]}])
    monkeypatch.setattr(llm, "generate", fake_generate(quiz_item=item))
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    events = create(with_material)
    plan = with_material.get(f"/plans/{events[-1]['plan_id']}").json()
    assert plan["segments"][0]["title"] == constants.VOICE_COPY["card_title"]


def test_ear_two_keeps_two_choices(with_material, monkeypatch):
    item = {**QUIZ_ITEM, "ear": {"type": "two", "question": "풀링은?", "choices": ["줄인다", "늘린다"], "answer": "줄인다"}}
    monkeypatch.setattr(llm, "generate", fake_generate(quiz_item=item))
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    plan = with_material.get(f"/plans/{create(with_material)[-1]['plan_id']}").json()
    assert plan["quiz"][0]["ear"]["choices"] == ["줄인다", "늘린다"]


def test_card_path_survives_slow_tts_after_detail_failure(with_material, monkeypatch):
    # 상세 호출이 실패해 정리 카드로 갈 때, 실패한 future가 남아 카드 TTS 기다림을 깨면 안 된다(POLL_SEC보다 느린 TTS)
    add_summary_card([{"text": "풀링은 크기를 줄여요", "source_pages": ["cnn.pdf 2쪽"]}])

    def generate(system, prompt, schema=None):
        raise llm.LLMUnavailable("both down")

    def slow_tts(text, voice):
        time.sleep(plans.POLL_SEC * 2.4)
        return b"ID3fake-mp3"

    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(tts, "synthesize", slow_tts)
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    events = create(with_material)
    assert "plan_id" in events[-1], events[-1]
    plan = with_material.get(f"/plans/{events[-1]['plan_id']}").json()
    assert plan["segments"][0]["title"] == constants.VOICE_COPY["card_title"]
    assert plan["segments"][0]["audio_id"]


def test_quiz_output_list_top_level_goes_to_summary_card(with_material, monkeypatch):
    add_summary_card([{"text": "풀링은 크기를 줄여요", "source_pages": ["cnn.pdf 2쪽"]}])

    def generate(system, prompt, schema=None):
        return ([], "claude") if schema else (FIRST_SCRIPT, "claude")

    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(llm, "run_claude", fake_agent())
    events = create(with_material)
    assert "plan_id" in events[-1], events[-1]
    plan = with_material.get(f"/plans/{events[-1]['plan_id']}").json()
    assert plan["segments"][0]["title"] == constants.VOICE_COPY["card_title"]


def test_outline_gist_is_one_sentence():
    # 개요 턴 출력 토큰을 줄이려고 요지는 한 문장(PRD 9.4 G24, DECISION 2026-12-09)
    plan = next(t for t in tools.TOOLS if t["name"] == "save_plan")["parameters"]["properties"]["plan"]
    gist = plan["properties"]["segments"]["items"]["properties"]["script"]["description"]
    assert "한 문장" in gist and "2~3" not in gist
    assert "한 문장" in plans.SYSTEM and "2~3문장" not in plans.SYSTEM


def test_empty_claude_key_falls_back_to_openai(monkeypatch):
    """Claude 키가 비어 있으면 OpenAI로 넘어간다(SDK는 이때 TypeError를 낸다)."""
    from app import llm

    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(llm, "run_openai", lambda system, prompt, execute: None)
    assert llm.run_agent("s", "p", lambda name, args: {}) == "openai"
    monkeypatch.setattr(llm, "openai_generate", lambda system, prompt, schema: "ok")
    assert llm.generate("s", "p") == ("ok", "openai")
