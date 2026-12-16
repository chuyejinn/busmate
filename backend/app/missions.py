"""노선 미션(FR-015, SPEC 8.1). 미션은 LLM이 아니라 계획에서 규칙으로 만들고, 해냈는지도 기록으로 판단한다(DEC-092).
그래서 사용자가 손으로 체크할 수 없고 해내면 자동으로 체크된다."""

import json
import math

from app import clock, db, trip
from app.constants import MISSION_COPY, MISSION_RIGHT_PERCENT, TIRED_CONCEPTS


def of_plan(user_id: int, plan_id: int) -> dict | None:
    """계획 하나의 미션: {plan_id, done, total, items: [{at, text, done, kind?}]}. at은 버스 구간 번호, "transfer", "arrive".
    kind "quiz"는 퀴즈 미션: 앱이 누르면 안 푼 문제를 다시 낸다(DEC-101)."""
    with db.connect() as conn:
        row = conn.execute(
            "SELECT plan, summary, minutes, route_id FROM plans WHERE id = ? AND user_id = ?", (plan_id, user_id)
        ).fetchone()
        if not row:
            return None
        answered, correct = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(correct), 0) FROM answers WHERE user_id = ? AND plan_id = ? AND correct IS NOT NULL",
            (user_id, plan_id),
        ).fetchone()
    plan, card = json.loads(row[0]), json.loads(row[1]) if row[1] else None
    state, _ = trip._load(plan_id)
    legs = (state or trip._new_state(user_id, row[2], row[3]))["legs"]
    last = len(legs) - 1
    listened = bool(card and card.get("completed"))
    n = plan.get("quiz_count", len(plan.get("quiz", [])))
    items = []
    if plan.get("condition") == "tired":
        items.append({"at": 0, "text": MISSION_COPY["easy_listen"](TIRED_CONCEPTS), "done": listened})
    else:
        if n:
            need = max(1, math.ceil(n * MISSION_RIGHT_PERCENT / 100))
            items.append({"at": 0, "kind": "quiz", "text": MISSION_COPY["quiz_all"](n), "done": answered >= n})
            items.append({"at": last, "kind": "quiz", "text": MISSION_COPY["quiz_right"](n, need), "done": correct >= need})
        items.append({"at": last, "text": MISSION_COPY["listen_all"], "done": listened})
    if last > 0:
        boarded = len(state["boarded"]) if state else 0
        items.append({"at": "transfer", "text": MISSION_COPY["wait_summary"], "done": boarded > 1})
    items.append({"at": "arrive", "text": MISSION_COPY["save_card"], "done": card is not None})
    order = {"transfer": 0.5, "arrive": last + 1}
    items.sort(key=lambda m: order.get(m["at"], m["at"]))
    return {"plan_id": plan_id, "done": sum(m["done"] for m in items), "total": len(items), "items": items}


def today(user_id: int) -> dict | None:
    """오늘(한국 날짜) 가장 최근에 만든 계획의 미션. 없으면 None."""
    day = clock.now().strftime("%Y-%m-%d")
    with db.connect() as conn:
        row = conn.execute(
            "SELECT p.id FROM plans p WHERE p.user_id = ? AND date(p.created_at, '+9 hours') = ? "
            "AND (p.summary IS NOT NULL OR EXISTS (SELECT 1 FROM trips t WHERE t.plan_id = p.id)) ORDER BY p.id DESC LIMIT 1",
            (user_id, day),
        ).fetchone()
    return of_plan(user_id, row[0]) if row else None
