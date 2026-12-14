"""task18 목소리 선택·미리 듣기: GET /voices, GET·PUT /settings.voice_id, 고른 목소리로 이후 mp3(SPEC 5.4, 9, FR-017)."""

import json

import pytest

from app import constants, db, llm, plans, tts
from test_audio import insert_plan, seg
from test_plans import client, fake_agent, good_plan  # noqa: F401  (fixture)


@pytest.fixture
def calls(client, monkeypatch):  # noqa: F811
    """가짜 TTS가 받은 (글, 목소리)를 모은다. 비용 없이."""
    seen = []

    def fake(text, voice):
        seen.append((text, voice))
        return b"ID3fake-" + voice.encode()

    monkeypatch.setattr(tts, "synthesize", fake)
    return seen


def test_voices_lists_constant_voices_with_sample_url(client, calls):  # noqa: F811
    res = client.get("/voices")
    assert res.status_code == 200
    body = res.json()
    assert [{"id": v["id"], "name": v["name"]} for v in body] == constants.VOICES
    for v in body:
        assert set(v) == {"id", "name", "sample_url"}
        assert v["sample_url"].startswith("/audio/")
        audio = client.get(v["sample_url"])
        assert audio.status_code == 200
        assert audio.content == b"ID3fake-" + v["id"].encode()
    assert sorted(voice for _, voice in calls) == sorted(v["id"] for v in constants.VOICES)
    assert all(text == constants.VOICE_SAMPLE_TEXT for text, _ in calls)


def test_sample_made_once_and_reused(client, calls):  # noqa: F811
    first = client.get("/voices").json()
    second = client.get("/voices").json()
    assert first == second
    assert len(calls) == len(constants.VOICES)


def test_sample_failure_gives_null_and_retries_later(client, monkeypatch):  # noqa: F811
    def broken(text, voice):
        raise RuntimeError("tts down")

    monkeypatch.setattr(tts, "synthesize", broken)
    assert all(v["sample_url"] is None for v in client.get("/voices").json())
    monkeypatch.setattr(tts, "synthesize", lambda text, voice: b"ID3ok")
    assert all(v["sample_url"] for v in client.get("/voices").json())


def test_voices_requires_login(client):  # noqa: F811
    client.headers.pop("Authorization")
    assert client.get("/voices").status_code == 401
    assert client.get("/settings").status_code == 401
    assert client.put("/settings", json={"voice_id": "onyx"}).status_code == 401


def test_settings_default_and_saved_voice(client):  # noqa: F811
    assert client.get("/settings").json()["voice_id"] == constants.DEFAULT_VOICE["id"]
    other = constants.VOICES[1]["id"]
    res = client.put("/settings", json={"voice_id": other})
    assert res.status_code == 200
    assert res.json()["voice_id"] == other
    assert client.get("/settings").json()["voice_id"] == other


def test_settings_rejects_unknown_voice(client):  # noqa: F811
    assert client.put("/settings", json={"voice_id": "warm"}).status_code == 422
    assert client.get("/settings").json()["voice_id"] == constants.DEFAULT_VOICE["id"]


def test_new_plan_uses_chosen_voice(client, calls, monkeypatch):  # noqa: F811
    from test_materials import make_pdf, upload

    upload(client, "cnn.pdf", make_pdf(["convolution kernel size", "pooling layer weights", "batch norm"]))
    chosen = constants.VOICES[2]
    client.put("/settings", json={"voice_id": chosen["id"]})
    # 실제 LLM을 부르지 않게 가짜 에이전트로 바꾼다(키가 없어도, 비용 없이 돌게)
    monkeypatch.setattr(llm, "run_claude", fake_agent(lambda found: good_plan(found, 30)))
    body = client.post("/plans", json={"minutes": 30, "condition": "normal"}).text
    events = [json.loads(line[6:]) for line in body.split("\n\n") if line.startswith("data: ")]
    step5 = [e for e in events if e.get("step") == 5][-1]
    assert step5["detail"] == f"{chosen['name']} 목소리"
    assert calls and all(voice == chosen["id"] for _, voice in calls)


def test_rest_audio_uses_current_voice_and_keeps_made_audio(client, calls):  # noqa: F811
    made = tts.save(b"ID3old")
    plan_id = insert_plan(
        [seg("listen", "첫 구간", "이미 만든 구간", 3, audio_id=made), seg("listen", "둘째", "나머지 구간", 3)]
    )
    client.put("/settings", json={"voice_id": constants.VOICES[1]["id"]})
    plans._fill_rest(1, plan_id)
    with db.connect() as conn:
        plan = json.loads(conn.execute("SELECT plan FROM plans WHERE id = ?", (plan_id,)).fetchone()[0])
    assert plan["segments"][0]["audio_id"] == made
    assert plan["segments"][1]["audio_id"]
    assert [voice for _, voice in calls] == [constants.VOICES[1]["id"]]
