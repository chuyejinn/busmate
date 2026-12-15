"""이동 중 위치(FR-009·011, SPEC 5.1·5.3·5.5): "탔어요", 시간 기준 위치, 내 버스 따라가기, 환승, 하차 알림, 재계획.

상태는 trips.state(JSON)에 둔다: legs(버스 구간), leg(지금 구간), boarded(구간별 탑승 시각), tracking(time | bus_api),
plate(따라가는 버스 번호판, 이동이 끝나면 지운다), alerted(알림을 보낸 구간)."""

import json
import logging
import math
from datetime import datetime, timedelta

from app import bus_api, clock, db, push, routes
from app.constants import ALERT_STOPS, BUS_FAIL_LIMIT, FIND_BUS_MINUTES, PACE_MIN_STOPS, PUSH_COPY, REPLAN_GAP_MINUTES

log = logging.getLogger(__name__)
POLL_SEC = 55  # 버스 위치는 1분마다 확인한다(SPEC 5.1)
EXTEND_MAX = 10  # 시간이 남을 때 듣기 구간을 늘리는 상한(분)


def _plan(user_id: int, plan_id: int):
    with db.connect() as conn:
        return conn.execute(
            "SELECT minutes, route_id, plan, finished_at FROM plans WHERE id = ? AND user_id = ?", (plan_id, user_id)
        ).fetchone()


def _load(plan_id: int) -> tuple[dict | None, bool]:
    with db.connect() as conn:
        row = conn.execute("SELECT state, active FROM trips WHERE plan_id = ?", (plan_id,)).fetchone()
    return (json.loads(row[0]), bool(row[1])) if row else (None, True)


def _save(user_id: int, plan_id: int, state: dict, active: bool = True) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO trips (plan_id, user_id, active, state) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(plan_id) DO UPDATE SET active = excluded.active, state = excluded.state",
            (plan_id, user_id, int(active), json.dumps(state, ensure_ascii=False)),
        )


def _new_state(user_id: int, minutes: int, route_id: int | None) -> dict:
    route = routes.get(user_id, route_id) if route_id else None
    if route and route["legs"]:
        legs, name = route["legs"], route["name"]
    else:  # 노선 없이 시간만: 한 구간, 정류장 없음(SPEC 5.1 시간 기준)
        legs = [{"bus_no": None, "from": None, "to": None, "minutes": minutes, "stops": None, "wait_minutes": 0}]
        name = None
    return {
        "route_name": name, "legs": legs, "leg": 0, "boarded": [], "tracking": "time", "plate": None,
        "candidates": [], "alight_ord": None, "bus_ord": None, "fails": 0, "polled_at": None,
        "wait_since": None, "arrival": None, "alerted": [], "why": None, "replans": 0, "replanned_delay": 0, "timed": [],
    }


def _dt(text: str) -> datetime:
    return datetime.fromisoformat(text)


def _tail(plate: str) -> str:
    return plate[-4:]


def _to_time(state: dict) -> None:
    """시간 기준으로 바꾼다: 버스를 못 찾았거나 호출이 3번 연속 실패했다(SPEC 5.1)."""
    state.update(tracking="time", plate=None, candidates=[], bus_ord=None, alight_ord=None, fails=0)


def _find_bus(state: dict, leg: dict, elapsed: float = 0) -> None:
    """방금 탄 정류장에 있는 버스를 찾는다. 1대면 바로 따라가고, 2대 이상이면 후보로 두고 번호판을 묻는다.
    못 찾으면 까닭을 why에 남긴다(no_ids 노선에 버스 정보 없음 / api_error 호출 실패 / not_found 그 자리에 버스 없음).
    탄 뒤 elapsed분이 지나 다시 찾을 때는 그동안 갔을 만큼 앞쪽 정류장까지 본다(DEC-098)."""
    _to_time(state)
    state["polled_at"] = clock.now().isoformat()
    if not (leg.get("city_code") and leg.get("route_id") and leg.get("board_stop_id")):
        state["why"] = "no_ids"
        return
    try:
        buses = bus_api.locations(leg["city_code"], leg["route_id"])
    except bus_api.BusApiError as e:
        log.info("버스 위치를 받지 못해 시간 기준으로: %s", e)
        state["why"] = "api_error"
        return
    found = [b for b in buses if b["stop_id"] == str(leg["board_stop_id"])] if elapsed < 1 else []
    if not found and leg.get("board_ord") is not None:  # 정보가 30초~1분 늦어 한 정거장 지나 있을 수 있다
        first = int(leg["board_ord"])
        ahead = 1 + math.ceil(elapsed * leg["stops"] / leg["minutes"])
        found = [b for b in buses if first <= b["ord"] <= first + ahead]
    if len(found) == 1:
        _follow(state, leg, found[0])
    elif found:
        state["candidates"], state["why"] = found, None
    else:
        state["why"] = "not_found"


def _follow(state: dict, leg: dict, bus: dict) -> None:
    board_ord = int(leg["board_ord"]) if leg.get("board_ord") is not None else bus["ord"]
    state.update(
        tracking="bus_api", plate=bus["plate"], candidates=[], bus_ord=bus["ord"],
        alight_ord=board_ord + leg["stops"], fails=0, polled_at=clock.now().isoformat(), why=None,
    )


def _poll(state: dict, leg: dict, now: datetime) -> None:
    """1분마다 따라가는 버스의 마지막 정류장을 확인한다. 3번 연속 실패하면 시간 기준으로."""
    if state["polled_at"] and (now - _dt(state["polled_at"])).total_seconds() < POLL_SEC:
        return
    state["polled_at"] = now.isoformat()
    try:
        buses = bus_api.locations(leg["city_code"], leg["route_id"])
        bus = next((b for b in buses if b["plate"] == state["plate"]), None)
        if bus is None:
            raise bus_api.BusApiError("bus not in list")
        state["bus_ord"], state["fails"] = bus["ord"], 0
    except bus_api.BusApiError as e:
        state["fails"] += 1
        log.info("버스 위치 확인 실패 %d번: %s", state["fails"], e)
        if state["fails"] >= BUS_FAIL_LIMIT:
            _to_time(state)
            state["why"] = "lost"


def _pace(state: dict, leg: dict, elapsed: float) -> float:
    """한 정거장에 걸리는 분. 몇 정거장 지나 보면 오늘 실제로 걸린 속도를 쓴다(막히는 길 반영, DEC-098)."""
    passed = state["bus_ord"] - (state["alight_ord"] - leg["stops"])
    return elapsed / passed if passed >= PACE_MIN_STOPS else leg["minutes"] / leg["stops"]


def _learn(user_id: int, route_id: int | None, k: int, minutes: float) -> None:
    """버스를 따라가 실제로 걸린 분을 남긴다. 다음 계획은 이 기록의 평균으로 짠다(routes.learned)."""
    if route_id:
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO leg_times (user_id, route_id, leg, minutes) VALUES (?, ?, ?, ?)",
                (user_id, route_id, k, max(1, round(minutes))),
            )


def _segment_at(plan: dict, minutes: float) -> int:
    """이동을 시작한 뒤 minutes분이 지났을 때 시간으로 본 구간 번호."""
    passed = 0
    for i, s in enumerate(plan["segments"]):
        if s["kind"] == "rest":
            continue
        passed += s["minutes"]
        if minutes < passed:
            return i
    return len(plan["segments"]) - 1


def _planned_start(legs: list[dict], k: int) -> int:
    """이동을 시작한 뒤 k번째 구간에 타기까지 예상 분."""
    return sum(leg["minutes"] for leg in legs[:k]) + sum(leg["wait_minutes"] for leg in legs[1 : k + 1])


def _remaining(legs: list[dict], k: int) -> int:
    """k번째 구간에 탄 순간부터 도착까지 예상 분."""
    return sum(leg["minutes"] for leg in legs[k:]) + sum(leg["wait_minutes"] for leg in legs[k + 1 :])


def board(user_id: int, plan_id: int, leg_index: int | None = None, segment_index: int | None = None) -> dict | None:
    """"탔어요". 처음이면 첫 구간, 환승이면 다음 구간으로 넘어가 다시 맞춘다. 예상과 벌어졌으면 남은 구간을 재계획한다."""
    row = _plan(user_id, plan_id)
    if not row or row[3]:
        return None
    minutes, route_id, plan, _ = row
    plan = json.loads(plan)
    state, _ = _load(plan_id)
    state = state or _new_state(user_id, minutes, route_id)
    legs, now = state["legs"], clock.now()
    k = len(state["boarded"]) if leg_index is None else leg_index
    if not 0 <= k < len(legs) or k > len(state["boarded"]):
        return {"error": "leg"}
    delay, replanned = 0, False
    if k == len(state["boarded"]):  # 새로 탄 구간. 이미 탄 구간을 다시 누르면 그대로 둔다
        state["boarded"].append(now.isoformat())
        state.update(leg=k, wait_since=None, arrival=None, replanned_delay=0)
        _find_bus(state, legs[k])
        if k > 0:
            since_start = (now - _dt(state["boarded"][0])).total_seconds() / 60
            delay = round(since_start - _planned_start(legs, k))
            at = _segment_at(plan, since_start) if segment_index is None else segment_index
            replanned = bool((replan(user_id, plan_id, _remaining(legs, k), at) or {}).get("changed"))
    _save(user_id, plan_id, state)
    return {
        "leg": state["leg"],
        "tracking": state["tracking"],
        "candidates": [{"plate_no": b["plate"], "tail": _tail(b["plate"])} for b in state["candidates"]],
        "delay_minutes": delay,
        "replanned": replanned,
    }


def confirm(user_id: int, plan_id: int, plate_no: str | None) -> dict | None:
    """후보가 2대 이상일 때 "번호판 끝자리 1234 맞아요?"의 답. 고르지 않으면(None) 시간 기준."""
    state, active = _load(plan_id)
    if state is None or not active or not _plan(user_id, plan_id):
        return None
    bus = next((b for b in state["candidates"] if b["plate"] == plate_no), None)
    if bus:
        _follow(state, state["legs"][state["leg"]], bus)
    else:
        _to_time(state)
    _save(user_id, plan_id, state)
    return {"tracking": state["tracking"], "tail": _tail(state["plate"]) if state["plate"] else None}


def _next_bus(state: dict, nxt: dict, now: datetime) -> int | None:
    """환승 버스가 몇 분 뒤 오는지(공공 도착정보, 1분마다). 못 받으면 None."""
    if not (nxt.get("city_code") and nxt.get("route_id") and nxt.get("board_stop_id") and bus_api.has_key()):
        return None
    cached = state["arrival"]
    if cached and (now - _dt(cached["at"])).total_seconds() < POLL_SEC:
        return cached["minutes"]
    try:
        minutes = bus_api.arrival_minutes(nxt["city_code"], nxt["board_stop_id"], nxt["route_id"])
    except bus_api.BusApiError:
        minutes = None
    state["arrival"] = {"at": now.isoformat(), "minutes": minutes}
    return minutes


def position(user_id: int, plan_id: int) -> dict | None:
    """GET /plans/{id}/position: 현재 구간, 남은 정류장, 지연 분, 환승 버스 도착 분, 추적 방식(SPEC 9).
    내릴 곳 2정거장 전이 되면 그 구간에서 한 번 푸시를 보낸다(SPEC 5.5)."""
    row = _plan(user_id, plan_id)
    if not row:
        return None
    minutes, route_id, plan, finished = row
    plan = json.loads(plan)
    state, active = _load(plan_id)
    saved = json.dumps(state, sort_keys=True) if state else None
    state = state or _new_state(user_id, minutes, route_id)
    legs, k, now = state["legs"], state["leg"], clock.now()
    total = routes.total_minutes(legs)
    out = {
        "started": bool(state["boarded"]),
        "tracking": state["tracking"],
        "route_name": state["route_name"],
        "leg": k,
        "legs": [
            {
                "bus_no": leg["bus_no"], "from": leg["from"], "to": leg["to"], "minutes": leg["minutes"],
                "wait_minutes": leg["wait_minutes"],
                "start_pct": round(100 * _planned_start(legs, i) / total),
                "end_pct": round(100 * (_planned_start(legs, i) + leg["minutes"]) / total),
            }
            for i, leg in enumerate(legs)
        ],
        "phase": "done" if finished or not active else "ready",
        "stops_left": None, "minutes_left": None, "delay_minutes": 0, "next_bus_minutes": None, "next_bus_estimated": False,
        "alert": None, "progress": 0, "segment_index": 0, "boarded_at": None,
        "arrive_time": (now + timedelta(minutes=total)).strftime("%H:%M"),
        "candidates": [{"plate_no": b["plate"], "tail": _tail(b["plate"])} for b in state["candidates"]],
        "plate_tail": _tail(state["plate"]) if state["plate"] else None,
        "why": state.get("why"), "replans": state.get("replans", 0),
    }
    if not state["boarded"] or finished or not active:
        return out
    leg, last = legs[k], k == len(legs) - 1
    elapsed = (now - _dt(state["boarded"][k])).total_seconds() / 60
    if state["tracking"] == "bus_api":
        _poll(state, leg, now)
    elif (  # 탈 때 버스를 못 찾았으면 처음 몇 분 동안 1분마다 다시 찾는다
        state.get("why") in ("not_found", "api_error") and not state["candidates"] and elapsed <= FIND_BUS_MINUTES
        and (now - _dt(state["polled_at"])).total_seconds() >= POLL_SEC
    ):
        _find_bus(state, leg, elapsed)
    if state["tracking"] == "bus_api":
        stops_left = max(0, state["alight_ord"] - state["bus_ord"])
        minutes_left = math.ceil(stops_left * _pace(state, leg, elapsed))
        delay = round(elapsed + minutes_left - leg["minutes"])
        arrived = stops_left == 0
        if arrived and k not in state.setdefault("timed", []):
            state["timed"].append(k)
            _learn(user_id, route_id, k, elapsed)
    else:
        left = max(0.0, leg["minutes"] - elapsed)
        minutes_left = math.ceil(left)
        stops_left = math.ceil(left * leg["stops"] / leg["minutes"]) if leg["stops"] else None
        delay, arrived = 0, left <= 0
    rest_after = _remaining(legs, k) - leg["minutes"]
    done = _planned_start(legs, k) + leg["minutes"] - minutes_left
    if arrived and not last:
        phase, nxt = "waiting", legs[k + 1]
        if not state["wait_since"]:
            state["wait_since"] = now.isoformat()
        waited = (now - _dt(state["wait_since"])).total_seconds() / 60
        coming = _next_bus(state, nxt, now)
        out["next_bus_minutes"] = coming if coming is not None else max(0, math.ceil(nxt["wait_minutes"] - waited))
        out["next_bus_estimated"] = coming is None
        done += min(waited, nxt["wait_minutes"])
        rest_after -= min(waited, nxt["wait_minutes"])
    else:
        phase = "arrived" if arrived else "riding"
    if phase == "riding" and leg["to"] and stops_left is not None and stops_left <= ALERT_STOPS:
        out["alert"] = "alight" if last else "transfer"
        if not last:
            coming = _next_bus(state, legs[k + 1], now)
            if coming is not None:  # "내리고 4분 뒤 도착해요"
                out["next_bus_minutes"] = max(0, coming - minutes_left)
            else:
                out["next_bus_minutes"], out["next_bus_estimated"] = legs[k + 1]["wait_minutes"], True
        if k not in state["alerted"]:
            state["alerted"].append(k)
            body = (
                PUSH_COPY["alight_body"](leg["to"], stops_left)
                if last
                else PUSH_COPY["transfer_body"](leg["to"], stops_left, legs[k + 1]["bus_no"] or "")
            )
            push.send(user_id, PUSH_COPY["alight_title"], body, f"alight-{plan_id}-{k}")
    since_start = (now - _dt(state["boarded"][0])).total_seconds() / 60
    at = _segment_at(plan, since_start)
    # 달리는 중에 예상과 벌어지면 남은 구간을 다시 맞춘다. 같은 지연으로 되풀이하지 않는다(DEC-098)
    if phase == "riding" and state["tracking"] == "bus_api" and abs(delay - state.get("replanned_delay", 0)) >= REPLAN_GAP_MINUTES:
        state["replanned_delay"] = delay
        ends = sum(s["minutes"] for s in plan["segments"][: at + 1] if s["kind"] != "rest")
        left = minutes_left + max(0, rest_after) - max(0, ends - since_start)
        if (replan(user_id, plan_id, round(left), at) or {}).get("changed"):
            state["replans"] = state.get("replans", 0) + 1
    out.update(
        tracking=state["tracking"], phase=phase, stops_left=stops_left, minutes_left=minutes_left, delay_minutes=delay,
        progress=max(0, min(100, round(100 * done / total))), segment_index=at,
        boarded_at=_dt(state["boarded"][0]).strftime("%H:%M"),
        arrive_time=(now + timedelta(minutes=minutes_left + max(0, rest_after))).strftime("%H:%M"),
        plate_tail=_tail(state["plate"]) if state["plate"] else None,
        why=state.get("why"), replans=state.get("replans", 0),
    )
    if json.dumps(state, sort_keys=True) != saved:
        _save(user_id, plan_id, state)
    return out


def end(user_id: int, plan_id: int) -> str | None:
    """이동이 끝났다: 번호판과 후보를 지우고(PRD 8장 보안) 도착 정류장 이름을 돌려준다."""
    state, _ = _load(plan_id)
    if state is None:
        return None
    _to_time(state)
    _save(user_id, plan_id, state, active=False)
    return state["legs"][-1]["to"] if state["boarded"] else None


def active_plans() -> list[tuple[int, int]]:
    with db.connect() as conn:
        return conn.execute("SELECT user_id, plan_id FROM trips WHERE active = 1").fetchall()


def replan(user_id: int, plan_id: int, remaining_minutes: int, segment_index: int) -> dict | None:
    """남은 이동 분에 남은 구간을 다시 맞춘다(SPEC 5.1). LLM을 부르지 않고 규칙으로 한다(DEC-093).
    모자라면 아직 음성을 만들지 않은 듣기 구간을 뒤에서부터 줄이고, 그래도 넘치면 뒤 구간부터 쉰다(kind "rest").
    정리 구간은 남긴다. 남으면 아직 만들지 않은 마지막 듣기 구간을 늘린다."""
    with db.connect() as conn:
        row = conn.execute(
            "SELECT plan FROM plans WHERE id = ? AND user_id = ? AND finished_at IS NULL", (plan_id, user_id)
        ).fetchone()
        if not row:
            return None
        plan = json.loads(row[0])
        segs = plan["segments"]
        rest = [i for i in range(segment_index + 1, len(segs)) if segs[i]["kind"] != "rest"]
        gap = sum(segs[i]["minutes"] for i in rest) - remaining_minutes
        changed: list[int] = []
        body = [i for i in rest if segs[i]["kind"] != "summary"]
        if gap >= REPLAN_GAP_MINUTES:
            for i in reversed(body):
                s = segs[i]
                if gap > 0 and s["kind"] == "listen" and not s.get("audio_id") and s["minutes"] > 1:
                    cut = min(gap, s["minutes"] - 1)
                    s["minutes"] -= cut
                    gap -= cut
                    changed.append(i)
            for i in reversed(body):
                s = segs[i]
                if gap >= REPLAN_GAP_MINUTES and s["minutes"] <= gap:  # 조금 넘치는 것은 그대로 둔다
                    gap -= s["minutes"]
                    s.update(skipped_kind=s["kind"], kind="rest")
                    changed.append(i)
        elif gap <= -REPLAN_GAP_MINUTES:
            target = next((i for i in reversed(body) if segs[i]["kind"] == "listen" and not segs[i].get("audio_id")), None)
            if target is not None:
                segs[target]["minutes"] += min(-gap, EXTEND_MAX)
                changed.append(target)
        if changed:
            plan["listen_minutes"] = sum(s["minutes"] for s in segs if s["kind"] == "listen")
            conn.execute("UPDATE plans SET plan = ? WHERE id = ?", (json.dumps(plan, ensure_ascii=False), plan_id))
    return {
        "changed": sorted(set(changed)),
        "planned_minutes": sum(segs[i]["minutes"] for i in rest if segs[i]["kind"] != "rest"),
        "remaining_minutes": remaining_minutes,
    }
