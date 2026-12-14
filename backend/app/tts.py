"""OpenAI TTS로 1.0배 mp3를 만들어 저장한다(PRD 9.4 Q3). 파일 전달(GET /audio)은 task5."""

import hashlib
import logging
import os
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import openai

from app import db
from app.constants import DEFAULT_VOICE, TTS_MODEL, VOICE_SAMPLE_TEXT, VOICES

log = logging.getLogger(__name__)

# 로컬은 저장소의 data/audio, Railway는 볼륨 경로를 AUDIO_PATH로 준다.
AUDIO_PATH = Path(os.getenv("AUDIO_PATH") or Path(__file__).resolve().parents[2] / "data" / "audio")
# 조각 하나의 글자 수. 토큰 상한(2000, 한국어 3573자 = 2056토큰)보다 훨씬 작게 나눠 동시에 만든다.
# 조각이 짧을수록 한 조각이 빨리 끝난다(PRD 9.4 G24 ⑪, 첫 구간 4분 ≈ 1200자 → 6조각 안팎).
MAX_INPUT = 200
# 문장 = 끝 부호까지 + 뒤따르는 공백. 이어 붙이면 원문 그대로다.
SENTENCE = re.compile(r"[^.!?。\n]*(?:[.!?。\n]+\s*|$)")


def _chunks(text: str) -> list[str]:
    """문장 단위로 MAX_INPUT자 이하 조각으로 나눈다. 조각을 이어 붙이면 원문과 같다."""
    parts, current = [], ""
    for sentence in SENTENCE.findall(text):
        if len(current) + len(sentence) > MAX_INPUT:
            parts.append(current)
            current = ""
        while len(sentence) > MAX_INPUT:  # 부호 없이 긴 문장은 글자 수로 자른다
            parts.append(sentence[:MAX_INPUT])
            sentence = sentence[MAX_INPUT:]
        current += sentence
    return [p for p in parts + [current] if p.strip()]


def synthesize(text: str, voice: str) -> bytes:
    """조각을 동시에 만들어 순서대로 이어 붙인다(mp3 하나)."""
    client = openai.OpenAI(max_retries=1, timeout=60.0)
    parts = _chunks(text)

    def speak(part: str) -> bytes:
        return client.audio.speech.create(model=TTS_MODEL, voice=voice, input=part, response_format="mp3").content

    with ThreadPoolExecutor(max_workers=max(1, len(parts))) as pool:
        return b"".join(pool.map(speak, parts))


def save(data: bytes) -> str:
    audio_id = uuid.uuid4().hex
    path = Path(AUDIO_PATH)
    path.mkdir(parents=True, exist_ok=True)
    (path / f"{audio_id}.mp3").write_bytes(data)
    return audio_id


def remove(audio_id: str) -> None:
    (Path(AUDIO_PATH) / f"{audio_id}.mp3").unlink(missing_ok=True)


def voice_of(user_id: int) -> dict:
    """설정에서 고른 목소리(VOICES 항목). 고른 적 없으면 기본."""
    with db.connect() as conn:
        row = conn.execute("SELECT voice_id FROM settings WHERE user_id = ?", (user_id,)).fetchone()
    return next((v for v in VOICES if row and v["id"] == row[0]), DEFAULT_VOICE)


def _sample_id(voice_id: str) -> str:
    # 모델·목소리·문장이 같으면 같은 이름(32자 hex, GET /audio 형식). 하나가 바뀌면 새로 만든다
    return hashlib.md5(f"{TTS_MODEL}|{voice_id}|{VOICE_SAMPLE_TEXT}".encode()).hexdigest()


def samples() -> dict[str, str | None]:
    """목소리별 미리 듣기 mp3 audio_id. 없는 것만 한 번 만들어 재사용한다(G7). 실패하면 None, 다음 요청에 다시."""
    path = Path(AUDIO_PATH)
    ids = {v["id"]: _sample_id(v["id"]) for v in VOICES}
    missing = [vid for vid, aid in ids.items() if not (path / f"{aid}.mp3").is_file()]

    def make(voice_id: str) -> bool:
        try:
            data = synthesize(VOICE_SAMPLE_TEXT, voice_id)
        except Exception:
            log.exception("미리 듣기 TTS 실패(%s)", voice_id)
            return False
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{ids[voice_id]}.mp3").write_bytes(data)
        return True

    if missing:
        with ThreadPoolExecutor(max_workers=len(missing)) as pool:
            for vid, ok in zip(missing, pool.map(make, missing)):
                if not ok:
                    ids[vid] = None
    return ids
