import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

# 로컬은 저장소의 data/, Railway는 볼륨 경로를 DB_PATH로 준다.
DB_PATH = Path(os.getenv("DB_PATH") or Path(__file__).resolve().parents[2] / "data" / "busmate.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    file_name TEXT NOT NULL,
    pages_total INTEGER NOT NULL,
    units TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, file_name)
);
-- plan: 계획 JSON(SPEC 4.3), units: 이 계획이 다룬 단원(다음 단원 추천용), summary: 정리 카드(task7)
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    minutes INTEGER NOT NULL,
    condition TEXT NOT NULL,
    topic TEXT,
    route_id INTEGER,
    plan TEXT NOT NULL,
    llm_provider TEXT,
    units TEXT NOT NULL DEFAULT '[]',
    generated_sec REAL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TEXT,
    summary TEXT
);
-- 계획 미리 만들기 기록(SPEC 4.1, DEC-020). 하루 횟수를 세려고 지운 계획의 기록도 남긴다
-- status: building → ready → used(출발에 씀) | deleted(30분 지나 지움), 또는 failed
CREATE TABLE IF NOT EXISTS prefetches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    minutes INTEGER NOT NULL,
    condition TEXT NOT NULL,
    route_id INTEGER,
    plan_id INTEGER,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- 아직 못 맞힌 개념. 채점(task6·7)이 채우고 correct_streak 2가 되면 목록에서 빠진다
CREATE TABLE IF NOT EXISTS wrong_concepts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    concept TEXT NOT NULL,
    source_pages TEXT NOT NULL DEFAULT '[]',
    correct_streak INTEGER NOT NULL DEFAULT 0,
    wrong_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- 퀴즈 답 기록(SPEC 6.3, 9). answer가 NULL이면 건너뜀(correct도 NULL), input은 입력 방법("눈 0초" 지표)
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    plan_id INTEGER NOT NULL,
    quiz_id INTEGER NOT NULL,
    concept TEXT NOT NULL,
    mode TEXT NOT NULL,
    answer TEXT,
    correct INTEGER,
    input TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- 사용자 설정(SPEC 9 /settings). 나머지 칸은 MIGRATIONS가 붙인다(DEC-088)
CREATE TABLE IF NOT EXISTS settings (
    user_id INTEGER PRIMARY KEY,
    voice_id TEXT NOT NULL
);
-- 노선(FR-009, SPEC 2.3). stops: [{name, minutes_from_prev, transfer?, bus_no?, city_code?, route_id?, stop_id?, stops_from_prev?}](DEC-089)
CREATE TABLE IF NOT EXISTS routes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    direction TEXT NOT NULL,
    stops TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- 이동 상태(SPEC 5.1). state: 탑승 시각·따라가는 버스·알림 여부 JSON. 번호판은 이동이 끝나면 지운다(PRD 8장)
CREATE TABLE IF NOT EXISTS trips (
    plan_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    state TEXT NOT NULL
);
-- 버스를 따라가 실제로 걸린 구간 시간(DEC-098). 다음 계획의 이동 시간에 쓴다
CREATE TABLE IF NOT EXISTS leg_times (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    route_id INTEGER NOT NULL,
    leg INTEGER NOT NULL,
    minutes INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- Web Push 구독(SPEC 2.4)
CREATE TABLE IF NOT EXISTS push_subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    endpoint TEXT NOT NULL UNIQUE,
    keys TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
-- 공휴일 캐시(SPEC 3.5): 해마다 하루 1번 받는다
CREATE TABLE IF NOT EXISTS holidays (
    year INTEGER PRIMARY KEY,
    days TEXT NOT NULL,
    fetched_on TEXT NOT NULL
);
-- 저녁 알림을 하루 한 번만 보내려고 남기는 기록(SPEC 3.5)
CREATE TABLE IF NOT EXISTS reminders (
    user_id INTEGER NOT NULL,
    day TEXT NOT NULL,
    PRIMARY KEY (user_id, day)
);
"""

# 이미 만든 DB에 칸을 붙인다(CREATE TABLE IF NOT EXISTS는 칸을 더하지 않는다)
MIGRATIONS = {
    "settings": {
        "quiz_mode_default": "TEXT NOT NULL DEFAULT 'ear'",
        "alert_method": "TEXT NOT NULL DEFAULT 'sound'",
        "playback_rate": "REAL NOT NULL DEFAULT 1.0",
        "study_days": "TEXT NOT NULL DEFAULT '[1, 2, 3, 4, 5]'",
        "holidays_off": "INTEGER NOT NULL DEFAULT 1",
        "evening_reminder": "TEXT DEFAULT '18:30'",
    },
}
_migrated: set[str] = set()


def _migrate(conn, path: str) -> None:
    if path in _migrated:
        return
    for table, columns in MIGRATIONS.items():
        have = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        for name, definition in columns.items():
            if name not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
    _migrated.add(path)


@contextmanager
def connect():
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(SCHEMA)
        _migrate(conn, str(path))
        yield conn
        conn.commit()
    finally:
        conn.close()
