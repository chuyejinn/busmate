"""사용자 설정(SPEC 9 /settings, 8.3): 목소리·퀴즈 기본 방식·알림 방식·재생 속도·공부하는 날·공휴일·저녁 알림."""

import json

from app import db
from app.constants import DEFAULT_EVENING_REMINDER, DEFAULT_STUDY_DAYS, DEFAULT_VOICE

FIELDS = ["voice_id", "quiz_mode_default", "alert_method", "playback_rate", "study_days", "holidays_off", "evening_reminder"]
DEFAULTS = {
    "voice_id": DEFAULT_VOICE["id"],
    "quiz_mode_default": "ear",
    "alert_method": "sound",
    "playback_rate": 1.0,
    "study_days": DEFAULT_STUDY_DAYS,
    "holidays_off": True,
    "evening_reminder": DEFAULT_EVENING_REMINDER,
}


def get(user_id: int) -> dict:
    with db.connect() as conn:
        row = conn.execute(f"SELECT {', '.join(FIELDS)} FROM settings WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        return dict(DEFAULTS)
    out = dict(zip(FIELDS, row))
    out["study_days"] = json.loads(out["study_days"])
    out["holidays_off"] = bool(out["holidays_off"])
    return out


def put(user_id: int, changes: dict) -> dict:
    """보낸 칸만 바꾼다. 앱은 화면마다 자기 칸만 보낸다."""
    new = {**get(user_id), **changes}
    values = [json.dumps(sorted(set(new[f]))) if f == "study_days" else int(new[f]) if f == "holidays_off" else new[f] for f in FIELDS]
    with db.connect() as conn:
        conn.execute(
            f"INSERT INTO settings (user_id, {', '.join(FIELDS)}) VALUES (?, {', '.join('?' * len(FIELDS))}) "
            f"ON CONFLICT(user_id) DO UPDATE SET {', '.join(f'{f} = excluded.{f}' for f in FIELDS)}",
            (user_id, *values),
        )
    return get(user_id)
