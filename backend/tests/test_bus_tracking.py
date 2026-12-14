"""task16 내 버스 따라가기(FR-011, SPEC 5.1·5.3): 공공 버스 위치 API 응답(TAGO 형식)을 흉내 낸 가짜 응답으로 확인한다.
차량 선택, 후보 2대 확인, 구간 전환·2정거장 전 알림, 환승 버스 도착 분, 3번 실패 → 시간 기준, 끝나면 번호판 삭제."""

import pytest

from app import bus_api, push
from test_plans import client  # noqa: F401  (fixture)
from test_position import board, pos
from test_routes import WORK, fake_get
from trip_helpers import Clock, add_plan, trip_state


def bus(plate, stop_id, order, name="정류장"):
    return {"vehicleno": plate, "nodeid": stop_id, "nodenm": name, "nodeord": order, "routenm": 302, "gpslati": 37.5, "gpslong": 126.7}


def tago(items):
    return {"response": {"header": {"resultCode": "00", "resultMsg": "NORMAL SERVICE."}, "body": {"items": {"item": items} if items else ""}}}


@pytest.fixture
def sent(monkeypatch):
    out = []
    monkeypatch.setattr(push, "send", lambda user_id, title, body, tag: out.append(tag) or 1)
    return out


class Api:
    """가짜 공공 API: 버스 위치 목록과 도착 정보를 테스트가 바꿔 가며 준다."""

    def __init__(self, monkeypatch):
        self.pages = {"getRouteAcctoBusLcList": tago([]), "getSttnAcctoSpcifyRouteBusArvlPrearngeInfoList": tago([])}
        self.seen = []
        fake_get(monkeypatch, self.pages, self.seen)

    def buses(self, *items):
        self.pages["getRouteAcctoBusLcList"] = items[0] if items and isinstance(items[0], Exception) else tago(list(items) if len(items) != 1 else items[0])

    def arrival(self, seconds):
        self.pages["getSttnAcctoSpcifyRouteBusArvlPrearngeInfoList"] = tago([{"arrtime": s, "arrprevstationcnt": 1} for s in seconds])


def test_locations_parse_single_item_and_list(monkeypatch):
    api = Api(monkeypatch)
    api.buses(bus("인천70바1234", "ICB100", 7))  # 1건이면 item이 dict로 온다
    assert bus_api.locations(23, "ICB165000302") == [{"plate": "인천70바1234", "stop_id": "ICB100", "stop_name": "정류장", "ord": 7}]
    assert api.seen[-1][1]["routeId"] == "ICB165000302" and api.seen[-1][1]["cityCode"] == 23
    api.buses()
    assert bus_api.locations(23, "ICB165000302") == []


def test_one_bus_at_my_stop_is_followed(client, monkeypatch, sent):  # noqa: F811
    t, api = Clock(monkeypatch), Api(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    api.buses(bus("인천70바1234", "ICB100", 7), bus("인천70바9999", "ICB050", 3))
    out = board(client, plan_id, route_no="302", stop_id="ICB100")
    assert out["tracking"] == "bus_api" and out["candidates"] == []
    p = pos(client, plan_id)
    assert (p["tracking"], p["plate_tail"], p["stops_left"], p["phase"]) == ("bus_api", "1234", 12, "riding")
    state, _ = trip_state(plan_id)
    assert state["plate"] == "인천70바1234" and state["alight_ord"] == 19


def test_two_candidates_ask_plate_tail_then_confirm(client, monkeypatch, sent):  # noqa: F811
    Clock(monkeypatch)
    api = Api(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    api.buses(bus("인천70바1234", "ICB100", 7), bus("인천70바5678", "ICB100", 7))
    out = board(client, plan_id)
    assert out["tracking"] == "time"  # 고르기 전에는 시간 기준
    assert out["candidates"] == [{"plate_no": "인천70바1234", "tail": "1234"}, {"plate_no": "인천70바5678", "tail": "5678"}]
    got = client.post(f"/plans/{plan_id}/board/confirm", json={"plate_no": "인천70바5678"}).json()
    assert got == {"tracking": "bus_api", "tail": "5678"}
    assert pos(client, plan_id)["candidates"] == []


def test_confirm_none_of_them_falls_back_to_time(client, monkeypatch, sent):  # noqa: F811
    Clock(monkeypatch)
    api = Api(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    api.buses(bus("인천70바1234", "ICB100", 7), bus("인천70바5678", "ICB100", 7))
    board(client, plan_id)
    assert client.post(f"/plans/{plan_id}/board/confirm", json={"plate_no": None}).json() == {"tracking": "time", "tail": None}
    assert client.post("/plans/999/board/confirm", json={"plate_no": "x"}).status_code == 404


def test_no_bus_at_stop_or_no_key_uses_time(client, monkeypatch, sent):  # noqa: F811
    Clock(monkeypatch)
    api = Api(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    api.buses(bus("인천70바9999", "ICB050", 3))
    assert board(client, plan_id)["tracking"] == "time"
    monkeypatch.delenv("DATA_GO_KR_API_KEY")
    other, _ = add_plan(client, None, 40)
    assert board(client, other)["tracking"] == "time"


def test_server_checks_every_minute_and_alerts_two_stops_before(client, monkeypatch, sent):  # noqa: F811
    t, api = Clock(monkeypatch), Api(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    api.buses(bus("인천70바1234", "ICB100", 7))
    board(client, plan_id)
    calls = len(api.seen)
    t.forward(seconds=30)
    pos(client, plan_id)
    assert len(api.seen) == calls  # 1분 안에는 다시 부르지 않는다
    t.forward(10)
    api.buses(bus("인천70바1234", "ICB117", 17))
    api.arrival([540, 900])  # 환승 버스 9분 뒤
    p = pos(client, plan_id)
    assert (p["stops_left"], p["alert"], p["minutes_left"]) == (2, "transfer", 5)
    assert p["delay_minutes"] == -14  # 시간 기준 예상(20분 남음)보다 빠르다
    assert (p["next_bus_minutes"], p["next_bus_estimated"]) == (4, False)  # "내리고 4분 뒤 도착해요"
    assert sent == [f"alight-{plan_id}-0"]
    t.forward(2)
    api.buses(bus("인천70바1234", "ICB119", 19))
    api.arrival([180])
    p = pos(client, plan_id)
    assert (p["phase"], p["stops_left"], p["next_bus_minutes"]) == ("waiting", 0, 3)


def test_three_failures_in_a_row_switch_to_time(client, monkeypatch, sent):  # noqa: F811
    t, api = Clock(monkeypatch), Api(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    api.buses(bus("인천70바1234", "ICB100", 7))
    board(client, plan_id)
    api.buses(RuntimeError("down"))
    for n in (1, 2):
        t.forward(1)
        assert pos(client, plan_id)["tracking"] == "bus_api" and trip_state(plan_id)[0]["fails"] == n
    api.buses(bus("인천70바1234", "ICB101", 8))
    t.forward(1)
    assert pos(client, plan_id)["tracking"] == "bus_api" and trip_state(plan_id)[0]["fails"] == 0  # 한 번 되면 다시 센다
    api.buses(bus("인천70바0000", "ICB101", 8))  # 내 버스가 목록에서 사라짐
    for _ in range(3):
        t.forward(1)
        p = pos(client, plan_id)
    assert p["tracking"] == "time" and p["plate_tail"] is None
    assert (p["minutes_left"], p["stops_left"]) == (24, 10)  # 탄 시각 기준으로 이어 간다
    assert trip_state(plan_id)[0]["plate"] is None


def test_transfer_board_follows_the_next_bus(client, monkeypatch, sent):  # noqa: F811
    t, api = Clock(monkeypatch), Api(monkeypatch)
    plan_id, _ = add_plan(client, WORK)
    api.buses(bus("인천70바1234", "ICB100", 7))
    board(client, plan_id)
    t.forward(33)
    api.buses(bus("경기77바4321", "GGB200", 30))
    out = board(client, plan_id, leg=1)
    assert out["tracking"] == "bus_api" and out["leg"] == 1
    assert api.seen[-1][1]["routeId"] == "GGB8106" and api.seen[-1][1]["cityCode"] == 31050
    p = pos(client, plan_id)
    assert (p["plate_tail"], p["stops_left"], p["leg"]) == ("4321", 9, 1)


def test_plate_is_deleted_when_trip_ends(client, monkeypatch, sent):  # noqa: F811
    from app import llm

    Clock(monkeypatch)
    api = Api(monkeypatch)
    monkeypatch.setattr(llm, "generate", lambda system, prompt, schema=None: (_ for _ in ()).throw(llm.LLMFailed("x")))
    plan_id, _ = add_plan(client, WORK)
    api.buses(bus("인천70바1234", "ICB100", 7), bus("인천70바5678", "ICB100", 7))
    board(client, plan_id)
    client.post(f"/plans/{plan_id}/board/confirm", json={"plate_no": "인천70바1234"})
    assert "인천70바1234" in str(trip_state(plan_id)[0])
    client.post(f"/plans/{plan_id}/finish", json={})
    state, active = trip_state(plan_id)
    assert active is False and state["plate"] is None and state["candidates"] == [] and "인천70바" not in str(state)
