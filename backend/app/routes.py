"""노선(FR-009, SPEC 2.3·3.2): 등록·수정·삭제, 버스 구간(leg) 나누기, 시각으로 기본 노선 고르기."""

import json
from datetime import datetime

from app import db
from app.constants import EVENING_FROM_HOUR, LEARN_RIDES, MINUTES_PER_STOP, TRANSFER_WAIT_MINUTES


def legs_of(stops: list[dict]) -> list[dict]:
    """정류장 목록을 버스 구간으로 나눈다. 타는 정류장에는 bus_no가 있고, 갈아타려고 내리는 정류장에는 transfer가 있다.
    같은 정류장에서 갈아타면 그 정류장에 transfer와 다음 bus_no가 함께 있고, 기다리는 분은 wait_minutes(없으면 기본값)."""
    legs: list[dict] = []
    i = 0
    while i < len(stops) - 1:
        board = stops[i]
        j = i + 1
        while j < len(stops) - 1 and not stops[j].get("transfer"):
            j += 1
        ride = stops[i + 1 : j + 1]
        minutes = sum(int(s.get("minutes_from_prev") or 0) for s in ride)
        count = sum(int(s.get("stops_from_prev") or max(1, round(int(s.get("minutes_from_prev") or 0) / MINUTES_PER_STOP))) for s in ride)
        wait = 0
        if legs:  # 앞 구간에서 내린 뒤 이 버스를 탈 때까지
            wait = int(board.get("wait_minutes") or TRANSFER_WAIT_MINUTES) if board.get("transfer") else int(board.get("minutes_from_prev") or 0)
        legs.append({
            "bus_no": board.get("bus_no"),
            "from": board["name"],
            "to": stops[j]["name"],
            "minutes": max(1, minutes),
            "stops": count,
            "wait_minutes": wait,
            "city_code": board.get("city_code"),
            "route_id": board.get("route_id"),
            "board_stop_id": board.get("stop_id"),
            "board_ord": board.get("stop_ord"),  # 타는 정류장이 그 버스 노선에서 몇 번째인지(있으면 버스 찾기에 쓴다)
            "alight_stop_id": stops[j].get("stop_id"),
        })
        if j >= len(stops) - 1:
            break
        i = j if stops[j].get("bus_no") else j + 1  # 다른 정류장으로 걸어가 타면 다음 줄이 타는 곳
    return legs


def total_minutes(legs: list[dict]) -> int:
    return sum(leg["minutes"] + leg["wait_minutes"] for leg in legs)


def learned(route_id: int, leg: int) -> int | None:
    """그 구간을 실제로 탄 최근 기록의 평균 분. 기록이 없으면 None(DEC-098)."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT minutes FROM leg_times WHERE route_id = ? AND leg = ? ORDER BY id DESC LIMIT ?", (route_id, leg, LEARN_RIDES)
        ).fetchall()
    return round(sum(r[0] for r in rows) / len(rows)) if rows else None


def _row(row) -> dict:
    route_id, name, type_, direction, stops = row
    stops = json.loads(stops)
    legs = legs_of(stops)
    for k, leg in enumerate(legs):  # 타 본 구간은 실제로 걸린 시간으로
        leg["minutes"] = learned(route_id, k) or leg["minutes"]
    return {
        "id": route_id,
        "name": name,
        "type": type_,
        "direction": direction,
        "stops": stops,
        "legs": legs,
        "minutes": total_minutes(legs),
        "buses": [leg["bus_no"] for leg in legs if leg["bus_no"]],
        "from": stops[0]["name"],
        "to": stops[-1]["name"],
    }


def list_routes(user_id: int, now: datetime) -> list[dict]:
    """내 노선. 지금 시각에 맞는 노선(오후 3시 전 출근, 이후 퇴근)에 default를 붙인다(SPEC 3.2)."""
    with db.connect() as conn:
        rows = conn.execute("SELECT id, name, type, direction, stops FROM routes WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
    out = [_row(r) for r in rows]
    want = "work" if now.hour < EVENING_FROM_HOUR else "home"
    chosen = next((r for r in out if r["direction"] == want), None)
    for r in out:
        r["default"] = r is chosen
    return out


def get(user_id: int, route_id: int) -> dict | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT id, name, type, direction, stops FROM routes WHERE id = ? AND user_id = ?", (route_id, user_id)
        ).fetchone()
    return _row(row) if row else None


def create(user_id: int, body: dict) -> dict:
    with db.connect() as conn:
        route_id = conn.execute(
            "INSERT INTO routes (user_id, name, type, direction, stops) VALUES (?, ?, ?, ?, ?)",
            (user_id, body["name"], body["type"], body["direction"], json.dumps(body["stops"], ensure_ascii=False)),
        ).lastrowid
    return get(user_id, route_id)


def update(user_id: int, route_id: int, body: dict) -> dict | None:
    with db.connect() as conn:
        changed = conn.execute(
            "UPDATE routes SET name = ?, type = ?, direction = ?, stops = ? WHERE id = ? AND user_id = ?",
            (body["name"], body["type"], body["direction"], json.dumps(body["stops"], ensure_ascii=False), route_id, user_id),
        ).rowcount
        conn.execute("DELETE FROM leg_times WHERE route_id = ? AND user_id = ?", (route_id, user_id))  # 노선을 고치면 다시 배운다
    return get(user_id, route_id) if changed else None


def delete(user_id: int, route_id: int) -> bool:
    with db.connect() as conn:
        conn.execute("DELETE FROM leg_times WHERE route_id = ? AND user_id = ?", (route_id, user_id))
        return bool(conn.execute("DELETE FROM routes WHERE id = ? AND user_id = ?", (route_id, user_id)).rowcount)
