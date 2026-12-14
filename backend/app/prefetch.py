"""계획 미리 만들기·재사용(FR-002, SPEC 4.1 미리 만들기·비용 제한, DEC-020).

노선(task13)이 없는 지금은 가장 최근 계획의 이동 분 + 기본 컨디션으로 "시간만" 계획을 뒤에서 만든다.
출발 때 조건(이동 분·컨디션·노선)이 같고 30분 안이면 그 계획을 쓴다. 출발하지 않은 계획은 30분 뒤 지운다.
"""

import asyncio
import json
import logging
import threading

from app import db, plans, routes, tts

log = logging.getLogger(__name__)
KEEP_MINUTES = 30  # 이 시간 안이면 재사용, 지나면 출발하지 않은 계획 삭제
DAILY_LIMIT = 4  # 하루 최대(한국 시간 날짜 기준)
_building: set[int] = set()  # 이 프로세스에서 지금 만드는 기록 id. 서버가 다시 시작되면 비어 실패로 본다
_progress: dict[int, list[dict]] = {}  # 만드는 중인 기록의 SSE 이벤트. 출발이 끼어들면 이 단계를 이어 보여 준다
_lock = threading.Lock()

# 상태: building(만드는 중) → ready(계획 있음) → used(출발에 씀) | deleted(30분 지나 지움), 또는 failed
FRESH = f"created_at > datetime('now', '-{KEEP_MINUTES} minutes')"
MATCH = (
    "SELECT id, status, plan_id FROM prefetches WHERE user_id = ? AND minutes = ? AND condition = ? "
    f"AND route_id IS ? AND status IN ('building', 'ready', 'used') AND {FRESH} ORDER BY id DESC"
)


def _audio_ids(plan: dict) -> list[str]:
    ids = [s.get("audio_id") for s in plan.get("segments", [])]
    for q in plan.get("quiz", []):
        ids += [q.get("ear", {}).get("audio_id"), q.get("eye", {}).get("audio_id"), q.get("explanation_audio_id")]
    return [a for a in ids if a]


def _cleanup(conn, user_id: int) -> None:
    """출발하지 않은 미리 만든 계획을 30분 뒤 지운다(계획·mp3). 기록은 하루 횟수를 세려고 남긴다."""
    old = conn.execute(
        f"SELECT id, plan_id FROM prefetches WHERE user_id = ? AND status = 'ready' AND NOT {FRESH}", (user_id,)
    ).fetchall()
    for row_id, plan_id in old:
        found = conn.execute("SELECT plan FROM plans WHERE id = ? AND finished_at IS NULL", (plan_id,)).fetchone()
        if found:
            conn.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
            for audio_id in _audio_ids(json.loads(found[0])):
                tts.remove(audio_id)
        conn.execute("UPDATE prefetches SET status = 'deleted' WHERE id = ?", (row_id,))


def _match(conn, user_id: int, req: dict) -> tuple | None:
    """같은 조건으로 30분 안에 만든(또는 만드는 중인) 기록. 이 프로세스에서 만들고 있지 않은 building은 버린다.
    출발에 쓴(used) 계획도 아직 끝내지 않았으면 다시 준다: 앱 새로고침·개발 모드 두 번 요청에도 같은 계획(DEC-081)."""
    for row_id, status, plan_id in conn.execute(
        MATCH, (user_id, req["minutes"], req["condition"], req.get("route_id"))
    ).fetchall():
        if status == "building" and row_id not in _building:
            continue
        if status == "used" and not conn.execute(
            "SELECT 1 FROM plans WHERE id = ? AND finished_at IS NULL", (plan_id,)
        ).fetchone():
            continue
        return row_id, status, plan_id
    return None


def _build(user_id: int, row_id: int, req: dict) -> None:
    events = _progress[row_id]
    try:
        plans.build_plan(user_id, req, events.append, threading.Event())  # 앱 연결과 상관없이 끝까지 만든다
        plan_id = events[-1].get("plan_id") if events else None
        with db.connect() as conn:
            conn.execute(
                "UPDATE prefetches SET status = ?, plan_id = ? WHERE id = ?",
                ("ready" if plan_id else "failed", plan_id, row_id),
            )
        if plan_id:
            plans.start_filling(user_id, plan_id)  # 뒤에서 도니 모든 구간 mp3까지(SPEC 4.1 구현 결정)
    except Exception:
        log.exception("미리 만들기 실패")
        with db.connect() as conn:
            conn.execute("UPDATE prefetches SET status = 'failed' WHERE id = ?", (row_id,))
    finally:
        with _lock:
            _building.discard(row_id)
            _progress.pop(row_id, None)


def _minutes(conn, user_id: int, route_id: int | None) -> int | None:
    """미리 만들 이동 분: 노선을 골랐으면 그 노선의 예상 분(task13), 아니면 가장 최근 계획의 이동 분. 없으면 None."""
    route = routes.get(user_id, route_id) if route_id else None
    if route:
        return route["minutes"]
    latest = conn.execute("SELECT minutes FROM plans WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)).fetchone()
    return latest[0] if latest else None


def start(user_id: int, route_id: int | None, condition: str) -> dict:
    """홈 진입 때 부른다. {plan_id, ready}: 만든 계획이 있으면 그 id와 True, 만드는 중이거나 만들지 않으면 None·False."""
    with _lock, db.connect() as conn:
        _cleanup(conn, user_id)
        minutes = _minutes(conn, user_id, route_id)
        if minutes is None:  # 첫 사용: 기준이 될 이동 분이 없어 만들지 않는다(DEC-020)
            return {"plan_id": None, "ready": False}
        req = {"minutes": minutes, "condition": condition, "route_id": route_id}
        found = _match(conn, user_id, req)
        if found:  # 이미 출발에 쓴(used) 계획은 "준비됨"으로 알리지 않는다
            return {"plan_id": found[2] if found[1] == "ready" else None, "ready": found[1] == "ready"}
        today = conn.execute(
            "SELECT COUNT(*) FROM prefetches WHERE user_id = ? "
            "AND date(created_at, '+9 hours') = date('now', '+9 hours')",
            (user_id,),
        ).fetchone()[0]
        if today >= DAILY_LIMIT:
            return {"plan_id": None, "ready": False}
        row_id = conn.execute(
            "INSERT INTO prefetches (user_id, minutes, condition, route_id, status) VALUES (?, ?, ?, ?, 'building')",
            (user_id, req["minutes"], condition, route_id),
        ).lastrowid
        _building.add(row_id)
        _progress[row_id] = []
    threading.Thread(target=_build, args=(user_id, row_id, req), daemon=True).start()
    return {"plan_id": None, "ready": False}


def status(user_id: int, route_id: int | None, condition: str) -> dict:
    """홈 표시용 재조회(GET /plans/prefetch, DEC-083). 만들지도 지우지도 않고 출발하면 쓸 계획이 있는지만 본다.
    {plan_id, ready, building}: 쓸 계획이 있으면 그 id·ready, 만드는 중이면 building, 둘 다 아니면 모두 없음."""
    with _lock, db.connect() as conn:
        minutes = _minutes(conn, user_id, route_id)
        found = minutes and _match(conn, user_id, {"minutes": minutes, "condition": condition, "route_id": route_id})
    if not found or found[1] == "used":  # 이미 출발에 쓴 계획은 홈에서 "준비됐어요"로 알리지 않는다
        return {"plan_id": None, "ready": False, "building": False}
    if found[1] == "building":
        return {"plan_id": None, "ready": False, "building": True}
    return {"plan_id": found[2], "ready": True, "building": False}


def claim(user_id: int, req: dict) -> tuple[str, int | None] | None:
    """출발 때 부른다. ('ready', plan_id)면 그 계획을 쓴다(used로 바꿈), ('building', 기록 id)면 기다린다, None이면 새로."""
    if req.get("topic"):  # 미리 만들기는 주제 없이 만든다
        return None
    with _lock, db.connect() as conn:
        _cleanup(conn, user_id)
        found = _match(conn, user_id, req)
        if not found:
            return None
        row_id, status, plan_id = found
        if status == "building":
            return "building", row_id
        conn.execute("UPDATE prefetches SET status = 'used' WHERE id = ?", (row_id,))
        return "ready", plan_id


async def plan_events(user_id: int, req: dict, is_disconnected):
    """POST /plans SSE. 같은 조건의 미리 만든 계획이 있으면 진행 단계 없이 바로 {plan_id}(SPEC 4.1),
    아직 만드는 중이면 그 진행 단계를 이어 보내며 끝날 때까지 기다린다(DEC-083). 없거나 실패했으면 새로 만든다."""
    steps: list[dict] = []  # 지켜보는 미리 만들기의 이벤트(기록이 끝나 _progress에서 빠져도 붙잡아 둔다)
    sent = 0
    while True:
        found = claim(user_id, req)
        if found is None:
            break
        if found[0] == "building":
            steps = _progress.get(found[1], steps)
        for event in steps[sent:]:
            if "step" in event:  # 마지막 {plan_id}·{error}는 보내지 않는다: 쓸 계획은 claim이 정한다
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        sent = len(steps)
        if found[0] == "ready":
            yield f"data: {json.dumps({'plan_id': found[1]})}\n\n"
            return
        if await is_disconnected():  # 앱이 떠나도 미리 만들기는 그대로 둔다
            return
        await asyncio.sleep(plans.POLL_SEC)
    async for chunk in plans.plan_events(user_id, req, is_disconnected):
        yield chunk
