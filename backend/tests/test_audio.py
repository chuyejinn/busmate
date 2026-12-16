"""task5 듣기: GET /audio/{audio_id}, 나머지 구간 글·mp3를 재생 중에 뒤에서 만들기(SPEC 4.1, 4.3, 5.4, 9)."""

import json
import time

import pytest

from app import db, llm, plans, tts
from app.constants import FILL_TRIES
from test_materials import make_pdf, upload
from test_plans import client  # noqa: F401  (fixture)

REST_SCRIPT = "풀링층 이야기를 이어서 해요. 맥스 풀링은 가장 큰 값을 골라요."


@pytest.fixture
def material(client):  # noqa: F811
    upload(client, "cnn.pdf", make_pdf(["convolution kernel size", "pooling layer weights max", "batch norm"]))
    return client


def insert_plan(segments, finished=False):
    plan = {
        "mode": "morning",
        "condition": "normal",
        "minutes": 30,
        "reason": "새 개념을 먼저 들어요",
        "listen_minutes": sum(s["minutes"] for s in segments if s["kind"] == "listen"),
        "quiz_count": 0,
        "segments": segments,
        "quiz": [],
    }
    with db.connect() as conn:
        return conn.execute(
            "INSERT INTO plans (user_id, minutes, condition, plan, finished_at) VALUES (1, 30, 'normal', ?, ?)",
            (json.dumps(plan, ensure_ascii=False), "2026-12-09 10:00:00" if finished else None),
        ).lastrowid


def seg(kind, title, script, minutes, audio_id=None, source_pages=("cnn.pdf 2쪽",)):
    return {"kind": kind, "title": title, "script": script, "source_pages": list(source_pages), "minutes": minutes, "audio_id": audio_id}


def outline(first_audio):
    """첫 구간(4분, 전체 글·mp3 있음) + 같은 제목의 나머지 + 퀴즈 + 정리 — save_plan이 나눈 모양(DEC-017)."""
    return [
        seg("listen", "CNN 풀링층", "첫 구간 전체 글이에요.", 4, first_audio),
        seg("listen", "CNN 풀링층", "풀링층의 요지예요.", 16),
        seg("quiz", "퀴즈", "퀴즈를 풀어요", 5),
        seg("summary", "정리", "오늘 배운 것을 정리해요", 3, source_pages=("교재에 없음",)),
    ]


def wait_filled(plan_id, timeout=5.0):
    end = time.monotonic() + timeout
    while plan_id in plans._filling and time.monotonic() < end:
        time.sleep(0.02)
    with db.connect() as conn:
        return json.loads(conn.execute("SELECT plan FROM plans WHERE id = ?", (plan_id,)).fetchone()[0])


# --- GET /audio/{audio_id} ---


def test_audio_needs_login(client):  # noqa: F811
    audio_id = tts.save(b"ID3fake-mp3")
    del client.headers["Authorization"]
    assert client.get(f"/audio/{audio_id}").status_code == 401


def test_audio_returns_mp3(client):  # noqa: F811
    audio_id = tts.save(b"ID3fake-mp3")
    res = client.get(f"/audio/{audio_id}")
    assert res.status_code == 200
    assert res.headers["content-type"] == "audio/mpeg"
    assert res.content == b"ID3fake-mp3"


@pytest.mark.parametrize("audio_id", ["0" * 32, "nope", "..%2F..%2Fbusmate.db"])
def test_unknown_audio_is_404(client, audio_id):  # noqa: F811
    assert client.get(f"/audio/{audio_id}").status_code == 404


# --- 나머지 구간: 재생 중에 뒤에서 만든다 ---


def test_rest_segments_get_script_and_audio_in_background(material, monkeypatch):
    calls = []

    def generate(system, prompt, schema=None):
        calls.append(prompt)
        return REST_SCRIPT, "claude"

    spoken = []
    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(tts, "synthesize", lambda text, voice: spoken.append(text) or b"ID3rest")
    first = tts.save(b"ID3first")
    plan_id = insert_plan(outline(first))

    # 앱이 계획을 다시 받으면 서버가 뒤에서 만들기 시작한다. 응답은 기다리지 않는다
    assert material.get(f"/plans/{plan_id}").json()["segments"][1]["audio_id"] is None
    plan = wait_filled(plan_id)
    s0, s1, quiz, summary = plan["segments"]
    assert s0["audio_id"] == first and s0["script"] == "첫 구간 전체 글이에요."  # 첫 구간은 그대로
    assert s1["script"] == REST_SCRIPT and s1["audio_id"]
    assert summary["script"] == REST_SCRIPT and summary["audio_id"]
    assert quiz["audio_id"] is None  # 퀴즈 음성은 task6
    assert spoken == [REST_SCRIPT, REST_SCRIPT]
    assert material.get(f"/audio/{s1['audio_id']}").content == b"ID3rest"
    # 앱이 다시 받으면 채워진 audio_id가 보인다
    got = material.get(f"/plans/{plan_id}").json()
    assert got["segments"][1]["audio_id"] == s1["audio_id"]

    # 글 길이 = 분 × 300자, 교재 내용(출처 쪽), 이어지는 구간은 앞 구간 글을 함께 준다
    assert "4800자" in calls[0] and "16분" in calls[0]
    assert "pooling layer weights max" in calls[0]
    assert "첫 구간 전체 글이에요." in calls[0]
    assert "첫 구간 전체 글이에요." not in calls[1]  # 제목이 다른 정리 구간은 이어 쓰지 않는다
    assert "교재에 없음" in calls[1]


def test_rest_segments_go_in_order_one_at_a_time(material, monkeypatch):
    order = []
    monkeypatch.setattr(llm, "generate", lambda system, prompt, schema=None: (REST_SCRIPT, "claude"))
    monkeypatch.setattr(tts, "synthesize", lambda text, voice: order.append(text) or b"ID3")
    segments = [seg("listen", f"개념{i}", f"요지{i}", 3) for i in range(4)]
    segments[0]["script"], segments[0]["audio_id"] = "첫 글", tts.save(b"ID3")
    plan_id = insert_plan(segments)
    material.get(f"/plans/{plan_id}")
    material.get(f"/plans/{plan_id}")  # 이미 만드는 중이면 또 시작하지 않는다
    plan = wait_filled(plan_id)
    assert all(s["audio_id"] for s in plan["segments"])
    assert len(order) == 3


def test_first_segment_without_audio_only_needs_tts(material, monkeypatch):
    monkeypatch.setattr(llm, "generate", lambda *a, **k: pytest.fail("첫 구간은 이미 전체 글이 있어요"))
    plan_id = insert_plan([seg("listen", "최근 정리 카드 다시 듣기", "카드 글이에요.", 1)])
    material.get(f"/plans/{plan_id}")
    plan = wait_filled(plan_id)
    assert plan["segments"][0]["audio_id"] and plan["segments"][0]["script"] == "카드 글이에요."


def test_llm_failure_keeps_gist_and_is_retried_a_few_times_only(material, monkeypatch):
    calls = []

    def generate(system, prompt, schema=None):
        calls.append(prompt)
        raise llm.LLMFailed("down")

    monkeypatch.setattr(llm, "generate", generate)
    plan_id = insert_plan(outline(tts.save(b"ID3")))
    material.get(f"/plans/{plan_id}")
    plan = wait_filled(plan_id)
    # 받지 못한 구간은 앱이 script를 speechSynthesis로 읽는다(SPEC 5.4)
    assert plan["segments"][1]["script"] == "풀링층의 요지예요." and plan["segments"][1]["audio_id"] is None
    assert len(calls) == 2 * FILL_TRIES  # 구간마다 FILL_TRIES번 해 보고 다음 구간으로 간다(DEC-100)
    material.get(f"/plans/{plan_id}")
    wait_filled(plan_id)
    assert len(calls) == 2 * FILL_TRIES  # 앱이 다시 받아도 실패한 구간을 계속 다시 부르지 않는다(비용)


def test_tts_failure_keeps_new_script_for_speech(material, monkeypatch):
    monkeypatch.setattr(llm, "generate", lambda system, prompt, schema=None: (REST_SCRIPT, "claude"))

    def synthesize(text, voice):
        raise RuntimeError("tts down")

    monkeypatch.setattr(tts, "synthesize", synthesize)
    plan_id = insert_plan(outline(tts.save(b"ID3")))
    material.get(f"/plans/{plan_id}")
    plan = wait_filled(plan_id)
    assert plan["segments"][1]["script"] == REST_SCRIPT and plan["segments"][1]["audio_id"] is None


def test_tts_recovers_on_retry_without_rewriting_script(material, monkeypatch):
    # 한 번 실패한 목소리는 다시 만들고, 이미 쓴 글은 다시 쓰지 않는다(DEC-100)
    written, spoken = [], []

    def generate(system, prompt, schema=None):
        written.append(prompt)
        return REST_SCRIPT, "claude"

    def synthesize(text, voice):
        spoken.append(text)
        if len(spoken) == 1:
            raise RuntimeError("tts down")
        return b"ID3"

    monkeypatch.setattr(llm, "generate", generate)
    monkeypatch.setattr(tts, "synthesize", synthesize)
    plan_id = insert_plan(outline(tts.save(b"ID3")))
    material.get(f"/plans/{plan_id}")
    plan = wait_filled(plan_id)
    assert all(s["audio_id"] for s in plan["segments"] if s["kind"] in ("listen", "summary"))
    assert len(written) == len({*written})


def test_finished_plan_is_not_filled(material, monkeypatch):
    monkeypatch.setattr(llm, "generate", lambda *a, **k: pytest.fail("끝난 계획은 만들지 않아요"))
    plan_id = insert_plan(outline(None), finished=True)
    material.get(f"/plans/{plan_id}")
    wait_filled(plan_id)


def test_plan_deleted_while_filling_leaves_no_mp3(material, monkeypatch, tmp_path):
    def generate(system, prompt, schema=None):
        with db.connect() as conn:
            conn.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
        return REST_SCRIPT, "claude"

    monkeypatch.setattr(llm, "generate", generate)
    first = tts.save(b"ID3")
    plan_id = insert_plan(outline(first))
    material.get(f"/plans/{plan_id}")
    wait_filled_gone = time.monotonic() + 5
    while plan_id in plans._filling and time.monotonic() < wait_filled_gone:
        time.sleep(0.02)
    assert sorted(p.stem for p in (tmp_path / "audio").glob("*.mp3")) == [first]
