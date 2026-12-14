"""정리 카드(FR-005, SPEC 7): 진행 저장, 공부 시간·정답률, 오늘 배운 3가지, 내일은 이것부터."""

import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from app import db, llm, missions, stats, tools, trip

log = logging.getLogger(__name__)
KST = ZoneInfo("Asia/Seoul")

LEARNED_SYSTEM = """너는 버스에서 공부를 마친 학습자의 정리 카드에 '오늘 배운 3가지'를 쓴다.
- 주어진 구간 글에서 배운 내용 3가지를 한 문장씩, 해요체로 30자 안팎으로 쓴다. 구간이 적으면 그 수만큼 쓴다.
- segment에는 그 내용이 나온 구간 번호를 적는다.
- 주어진 글에 없는 내용은 지어내지 않는다."""

LEARNED_SCHEMA = {
    "type": "object",
    "properties": {
        "learned": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"text": {"type": "string"}, "segment": {"type": "integer"}},
                "required": ["text", "segment"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["learned"],
    "additionalProperties": False,
}


def _titles(studied: list[dict]) -> list[dict]:
    """LLM이 실패하면 들은 구간 제목과 출처를 그대로(꾸며 쓰지 않는다)."""
    seen = list({s["title"]: s for s in studied}.values())  # 4분 상한으로 나뉜 같은 제목은 하나로(DEC-017)
    return [{"text": s["title"], "source_pages": s["source_pages"]} for s in seen[:3]]


def learned(studied: list[dict]) -> list[dict]:
    """들은 구간으로 배운 3가지. 출처는 LLM이 고른 구간의 source_pages를 붙인다."""
    if not studied:
        return []
    prompt = "\n\n".join(
        f"{n}. 제목: {s['title']}\n출처: {', '.join(s['source_pages'])}\n글: {s['script']}" for n, s in enumerate(studied, 1)
    )
    try:
        out, _ = llm.generate(LEARNED_SYSTEM, prompt, LEARNED_SCHEMA)
        items = out["learned"][:3]
        if not items or not all(isinstance(i["text"], str) and i["text"] and i["segment"] in range(1, len(studied) + 1) for i in items):
            raise llm.LLMFailed("learned format")
        return [{"text": i["text"], "source_pages": studied[i["segment"] - 1]["source_pages"]} for i in items]
    except (llm.LLMFailed, KeyError, TypeError) as e:
        log.warning("배운 3가지를 만들지 못해 구간 제목으로 대신함: %r", e)
        return _titles(studied)


def played_minutes(played_sec: int) -> int:
    """지금 구간에서 들은 초를 분으로: 반올림, 1초라도 들었으면 최소 1분(DEC-076)."""
    return max(1, (played_sec + 30) // 60) if played_sec > 0 else 0


def make_card(user_id: int, plan_id: int, plan: dict, segment_index: int | None, played_sec: int) -> dict:
    """segment_index: 끝낼 때 있던 구간(그 앞까지 끝냄). None이면 계획을 끝까지 했다.
    played_sec: 그 구간에서 들은 초. 공부 시간에 더하고, 듣기 구간을 60초 이상 들었으면 배운 것에 넣는다(DEC-076)."""
    segs = plan["segments"]
    done = [s for s in segs[: len(segs) if segment_index is None else segment_index] if s["kind"] != "rest"]
    current = segs[segment_index] if segment_index is not None and segment_index < len(segs) else None
    extra = played_minutes(played_sec) if current else 0
    studied = [s for s in done if s["kind"] == "listen"]
    if current and current["kind"] == "listen" and played_sec >= 60:
        studied.append(current)
    with db.connect() as conn:
        answered, correct = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(correct), 0) FROM answers WHERE user_id = ? AND plan_id = ? AND correct IS NOT NULL",
            (user_id, plan_id),
        ).fetchone()
    listen_extra = extra if current and current["kind"] in ("listen", "summary") else 0
    return {
        "arrive_stop": None,  # 노선으로 이동했으면 finish가 도착 정류장을 채운다
        "arrive_time": datetime.now(KST).strftime("%H:%M"),
        "studied_minutes": sum(s["minutes"] for s in done) + extra,
        # 연속 기록 인정 기준 "듣기 5분 이상"에 쓴다(SPEC 3.5)
        "listen_minutes": sum(s["minutes"] for s in done if s["kind"] in ("listen", "summary")) + listen_extra,
        "completed": segment_index is None or segment_index >= len(segs),
        "stopped_early": segment_index is not None and segment_index < len(segs),  # 피곤 모드 제안에 쓴다(SPEC 3.4)
        "correct": correct,
        "answered": answered,
        "missions": None,  # 저장한 뒤 finish가 채운다: {done, total}
        "streak": None,  # 저장한 뒤 finish가 채운다: D+N
        "learned": learned(studied),
        # 다음 계획은 아직 못 맞힌 개념을 첫 구간에 둔다(SPEC 4.3). 에이전트와 같은 도구·순서
        "tomorrow": {"concepts": [c["concept"] for c in tools.get_wrong_concepts(user_id, 3)]},
    }


def finish(user_id: int, plan_id: int, segment_index: int | None, played_sec: int) -> dict | None:
    """진행을 저장하고 정리 카드를 돌려준다. 이미 끝낸 계획이면 저장한 카드 그대로. 없는 계획이면 None.
    segment_index가 구간 수보다 크면 ValueError."""
    with db.connect() as conn:
        row = conn.execute("SELECT plan, summary FROM plans WHERE id = ? AND user_id = ?", (plan_id, user_id)).fetchone()
    if not row:
        return None
    if row[1]:
        return json.loads(row[1])
    plan = json.loads(row[0])
    if segment_index is not None and segment_index > len(plan["segments"]):
        raise ValueError("segment_index")
    card = make_card(user_id, plan_id, plan, segment_index, played_sec)
    with db.connect() as conn:
        saved = conn.execute(
            "UPDATE plans SET finished_at = CURRENT_TIMESTAMP, summary = ? WHERE id = ? AND summary IS NULL",
            (json.dumps(card, ensure_ascii=False), plan_id),
        ).rowcount
        if not saved:  # 동시에 끝낸 요청이 먼저 저장했다
            return json.loads(conn.execute("SELECT summary FROM plans WHERE id = ?", (plan_id,)).fetchone()[0])
    # 이 계획까지 넣어 센 값으로 채운다: 도착 정류장(번호판은 여기서 지운다), 미션, 연속 기록
    card["arrive_stop"] = trip.end(user_id, plan_id)
    done = missions.of_plan(user_id, plan_id)
    card["missions"] = {"done": done["done"], "total": done["total"]}
    card["streak"] = stats.streak(user_id)["streak"]
    with db.connect() as conn:
        conn.execute("UPDATE plans SET summary = ? WHERE id = ?", (json.dumps(card, ensure_ascii=False), plan_id))
    return card
