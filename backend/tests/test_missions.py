"""task17 노선 미션(FR-015, SPEC 8.1): 계획에서 규칙으로 만든 미션이 기록으로 자동 체크된다(손으로 못 누른다, DEC-092)."""

from app import llm
from test_answers import OX, TWO, answer, insert_plan, quiz_item  # noqa: F401
from test_audio import seg as audio_seg
from test_plans import client  # noqa: F401  (fixture)
from test_position import board
from test_routes import WORK
from trip_helpers import Clock, add_plan


def missions(c, plan_id):
    return c.get(f"/plans/{plan_id}/missions").json()


def texts(m):
    return [(i["at"], i["text"], i["done"]) for i in m["items"]]


def test_missions_are_made_from_the_plan_by_leg(client, monkeypatch):  # noqa: F811
    Clock(monkeypatch)
    plan_id, _ = add_plan(client, WORK, quiz_count=10)
    m = missions(client, plan_id)
    assert texts(m) == [
        (0, "퀴즈 10문제 풀기", False),
        ("transfer", "기다리는 동안 요약 듣기", False),
        (1, "퀴즈 10문제 중 7개 맞히기", False),
        (1, "듣기 구간 끝까지 듣기", False),
        ("arrive", "내리기 전 정리 카드 저장", False),
    ]
    assert (m["done"], m["total"], m["plan_id"]) == (0, 5, plan_id)


def test_missions_check_themselves_from_records(client, monkeypatch):  # noqa: F811
    Clock(monkeypatch)
    monkeypatch.setattr(llm, "generate", lambda system, prompt, schema=None: (_ for _ in ()).throw(llm.LLMFailed("x")))
    segments = [audio_seg("listen", "풀링층", "글", 5), audio_seg("quiz", "퀴즈", "퀴즈", 3), audio_seg("summary", "정리", "정리", 2)]
    plan_id = insert_plan(segments, [quiz_item("풀링층 가중치", OX), quiz_item("맥스 풀링", TWO)])
    assert [t[2] for t in texts(missions(client, plan_id))] == [False, False, False, False]
    answer(client, plan_id, 0, "ear", "X")  # 정답
    assert [t[2] for t in texts(missions(client, plan_id))] == [False, False, False, False]  # 2문제 중 1문제만 풀었다
    answer(client, plan_id, 1, "ear", "X")  # 오답
    m = missions(client, plan_id)
    assert texts(m)[:2] == [(0, "퀴즈 2문제 풀기", True), (0, "퀴즈 2문제 중 2개 맞히기", False)]
    card = client.post(f"/plans/{plan_id}/finish", json={}).json()
    m = missions(client, plan_id)
    assert [t[2] for t in texts(m)] == [True, False, True, True]  # 끝까지 듣기 + 정리 카드 저장
    assert card["missions"] == {"done": 3, "total": 4} == {"done": m["done"], "total": m["total"]}


def test_stopping_early_does_not_check_listen_mission(client, monkeypatch):  # noqa: F811
    Clock(monkeypatch)
    monkeypatch.setattr(llm, "generate", lambda system, prompt, schema=None: (_ for _ in ()).throw(llm.LLMFailed("x")))
    plan_id, _ = add_plan(client, None, 40)
    client.post(f"/plans/{plan_id}/finish", json={"segment_index": 1, "played_sec": 0})
    assert texts(missions(client, plan_id)) == [(0, "듣기 구간 끝까지 듣기", False), ("arrive", "내리기 전 정리 카드 저장", True)]


def test_transfer_mission_checks_when_next_bus_is_boarded(client, monkeypatch):  # noqa: F811
    t = Clock(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    board(client, plan_id)
    assert texts(missions(client, plan_id))[0] == ("transfer", "기다리는 동안 요약 듣기", False)
    t.forward(35)
    board(client, plan_id, leg=1)
    assert texts(missions(client, plan_id))[0] == ("transfer", "기다리는 동안 요약 듣기", True)


def test_tired_plan_has_light_missions(client, monkeypatch):  # noqa: F811
    Clock(monkeypatch)
    plan_id, _ = add_plan(client, None, 70, quiz_count=1, condition="tired")
    assert [t[1] for t in texts(missions(client, plan_id))] == ["쉬운 개념 3개 듣기", "내리기 전 정리 카드 저장"]


def test_stats_carries_todays_missions_and_there_is_no_manual_check(client, monkeypatch):  # noqa: F811
    Clock(monkeypatch)
    assert client.get("/stats").json()["missions"] is None  # 오늘 이동이 없다
    plan_id, _ = add_plan(client, WORK, quiz_count=2)
    assert client.get("/stats").json()["missions"] is None  # 만들기만 하고 타지 않은 계획(미리 만들기 포함)은 세지 않는다
    board(client, plan_id)
    assert client.get("/stats").json()["missions"]["plan_id"] == plan_id
    for method in ("post", "put", "patch"):  # 손으로 체크하는 길이 없다
        assert getattr(client, method)(f"/plans/{plan_id}/missions", json={"done": True}).status_code == 405
    assert client.get("/plans/999/missions").status_code == 404
