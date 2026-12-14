"""기록과 연속 기록(FR-010, SPEC 3.1·3.5): 날짜별 공부, D+N, 보호권, 쉬는 날, 이번 주, 최근 공부, 피곤 모드 제안."""

import json
import logging
import os
from datetime import date, datetime, timedelta

import httpx

from app import clock, db, settings
from app.constants import (
    MODE_NAMES,
    STREAK_FREEZES,
    STREAK_LISTEN_MINUTES,
    TIRED_SUGGEST_HOUR,
    TIRED_SUGGEST_STOPS,
)

log = logging.getLogger(__name__)
HOLIDAY_URL = "https://apis.data.go.kr/B090041/openapi/service/SpcdeInfoService/getRestDeInfo"
RECENT_LIMIT = 10


def fetch_holidays(year: int) -> list[str]:
    """공공데이터포털 특일 정보(공휴일) → ['2026-12-25', ...]. 키가 없으면 빈 목록."""
    key = os.getenv("DATA_GO_KR_API_KEY", "")
    if not key:
        return []
    res = httpx.get(HOLIDAY_URL, params={"serviceKey": key, "solYear": year, "numOfRows": 100, "_type": "json"}, timeout=10)
    res.raise_for_status()
    items = res.json()["response"]["body"]["items"]
    items = items["item"] if items else []
    items = items if isinstance(items, list) else [items]
    return sorted({f"{str(i['locdate'])[:4]}-{str(i['locdate'])[4:6]}-{str(i['locdate'])[6:]}" for i in items if i.get("isHoliday") == "Y"})


def holidays(year: int, today: date) -> set[str]:
    """그 해 공휴일. 하루 1번만 받아 캐시하고, 못 받으면 가진 것을 그대로 쓴다(SPEC 3.5)."""
    with db.connect() as conn:
        row = conn.execute("SELECT days, fetched_on FROM holidays WHERE year = ?", (year,)).fetchone()
    if row and row[1] == today.isoformat():
        return set(json.loads(row[0]))
    try:
        days = fetch_holidays(year)
    except Exception as e:  # 공휴일을 못 받아도 기록은 보여 준다
        log.warning("공휴일을 받지 못함(%d): %r", year, e)
        return set(json.loads(row[0])) if row else set()
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO holidays (year, days, fetched_on) VALUES (?, ?, ?) "
            "ON CONFLICT(year) DO UPDATE SET days = excluded.days, fetched_on = excluded.fetched_on",
            (year, json.dumps(days), today.isoformat()),
        )
    return set(days)


def days_of(user_id: int) -> dict[str, dict]:
    """한국 날짜 → {minutes, listen, answered, correct}. 공부 분·듣기 분은 끝낸 계획의 정리 카드에서 읽는다."""
    out: dict[str, dict] = {}

    def day(key: str) -> dict:
        return out.setdefault(key, {"minutes": 0, "listen": 0, "answered": 0, "correct": 0})

    with db.connect() as conn:
        for key, answered, correct in conn.execute(
            "SELECT date(created_at, '+9 hours'), COUNT(*), COALESCE(SUM(correct), 0) FROM answers "
            "WHERE user_id = ? AND correct IS NOT NULL GROUP BY 1",
            (user_id,),
        ):
            day(key).update(answered=answered, correct=correct)
        for key, card in conn.execute(
            "SELECT date(finished_at, '+9 hours'), summary FROM plans WHERE user_id = ? AND summary IS NOT NULL", (user_id,)
        ):
            card = json.loads(card)
            d = day(key)
            d["minutes"] += card.get("studied_minutes", 0)
            d["listen"] += card.get("listen_minutes", card.get("studied_minutes", 0))
    return out


def counted(d: dict | None) -> bool:
    """그날 공부한 것으로 치는가: 퀴즈 1문제 이상 또는 듣기 5분 이상(피곤 모드도 같다)."""
    return bool(d) and (d["answered"] >= 1 or d["listen"] >= STREAK_LISTEN_MINUTES)


def streak_of(days: dict[str, dict], today: date, study_days: list[int], rest: set[str]) -> dict:
    """첫 기록부터 오늘까지 하루씩 따라가며 D+N과 남은 보호권을 센다.
    공부한 날 +1(쉬는 날 공부도 +1), 쉬는 날은 그대로, 공부하는 날을 빠지면 보호권 1개로 잇고 없으면 0.
    보호권은 매달 1일에 2개로 채운다(이월 없음). 오늘은 아직 빠진 날이 아니다."""
    active = sorted(k for k, d in days.items() if counted(d))
    streak, freezes = 0, STREAK_FREEZES
    if active:
        cur = date.fromisoformat(active[0])
        while cur <= today:
            key = cur.isoformat()
            if cur.day == 1:
                freezes = STREAK_FREEZES
            if counted(days.get(key)):
                streak += 1
            elif cur < today and cur.isoweekday() in study_days and key not in rest:
                if streak and freezes:
                    freezes -= 1
                else:
                    streak = 0
            cur += timedelta(days=1)
    return {"streak": streak, "freezes_left": freezes}


def _rest_set(user_id: int, today: date, first: date) -> tuple[dict, set[str]]:
    cfg = settings.get(user_id)
    rest: set[str] = set()
    if cfg["holidays_off"]:
        for year in range(first.year, today.year + 1):
            rest |= holidays(year, today)
    return cfg, rest


def streak(user_id: int) -> dict:
    today = clock.now().date()
    days = days_of(user_id)
    first = date.fromisoformat(min(days)) if days else today
    cfg, rest = _rest_set(user_id, today, first)
    return streak_of(days, today, cfg["study_days"], rest)


def _recent(user_id: int) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, date(finished_at, '+9 hours'), plan, summary FROM plans WHERE user_id = ? AND summary IS NOT NULL "
            "ORDER BY finished_at DESC, id DESC LIMIT ?",
            (user_id, RECENT_LIMIT),
        ).fetchall()
    out = []
    for plan_id, day, plan, card in rows:
        plan, card = json.loads(plan), json.loads(card)
        first = next((s["title"] for s in plan["segments"] if s["kind"] == "listen"), plan["segments"][0]["title"])
        out.append({
            "plan_id": plan_id,
            "date": day,
            "minutes": card.get("studied_minutes", 0),
            "title": first,
            "mode": plan.get("mode"),
            "mode_name": MODE_NAMES.get(plan.get("mode"), ""),
            "condition": plan.get("condition"),
            "correct": card.get("correct", 0),
            "answered": card.get("answered", 0),
        })
    return out


def suggest_tired(user_id: int, now: datetime) -> bool:
    """밤 10시 이후이거나, 공부한 최근 이틀 모두 중간에 그만뒀으면 피곤 모드를 먼저 권한다(SPEC 3.4)."""
    if now.hour >= TIRED_SUGGEST_HOUR:
        return True
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT date(finished_at, '+9 hours'), summary FROM plans WHERE user_id = ? AND summary IS NOT NULL "
            "ORDER BY finished_at DESC, id DESC LIMIT 20",
            (user_id,),
        ).fetchall()
    last: dict[str, bool] = {}  # 날짜 → 그날 마지막 계획을 중간에 그만뒀는가
    for day, card in rows:
        last.setdefault(day, bool(json.loads(card).get("stopped_early")))
    recent = list(last.values())[:TIRED_SUGGEST_STOPS]
    return len(recent) == TIRED_SUGGEST_STOPS and all(recent)


def stats(user_id: int) -> dict:
    """GET /stats(SPEC 9): 날짜별 공부, 연속 기록, 이번 주, 최근 공부, 피곤 모드 제안."""
    now = clock.now()
    today = now.date()
    days = days_of(user_id)
    first = date.fromisoformat(min(days)) if days else today
    cfg, rest = _rest_set(user_id, today, first)
    monday = today - timedelta(days=today.weekday())
    week = []
    for i in range(7):
        cur = monday + timedelta(days=i)
        key = cur.isoformat()
        d = days.get(key)
        is_rest = cur.isoweekday() not in cfg["study_days"] or key in rest
        state = "today" if cur == today else "done" if d and d["minutes"] else "rest" if is_rest else "empty"
        week.append({"date": key, "minutes": d["minutes"] if d else 0, "state": state, "rest": is_rest, "counted": counted(d)})
    in_week = [days[w["date"]] for w in week if w["date"] in days]
    answered = sum(d["answered"] for d in in_week)
    return {
        **streak_of(days, today, cfg["study_days"], rest),
        "rest_days": [w["date"] for w in week if w["rest"]],
        "days": [{"date": k, **v} for k, v in sorted(days.items())],
        "today": today.isoformat(),
        "today_counted": counted(days.get(today.isoformat())),
        "week": week,
        "week_minutes": sum(w["minutes"] for w in week),
        "week_accuracy": round(100 * sum(d["correct"] for d in in_week) / answered) if answered else None,
        "recent": _recent(user_id),
        "suggest_tired": suggest_tired(user_id, now),
    }


def reminder_due(user_id: int, now: datetime) -> int | None:
    """저녁 알림을 보낼 때면 내일 될 D+N, 아니면 None. 공부하는 날, 설정 시각 뒤, 오늘 기록 없음, 오늘 아직 안 보냄."""
    cfg = settings.get(user_id)
    if not cfg["evening_reminder"] or now.strftime("%H:%M") < cfg["evening_reminder"]:
        return None
    today = now.date()
    days = days_of(user_id)
    first = date.fromisoformat(min(days)) if days else today
    _, rest = _rest_set(user_id, today, first)
    key = today.isoformat()
    if today.isoweekday() not in cfg["study_days"] or key in rest or counted(days.get(key)):
        return None
    with db.connect() as conn:
        if conn.execute("SELECT 1 FROM reminders WHERE user_id = ? AND day = ?", (user_id, key)).fetchone():
            return None
        conn.execute("INSERT INTO reminders (user_id, day) VALUES (?, ?)", (user_id, key))
    return streak_of(days, today, cfg["study_days"], rest)["streak"] + 1
