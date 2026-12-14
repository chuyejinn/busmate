"""task14 시간 기준 위치·환승·하차 알림(FR-009, SPEC 5.1·5.3·5.5): "탔어요" 시각 + 구간 예상 분, 환승 다시 맞추기, 재계획."""

import pytest

from app import push, scheduler, trip
from test_plans import client  # noqa: F401  (fixture)
from test_routes import WORK
from trip_helpers import Clock, add_plan, seg, stored_plan, trip_state


@pytest.fixture
def sent(monkeypatch):
    out = []
    monkeypatch.setattr(push, "send", lambda user_id, title, body, tag: out.append((title, body, tag)) or 1)
    return out


def pos(c, plan_id):
    return c.get(f"/plans/{plan_id}/position").json()


def board(c, plan_id, **body):
    res = c.post(f"/plans/{plan_id}/board", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def test_before_boarding_shows_route_and_planned_arrival(client, monkeypatch, sent):  # noqa: F811
    Clock(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    p = pos(client, plan_id)
    assert p["started"] is False and p["phase"] == "ready" and p["tracking"] == "time" and p["arrive_time"] == "08:40"
    assert [(leg["bus_no"], leg["from"], leg["to"], leg["start_pct"], leg["end_pct"]) for leg in p["legs"]] == [
        ("302", "계양효성해링턴플레이스", "부천터미널소풍", 0, 27),
        ("8106", "부천터미널소풍", "판교역 낙생육교", 32, 100),
    ]
    assert trip_state(plan_id) == (None, None)  # 보기만 해서는 이동을 시작하지 않는다


def test_time_based_position_from_boarding_time(client, monkeypatch, sent):  # noqa: F811
    t = Clock(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    assert board(client, plan_id) == {"leg": 0, "tracking": "time", "candidates": [], "delay_minutes": 0, "replanned": False}
    t.forward(10)
    p = pos(client, plan_id)
    assert (p["phase"], p["leg"], p["minutes_left"], p["stops_left"], p["alert"]) == ("riding", 0, 20, 8, None)
    assert p["progress"] == 9 and p["boarded_at"] == "06:50" and p["arrive_time"] == "08:40" and p["segment_index"] == 0
    t.forward(10)
    assert pos(client, plan_id)["segment_index"] == 1  # 20분: 두 번째 구간쯤
    assert sent == []


def test_transfer_alert_two_stops_before_once(client, monkeypatch, sent):  # noqa: F811
    t = Clock(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    board(client, plan_id)
    t.forward(25)  # 5분 남음 = 2정거장
    p = pos(client, plan_id)
    assert (p["alert"], p["stops_left"], p["next_bus_minutes"], p["next_bus_estimated"]) == ("transfer", 2, 5, True)
    pos(client, plan_id)
    assert sent == [("곧 내려요", "부천터미널소풍까지 2정거장 남았어요. 내려서 8106번으로 갈아타요", f"alight-{plan_id}-0")]


def test_server_tick_sends_alert_even_when_app_is_closed(client, monkeypatch, sent):  # noqa: F811
    t = Clock(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    board(client, plan_id)
    t.forward(26)
    scheduler.tick([])
    scheduler.tick([])
    assert len(sent) == 1 and sent[0][2] == f"alight-{plan_id}-0"


def test_waiting_then_board_next_bus_resets_and_alight_alert(client, monkeypatch, sent):  # noqa: F811
    t = Clock(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    board(client, plan_id)
    t.forward(31)
    p = pos(client, plan_id)
    assert (p["phase"], p["leg"], p["stops_left"], p["next_bus_minutes"]) == ("waiting", 0, 0, 5)
    t.forward(3)
    assert pos(client, plan_id)["next_bus_minutes"] == 2  # 기다린 만큼 줄어든다
    t.forward(1)
    out = board(client, plan_id, leg=1)
    assert out["leg"] == 1 and out["delay_minutes"] == 0
    assert board(client, plan_id, leg=1)["leg"] == 1  # 두 번 눌러도 그대로
    p = pos(client, plan_id)
    assert (p["phase"], p["leg"], p["minutes_left"], p["stops_left"], p["arrive_time"]) == ("riding", 1, 75, 9, "08:40")
    t.forward(60)
    p = pos(client, plan_id)
    assert (p["alert"], p["stops_left"]) == ("alight", 2)
    assert sent[-1] == ("곧 내려요", "판교역 낙생육교까지 2정거장 남았어요", f"alight-{plan_id}-1")
    t.forward(16)
    assert pos(client, plan_id)["phase"] == "arrived"


def test_late_transfer_replans_remaining_segments(client, monkeypatch, sent):  # noqa: F811
    t = Clock(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    board(client, plan_id)
    t.forward(50)  # 예상 35분에 탈 버스를 50분에 탐: 15분 늦음
    out = board(client, plan_id, leg=1, segment_index=2)
    assert out["delay_minutes"] == 15 and out["replanned"] is True  # 남은 구간 50분 < 남은 이동 75분
    segs = stored_plan(plan_id)["segments"]
    assert [s["minutes"] for s in segs] == [15, 15, 30, 20, 30, 10]  # 아직 만들지 않은 마지막 듣기를 10분 늘렸다(상한)


def test_replan_shrinks_unmade_listen_then_rests_from_the_back(client, monkeypatch):  # noqa: F811
    Clock(monkeypatch)
    segments = [seg("listen", 10, audio=True), seg("listen", 20, audio=True), seg("quiz", 5), seg("listen", 20), seg("summary", 5)]
    plan_id, _ = add_plan(client, None, 60, segments)
    out = client.post(f"/plans/{plan_id}/replan", json={"current_stop": "부천", "remaining_minutes": 30, "segment_index": 0}).json()
    segs = stored_plan(plan_id)["segments"]
    assert [(s["kind"], s["minutes"]) for s in segs] == [("listen", 10), ("listen", 20), ("quiz", 5), ("listen", 1), ("summary", 5)]
    assert out["changed"] == [3] and out["planned_minutes"] == 31  # 아직 만들지 않은 듣기만 줄였다
    same = client.post(f"/plans/{plan_id}/replan", json={"remaining_minutes": 29, "segment_index": 0}).json()
    assert same["changed"] == []  # 3분 안쪽 차이는 그대로 둔다
    out = client.post(f"/plans/{plan_id}/replan", json={"remaining_minutes": 12, "segment_index": 0}).json()
    segs = stored_plan(plan_id)["segments"]
    assert [(s["kind"], s["minutes"]) for s in segs] == [("listen", 10), ("listen", 20), ("rest", 5), ("rest", 1), ("summary", 5)]
    assert segs[2]["skipped_kind"] == "quiz" and out["changed"] == [2, 3]  # 그래도 넘치면 뒤에서부터 쉰다. 정리는 남긴다
    assert client.post("/plans/999/replan", json={"remaining_minutes": 10}).status_code == 404


def test_time_only_plan_has_one_leg_and_no_alert(client, monkeypatch, sent):  # noqa: F811
    t = Clock(monkeypatch)
    plan_id, _ = add_plan(client, None, 40, [seg("listen", 30), seg("summary", 10)])
    board(client, plan_id)
    t.forward(39)
    p = pos(client, plan_id)
    assert (p["phase"], p["alert"], p["stops_left"], p["minutes_left"], p["legs"][0]["bus_no"]) == ("riding", None, None, 1, None)
    assert sent == []


def test_board_and_position_errors(client, monkeypatch):  # noqa: F811
    Clock(monkeypatch)
    assert client.post("/plans/999/board").status_code == 404
    assert client.get("/plans/999/position").status_code == 404
    plan_id, _ = add_plan(client, WORK)
    assert client.post(f"/plans/{plan_id}/board", json={"leg": 1}).status_code == 422  # 첫 버스를 타기 전에 둘째 버스
    board(client, plan_id)
    assert client.post(f"/plans/{plan_id}/board", json={"leg": 5}).status_code == 422


def test_finish_ends_trip_and_fills_arrive_stop(client, monkeypatch, sent):  # noqa: F811
    from app import llm

    Clock(monkeypatch)
    monkeypatch.setattr(llm, "generate", lambda system, prompt, schema=None: (_ for _ in ()).throw(llm.LLMFailed("x")))
    plan_id, _ = add_plan(client, WORK)
    board(client, plan_id)
    card = client.post(f"/plans/{plan_id}/finish", json={}).json()
    assert card["arrive_stop"] == "판교역 낙생육교"
    assert trip_state(plan_id)[1] is False and trip.active_plans() == []
    assert pos(client, plan_id)["phase"] == "done"
    assert client.post(f"/plans/{plan_id}/board").status_code == 404  # 끝난 계획은 다시 타지 않는다
