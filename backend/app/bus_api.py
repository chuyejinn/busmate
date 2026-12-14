"""공공 버스 API(FR-011, SPEC 5.1·5.3): 국토교통부 TAGO 버스위치정보·도착정보·노선정보(DEC-090).
키는 환경변수 DATA_GO_KR_API_KEY로만 받는다. 키가 없거나 호출이 실패하면 BusApiError → 시간 기준으로 넘어간다."""

import os

import httpx

from app.constants import BUS_CITIES, MINUTES_PER_STOP

BASE = "https://apis.data.go.kr/1613000"
TIMEOUT = 8.0


class BusApiError(Exception):
    """키 없음·호출 실패·형식 오류."""


def has_key() -> bool:
    return bool(os.getenv("DATA_GO_KR_API_KEY"))


def _items(service: str, operation: str, **params) -> list[dict]:
    key = os.getenv("DATA_GO_KR_API_KEY", "")
    if not key:
        raise BusApiError("no key")
    try:
        res = httpx.get(
            f"{BASE}/{service}/{operation}",
            params={"serviceKey": key, "_type": "json", "numOfRows": 300, "pageNo": 1, **params},
            timeout=TIMEOUT,
        )
        res.raise_for_status()
        return parse_items(res.json())
    except BusApiError:
        raise
    except Exception as e:  # 네트워크·JSON 오류(키 오류는 XML로 온다)
        raise BusApiError(repr(e)) from e


def parse_items(data: dict) -> list[dict]:
    """TAGO 응답에서 item 목록을 꺼낸다. 결과가 없으면 items가 빈 글자, 1건이면 item이 dict로 온다."""
    try:
        header = data["response"]["header"]
        if str(header.get("resultCode")) not in ("00", "0"):
            raise BusApiError(f"result {header.get('resultCode')}: {header.get('resultMsg')}")
        items = data["response"]["body"]["items"]
    except (KeyError, TypeError) as e:
        raise BusApiError(f"shape: {e!r}") from e
    if not items:
        return []
    item = items.get("item", [])
    return item if isinstance(item, list) else [item]


def locations(city_code: int, route_id: str) -> list[dict]:
    """그 노선을 지금 달리는 버스들: [{plate, stop_id, stop_name, ord}]."""
    rows = _items("BusLcInfoInqireService", "getRouteAcctoBusLcList", cityCode=city_code, routeId=route_id)
    return [
        {"plate": str(r["vehicleno"]), "stop_id": str(r["nodeid"]), "stop_name": r.get("nodenm", ""), "ord": int(r["nodeord"])}
        for r in rows
        if r.get("vehicleno") and r.get("nodeid") and r.get("nodeord") is not None
    ]


def arrival_minutes(city_code: int, stop_id: str, route_id: str) -> int | None:
    """그 정류장에 그 노선 버스가 몇 분 뒤 오는지(가장 빠른 것). 정보가 없으면 None."""
    rows = _items(
        "ArvlInfoInqireService", "getSttnAcctoSpcifyRouteBusArvlPrearngeInfoList",
        cityCode=city_code, nodeId=stop_id, routeId=route_id,
    )
    secs = [int(r["arrtime"]) for r in rows if r.get("arrtime") is not None]
    return max(0, round(min(secs) / 60)) if secs else None


def search_routes(query: str, city_code: int | None = None) -> list[dict]:
    """버스 번호 검색(노선 추가용). 도시를 주지 않으면 자주 쓰는 도시(BUS_CITIES)를 모두 찾는다."""
    cities = [c for c in BUS_CITIES if city_code in (None, c["city_code"])] or [{"city_code": city_code, "name": ""}]
    out, errors = [], 0
    for city in cities:
        try:
            rows = _items("BusRouteInfoInqireService", "getRouteNoList", cityCode=city["city_code"], routeNo=query)
        except BusApiError:
            errors += 1
            continue
        out += [
            {
                "city_code": city["city_code"],
                "city": city["name"],
                "route_id": str(r["routeid"]),
                "route_no": str(r["routeno"]),
                "start": r.get("startnodenm", ""),
                "end": r.get("endnodenm", ""),
            }
            for r in rows
        ]
    if errors == len(cities):
        raise BusApiError("search failed")
    return out


def route_stops(city_code: int, route_id: str) -> list[dict]:
    """노선의 정류장 목록과 정류장 사이 예상 분(정보가 없어 한 정거장 약 2분으로 둔다).

    같은 이름의 정류장이 가는 길·오는 길에 한 번씩 나오므로 `turn`(0 = 기점→종점, 1 = 돌아오는 길)과
    정류장 번호 `no`를 함께 준다. 상·하행 코드(updowncd)가 바뀌는 곳을 회차로 본다. 코드가 없으면 turn은 None.
    """
    rows = _items("BusRouteInfoInqireService", "getRouteAcctoThrghSttnList", cityCode=city_code, routeId=route_id)
    rows = sorted(rows, key=lambda r: int(r["nodeord"]))
    out, turn = [], 0
    first = rows[0].get("updowncd") if rows else None
    for i, r in enumerate(rows):
        code = r.get("updowncd")
        if code is not None and str(code) != str(first):
            turn = 1
        out.append({
            "stop_id": str(r["nodeid"]),
            "name": r.get("nodenm", ""),
            "no": str(r.get("nodeno") or ""),
            "ord": int(r["nodeord"]),
            "turn": None if first is None else turn,
            "minutes_from_prev": MINUTES_PER_STOP if i else 0,
        })
    return out
