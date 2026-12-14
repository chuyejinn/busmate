"""task13 노선 등록·선택(FR-009, SPEC 2.3·3.2): /routes CRUD, 버스 구간 나누기, 시각으로 기본 노선, 버스 번호 검색."""

from datetime import datetime

from app import bus_api, clock, routes
from test_plans import client  # noqa: F401  (fixture)

WORK = {
    "name": "출근",
    "type": "bus",
    "direction": "work",
    "stops": [
        {"name": "계양효성해링턴플레이스", "minutes_from_prev": 0, "bus_no": "302", "city_code": 23, "route_id": "ICB165000302", "stop_id": "ICB100"},
        {"name": "부천터미널소풍", "minutes_from_prev": 30, "transfer": True, "bus_no": "8106", "city_code": 31050, "route_id": "GGB8106", "stop_id": "GGB200", "stops_from_prev": 12},
        {"name": "판교역 낙생육교", "minutes_from_prev": 75, "stop_id": "GGB300", "stops_from_prev": 9},
    ],
}
HOME = {
    "name": "퇴근", "type": "bus", "direction": "home",
    "stops": [
        {"name": "판교역 낙생육교", "minutes_from_prev": 0, "bus_no": "8106"},
        {"name": "부천터미널소풍", "minutes_from_prev": 80, "transfer": True},
        {"name": "부천터미널 건너편", "minutes_from_prev": 4, "bus_no": "302"},
        {"name": "계양효성해링턴플레이스", "minutes_from_prev": 31},
    ],
}


def test_legs_split_at_transfer_with_default_wait():
    legs = routes.legs_of(WORK["stops"])
    assert [(leg["bus_no"], leg["from"], leg["to"], leg["minutes"], leg["stops"], leg["wait_minutes"]) for leg in legs] == [
        ("302", "계양효성해링턴플레이스", "부천터미널소풍", 30, 12, 0),
        ("8106", "부천터미널소풍", "판교역 낙생육교", 75, 9, 5),
    ]
    assert routes.total_minutes(legs) == 110  # 환승 대기 5분 포함
    assert legs[0]["route_id"] == "ICB165000302" and legs[0]["board_stop_id"] == "ICB100" and legs[0]["alight_stop_id"] == "GGB200"


def test_legs_with_walk_to_another_stop_and_guessed_stop_count():
    legs = routes.legs_of(HOME["stops"])
    assert [(leg["bus_no"], leg["from"], leg["to"], leg["minutes"], leg["wait_minutes"]) for leg in legs] == [
        ("8106", "판교역 낙생육교", "부천터미널소풍", 80, 0),
        ("302", "부천터미널 건너편", "계양효성해링턴플레이스", 31, 4),
    ]
    assert legs[0]["stops"] == 40  # 정류장 수를 모르면 한 정거장 약 2분
    assert routes.total_minutes(legs) == 115


def test_route_crud(client):  # noqa: F811
    made = client.post("/routes", json=WORK).json()
    assert made["id"] and made["minutes"] == 110 and made["buses"] == ["302", "8106"]
    assert made["from"] == "계양효성해링턴플레이스" and made["to"] == "판교역 낙생육교"
    assert made["stops"][1] == WORK["stops"][1]  # 공공 API용 ID도 그대로 저장(C1)
    got = client.get("/routes").json()
    assert [r["name"] for r in got["routes"]] == ["출근"] and got["time_only"] == [20, 40, 60, 90]
    changed = client.put(f"/routes/{made['id']}", json={**WORK, "name": "아침 출근"}).json()
    assert changed["name"] == "아침 출근"
    assert client.delete(f"/routes/{made['id']}").status_code == 204
    assert client.get("/routes").json()["routes"] == []
    assert client.put(f"/routes/{made['id']}", json=WORK).status_code == 404
    assert client.delete(f"/routes/{made['id']}").status_code == 404


def test_route_validation_and_login(client):  # noqa: F811
    assert client.post("/routes", json={**WORK, "stops": WORK["stops"][:1]}).status_code == 422  # 정류장 2개 이상
    assert client.post("/routes", json={**WORK, "direction": "up"}).status_code == 422
    assert client.post("/routes", json={**WORK, "type": "taxi"}).status_code == 422
    client.headers.pop("Authorization")
    assert client.get("/routes").status_code == 401


def test_default_route_follows_time(client, monkeypatch):  # noqa: F811
    client.post("/routes", json=WORK)
    client.post("/routes", json=HOME)
    default = lambda: [r["name"] for r in client.get("/routes").json()["routes"] if r["default"]]  # noqa: E731
    assert default() == ["퇴근"]  # 18시
    monkeypatch.setattr(clock, "now", lambda: datetime(2026, 12, 15, 6, 50, tzinfo=clock.KST))
    assert default() == ["출근"]


ROUTE_LIST = {"response": {"header": {"resultCode": "00"}, "body": {"items": {"item": {"routeid": "ICB165000302", "routeno": 302, "startnodenm": "계양", "endnodenm": "송내"}}}}}
STOP_LIST = {"response": {"header": {"resultCode": "00"}, "body": {"items": {"item": [
    {"nodeid": "ICB2", "nodenm": "둘째", "nodeord": 2}, {"nodeid": "ICB1", "nodenm": "첫째", "nodeord": 1},
]}}}}


def fake_get(monkeypatch, pages, seen=None):
    class Res:
        def __init__(self, body):
            self.body = body

        def raise_for_status(self):
            pass

        def json(self):
            return self.body

    def get(url, params, timeout):
        if seen is not None:
            seen.append((url.rsplit("/", 1)[-1], params))
        body = pages[url.rsplit("/", 1)[-1]]
        if isinstance(body, Exception):
            raise body
        return Res(body)

    monkeypatch.setenv("DATA_GO_KR_API_KEY", "test-key")
    monkeypatch.setattr(bus_api.httpx, "get", get)


def test_bus_search_and_stops(client, monkeypatch):  # noqa: F811
    seen = []
    fake_get(monkeypatch, {"getRouteNoList": ROUTE_LIST, "getRouteAcctoThrghSttnList": STOP_LIST}, seen)
    found = client.get("/bus/search", params={"q": "302", "city_code": 23}).json()
    assert found["routes"] == [{"city_code": 23, "city": "인천", "route_id": "ICB165000302", "route_no": "302", "start": "계양", "end": "송내"}]
    assert seen[0][1]["serviceKey"] == "test-key" and seen[0][1]["routeNo"] == "302"
    stops = client.get("/bus/ICB165000302/stops", params={"city_code": 23}).json()
    assert [(s["stop_id"], s["name"], s["ord"], s["minutes_from_prev"]) for s in stops] == [("ICB1", "첫째", 1, 0), ("ICB2", "둘째", 2, 2)]


def test_bus_search_without_key_or_on_failure_is_502(client, monkeypatch):  # noqa: F811
    monkeypatch.delenv("DATA_GO_KR_API_KEY", raising=False)
    assert client.get("/bus/search", params={"q": "302"}).status_code == 502
    fake_get(monkeypatch, {"getRouteAcctoThrghSttnList": RuntimeError("down")})
    assert client.get("/bus/X/stops", params={"city_code": 23}).status_code == 502


def test_parse_items_shapes():
    ok = {"resultCode": "00"}
    assert bus_api.parse_items({"response": {"header": ok, "body": {"items": ""}}}) == []
    assert bus_api.parse_items({"response": {"header": ok, "body": {"items": {"item": {"a": 1}}}}}) == [{"a": 1}]
    for bad in [{}, {"response": {"header": {"resultCode": "30", "resultMsg": "KEY"}, "body": {}}}]:
        try:
            bus_api.parse_items(bad)
            raise AssertionError("should fail")
        except bus_api.BusApiError:
            pass


def test_stops_mark_the_way_back_and_stop_number(monkeypatch):
    """같은 이름이 가는 길·오는 길에 한 번씩 나온다. 상·하행 코드가 바뀐 뒤는 돌아오는 길(turn 1)."""
    rows = [
        {"nodeid": "A", "nodenm": "체육관", "nodeno": 42001, "nodeord": 1, "updowncd": 0},
        {"nodeid": "B", "nodenm": "종점", "nodeno": 42002, "nodeord": 2, "updowncd": 0},
        {"nodeid": "C", "nodenm": "체육관", "nodeno": 42003, "nodeord": 3, "updowncd": 1},
    ]
    monkeypatch.setattr(bus_api, "_items", lambda *a, **k: rows)
    assert [(s["name"], s["no"], s["turn"]) for s in bus_api.route_stops(23, "R")] == [("체육관", "42001", 0), ("종점", "42002", 0), ("체육관", "42003", 1)]
    monkeypatch.setattr(bus_api, "_items", lambda *a, **k: [{"nodeid": "A", "nodenm": "가", "nodeord": 1}])
    assert bus_api.route_stops(23, "R")[0]["turn"] is None
