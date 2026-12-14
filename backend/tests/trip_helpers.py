"""이동 테스트(task14·16·17)가 함께 쓰는 도우미: 시각 돌리기, 노선·계획 넣기."""

import json
from datetime import datetime, timedelta

from app import clock, db

START = datetime(2026, 12, 15, 6, 50, tzinfo=clock.KST)


class Clock:
    """clock.now를 손으로 돌린다."""

    def __init__(self, monkeypatch, start=START):
        self.now = start
        monkeypatch.setattr(clock, "now", lambda: self.now)

    def forward(self, minutes=0, seconds=0):
        self.now += timedelta(minutes=minutes, seconds=seconds)


def seg(kind, minutes, audio=False, title=None):
    return {"kind": kind, "title": title or kind, "script": "글", "source_pages": [], "minutes": minutes, "audio_id": "a" * 32 if audio else None}


def add_plan(client, route_body=None, minutes=110, segments=None, quiz_count=0, condition="normal"):
    """노선(있으면)과 계획을 넣고 (plan_id, route_id)를 돌려준다."""
    route_id = client.post("/routes", json=route_body).json()["id"] if route_body else None
    segments = segments or [seg("quiz", 15), seg("listen", 15), seg("listen", 30), seg("quiz", 20), seg("listen", 20), seg("summary", 10)]
    plan = {
        "mode": "morning", "condition": condition, "minutes": minutes, "reason": "r", "listen_minutes": 0,
        "quiz_count": quiz_count, "segments": segments, "quiz": [{"concept": f"c{i}"} for i in range(quiz_count)],
    }
    with db.connect() as conn:
        plan_id = conn.execute(
            "INSERT INTO plans (user_id, minutes, condition, route_id, plan, created_at) VALUES (1, ?, ?, ?, ?, ?)",
            (minutes, condition, route_id, json.dumps(plan, ensure_ascii=False), (clock.now() - timedelta(hours=9)).strftime("%Y-%m-%d %H:%M:%S")),
        ).lastrowid
    return plan_id, route_id


def stored_plan(plan_id):
    with db.connect() as conn:
        return json.loads(conn.execute("SELECT plan FROM plans WHERE id = ?", (plan_id,)).fetchone()[0])


def trip_state(plan_id):
    with db.connect() as conn:
        row = conn.execute("SELECT state, active FROM trips WHERE plan_id = ?", (plan_id,)).fetchone()
    return (json.loads(row[0]), bool(row[1])) if row else (None, None)
