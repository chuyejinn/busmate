"""계획 만들기(FR-002, SPEC 4.1·4.3): 에이전트 실행, 단계 SSE, 검사, 대체 카드, 취소."""

import asyncio
import json
import logging
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from app import clock, db, llm, materials, quiz, routes, tools, tts
from app.constants import (
    CHARS_PER_MINUTE,
    EVENING_FROM_HOUR,
    FILL_RETRY_SEC,
    FILL_TRIES,
    FIRST_LISTEN_MINUTES,
    MODE_NAMES,
    MODE_SPLITS,
    NOT_IN_BOOK,
    SPLIT_TOLERANCE,
    TIRED_CHARS_RATIO,
    TIRED_CONCEPTS,
    TIRED_PERCENT,
    TIRED_RATE,
    VOICE_COPY,
)

log = logging.getLogger(__name__)
S = VOICE_COPY["steps"]
POLL_SEC = 0.5  # 연결이 끊겼는지 확인하는 간격
KST = clock.KST

SYSTEM = f"""너는 버스로 이동하는 학습자의 공부 계획 개요를 짜는 에이전트다. 도구를 이 순서로 부른다.
1. get_wrong_concepts와 list_units를 한 번에 함께 부른다. 아직 못 맞힌 개념이 있으면 그 개념부터, 없으면 next_unit 단원부터 시작한다.
2. search_materials로 다룰 개념의 교재 쪽을 찾는다. 필요한 검색은 한 번에 여러 개를 함께 부른다.
3. save_plan으로 개요를 저장한다. error가 돌아오면 고쳐서 다시 save_plan을 부른다.
규칙:
- 구간(segments)의 minutes 합계는 이동 분의 ±10% 안이다. 마지막 구간은 kind "summary"(정리)다.
- 구간 종류(listen·quiz·summary)별 minutes 합계는 요청에 적힌 모드 배분을 따른다(종류마다 ±10%포인트).
- 출근 확인 모드는 첫 구간을 퀴즈(quiz)로 둔다. 어제 단원과 오답으로 퀴즈를 먼저 내고, 듣기는 틀리기 쉬운 것만 다시 설명한다.
- 퇴근 정리 모드는 오늘 배운 단원(주제)을 듣기로 요약하고 짧은 퀴즈로 확인한다.
- 오답이 있으면 첫 구간은 그 오답 개념이고, 제목에 개념 이름을 그대로 넣는다.
- 첫 구간이 듣기(listen)면 {FIRST_LISTEN_MINUTES}분 이하로 짧게 둔다. 바로 들을 수 있게 하기 위해서다.
- 모든 구간의 script는 다룰 내용 요지만 짧은 한 문장으로 쓴다. 전체 글과 퀴즈 문제는 저장 뒤 따로 만든다.
- source_pages에는 search_materials 결과의 source 값을 그대로 넣고, 근거가 없으면 빈 배열로 둔다("{NOT_IN_BOOK}"으로 표시된다).
- 어려운 새 개념은 듣기(listen), 짧은 퀴즈는 퀴즈(quiz) 구간에 둔다. quiz에는 퀴즈로 낼 개념과 출처만 적는다.
- 퀴즈 개념 수는 퀴즈(quiz) 구간 수 이상이다. 퀴즈 구간마다 적어도 한 문제를 낸다.
- 이동이 10분 미만이면 퀴즈 개념은 정확히 3개다.
- reason은 계획 이유 한 줄, 모든 문장은 해요체.
피곤 모드(요청에 "피곤 모드"라고 적힌 경우)는 위 규칙 대신 이 규칙을 따른다:
- get_wrong_concepts 대신 get_easy_concepts를 먼저 부른다. 새 개념 없이, 돌려받은 이미 맞힌 쉬운 개념 {TIRED_CONCEPTS}개만 듣기로 다시 듣는다. 듣기 구간 제목에 그 개념 이름을 그대로 넣는다.
- 맞힌 개념이 아직 없으면 list_units의 next_unit에서 가장 쉬운 내용 하나만 가볍게 듣는다.
- 퀴즈(quiz) 구간은 두지 않는다. quiz에는 마지막에 "딱 한 문제만?" 하고 물어볼 개념 정확히 1개만 적는다.
- 구간 minutes 합계는 요청에 적힌 피곤 모드 분의 ±10% 안이고, 마지막 구간은 정리(summary)다. 모드 배분은 따르지 않는다."""

# 개요 저장 뒤 동시에 부르는 두 호출(PRD 9.4 G24): 첫 구간 전체 글, 퀴즈 내용.
SCRIPT_SYSTEM = """너는 버스에서 이어폰으로 듣는 공부 음성의 대본을 쓴다.
- 해요체로, 짧고 말하듯이 쓴다. 제목·목록 기호·마크다운 없이 소리 내어 읽을 글만 쓴다.
- 코드·수식은 읽지 않고 "정리 카드에서 확인하세요"라고 한다.
- 주어진 교재 내용만 근거로 쓰고, 교재에 없는 내용은 지어내지 않는다."""

QUIZ_SYSTEM = """너는 버스에서 푸는 짧은 퀴즈를 만든다. 주어진 개념마다, 주어진 순서 그대로 하나씩 만든다.
- ear: 귀로 듣고 푸는 문제. type은 "ox"(O/X) 또는 "two"(2지선다), question은 30자 안팎. ox면 choices는 빈 배열, answer는 "O" 또는 "X". two면 choices는 보기 2개, answer는 정답 보기 글.
- eye: 화면으로 푸는 4지선다. choices는 보기 정확히 4개(각 15자 안팎), answer는 정답 보기 번호(0부터 3).
- explanation: 해설 한두 문장.
- 주어진 교재 내용만 근거로 쓰고, 모든 문장은 해요체."""

_STR = {"type": "string"}
QUIZ_SCHEMA = {
    "type": "object",
    "properties": {
        "quiz": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "ear": {
                        "type": "object",
                        "properties": {
                            "type": {"type": "string", "enum": ["ox", "two"]},
                            "question": _STR,
                            "choices": {"type": "array", "items": _STR},
                            "answer": _STR,
                        },
                        "required": ["type", "question", "choices", "answer"],
                        "additionalProperties": False,
                    },
                    "eye": {
                        "type": "object",
                        "properties": {"question": _STR, "choices": {"type": "array", "items": _STR}, "answer": {"type": "integer"}},
                        "required": ["question", "choices", "answer"],
                        "additionalProperties": False,
                    },
                    "explanation": _STR,
                },
                "required": ["ear", "eye", "explanation"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["quiz"],
    "additionalProperties": False,
}


class Cancelled(Exception):
    """앱이 연결을 끊음(PRD 9.4 G6)."""


def split_minutes(mode: str, minutes: int) -> dict[str, int]:
    """모드 배분(%)을 이동 분에 맞춘 종류별 목표 분(SPEC 3.3)."""
    return {kind: round(minutes * pct / 100) for kind, pct in MODE_SPLITS[mode].items()}


def split_problem(mode: str, segments: list[dict]) -> str | None:
    """종류별 분이 모드 배분에서 ±10%포인트(짧은 이동은 1분)를 넘으면 고칠 점."""
    total = sum(int(s["minutes"]) for s in segments if s["kind"] in MODE_SPLITS[mode])
    if not total:
        return None
    slack = max(total * SPLIT_TOLERANCE / 100, 1)
    target = split_minutes(mode, total)
    for kind, want in target.items():
        got = sum(int(s["minutes"]) for s in segments if s["kind"] == kind)
        if abs(got - total * MODE_SPLITS[mode][kind] / 100) > slack:
            parts = ", ".join(f"{k} 약 {m}분" for k, m in target.items())
            return f"{MODE_NAMES[mode]} 모드 배분이 맞지 않아요({kind} {got}분). {parts}으로 맞춰 주세요"
    return None


def yesterday_units(user_id: int, today: datetime) -> list[str]:
    """어제(KST) 공부한 계획이 다룬 단원(출근 확인 모드, SPEC 3.3)."""
    day = (today - timedelta(days=1)).strftime("%Y-%m-%d")
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT units FROM plans WHERE user_id = ? AND date(created_at, '+9 hours') = ? ORDER BY id",
            (user_id, day),
        ).fetchall()
    return list(dict.fromkeys(u for (units,) in rows for u in json.loads(units)))


def tired_minutes(minutes: int) -> int:
    """피곤 모드는 이동 분의 약 30%만(SPEC 3.4). 너무 짧아지지 않게 최소 3분."""
    return max(3, round(minutes * TIRED_PERCENT / 100))


def chars_per_minute(tired: bool) -> int:
    """피곤 모드는 문장 사이를 길게 쉬도록 같은 분에 글자를 덜 넣는다(SPEC 3.4 "긴 쉼")."""
    return round(CHARS_PER_MINUTE * TIRED_CHARS_RATIO) if tired else CHARS_PER_MINUTE


TIRED_SCRIPT_NOTE = "\n피곤한 날이에요. 문장을 더 짧게 끊고, 문장 사이에 쉼이 느껴지게 천천히 말하듯 써 주세요."


def _mode(now: datetime) -> str:
    # 오후 3시 전 출근, 이후 퇴근(SPEC 3.3). 모드별 배분은 task11.
    return "morning" if now.hour < EVENING_FROM_HOUR else "evening"


def _more(items: list[str], n: int = 3) -> str:
    return " · ".join(items[:n]) + (S["more"] if len(items) > n else "")


def _pages_detail(groups: list[dict], n: int = 3) -> str:
    """찾은 쪽을 파일별로 묶는다: 'cnn.pdf 2–3, 47–48쪽 외'."""
    groups = sorted(groups, key=lambda g: (g["file_name"], g["source_pages"][0]))
    by_file: dict[str, list[str]] = {}
    for g in groups[:n]:
        p = g["source_pages"]
        by_file.setdefault(g["file_name"], []).append(f"{p[0]}–{p[-1]}" if len(p) > 1 else f"{p[0]}")
    text = " · ".join(f"{name} {', '.join(spans)}쪽" for name, spans in by_file.items())
    return text + (S["more"] if len(groups) > n else "")


class Run:
    def __init__(self, user_id: int, req: dict, emit, cancel: threading.Event):
        self.user_id, self.req, self.emit, self.cancel = user_id, req, emit, cancel
        self.now = clock.now()
        self.mode = _mode(self.now)
        self.tired = req["condition"] == "tired"
        self.minutes = tired_minutes(req["minutes"]) if self.tired else req["minutes"]  # 계획이 채울 분
        self.easy_names: list[str] | None = None  # 피곤 모드: get_easy_concepts를 부르기 전에는 None
        self.wrong_names: list[str] | None = None  # get_wrong_concepts를 부르기 전에는 None
        self.found: dict[str, dict] = {}  # source → 검색 묶음
        self.searched = False
        self.plan_id: int | None = None
        self.plan: dict | None = None
        self.providers: list[str] = []  # 개요 뒤 상세 호출을 맡은 공급자
        # 개요 뒤 상세 호출·TTS를 돌린다. 기다리는 동안 취소를 확인하려고 따로 돌린다(PRD 9.4 G6)
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.jobs: list = []

    # --- 진행 이벤트 ---

    def step_event(self, step: int, text: str, detail: str) -> None:
        # 도구를 부른 순서와 상관없이 보낸다. 화면은 step 자리에 넣는다.
        self.emit({"step": step, "text": text, "detail": detail})

    def check_cancel(self) -> None:
        if self.cancel.is_set():
            raise Cancelled

    def wait(self, job):
        """job이 끝날 때까지 기다리며 취소와 다른 작업의 실패를 먼저 확인한다."""
        while True:
            try:
                return job.result(timeout=POLL_SEC)
            except TimeoutError:
                self.check_cancel()
                for other in self.jobs:
                    if other is not job and other.done() and other.exception():
                        raise other.exception()

    # --- 도구 실행 ---

    def execute(self, name: str, args: dict) -> dict:
        self.check_cancel()
        try:
            if name == "get_wrong_concepts":
                out = self.get_wrong_concepts(int(args.get("limit", 5)))
            elif name == "get_easy_concepts":
                out = self.get_easy_concepts(int(args.get("limit", TIRED_CONCEPTS)))
            elif name == "search_materials":
                out = self.search_materials(str(args["query"]), int(args.get("k", 3)))
            elif name == "list_units":
                out = tools.list_units(self.user_id)
            elif name == "save_plan":
                out = self.save_plan(args["plan"])
            else:
                out = {"error": f"없는 도구예요: {name}"}
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            out = {"error": f"인자 형식이 맞지 않아요: {e!r}"}
        self.check_cancel()
        return out

    def get_wrong_concepts(self, limit: int) -> dict:
        concepts = tools.get_wrong_concepts(self.user_id, limit)
        if self.wrong_names is None:
            self.wrong_names = [c["concept"] for c in concepts]
            if concepts:
                self.step_event(1, S["wrong_found"](len(concepts)), _more(self.wrong_names))
            else:
                self.step_event(1, S["wrong_none"], S["wrong_none_detail"])
        return {"concepts": concepts}

    def get_easy_concepts(self, limit: int) -> dict:
        concepts = tools.get_easy_concepts(self.user_id, limit)
        if self.easy_names is None:
            self.easy_names = [c["concept"] for c in concepts]
            if concepts:
                self.step_event(1, S["easy_found"](len(concepts)), _more(self.easy_names))
            else:
                self.step_event(1, S["easy_none"], S["easy_none_detail"])
        return {"concepts": concepts}

    def search_materials(self, query: str, k: int) -> dict:
        results = tools.search_materials(self.user_id, query, k)
        self.searched = True
        for r in results:
            self.found[r["source"]] = r
        pages = sum(len(r["source_pages"]) for r in self.found.values())
        if pages:
            self.step_event(2, S["pages_found"](pages), _pages_detail(list(self.found.values())))
        else:
            self.step_event(2, S["pages_none"], S["pages_none_detail"])
        return {"results": results}

    def check_plan(self, plan: dict) -> str | None:
        """규칙에 어긋나면 LLM에게 돌려줄 고칠 점, 맞으면 None."""
        if self.tired:
            if self.easy_names is None or not self.searched:
                return "먼저 get_easy_concepts와 search_materials를 불러 주세요"
        elif self.wrong_names is None or not self.searched:
            return "먼저 get_wrong_concepts와 search_materials를 불러 주세요"
        segments, quiz, minutes = plan["segments"], plan["quiz"], self.minutes
        if not segments:
            return "segments가 비어 있어요"
        lo, hi = math.ceil(minutes * 0.9), math.floor(minutes * 1.1)
        total = sum(int(s["minutes"]) for s in segments)
        if not lo <= total <= hi:
            return f"구간 minutes 합계가 {total}분이에요. {lo}~{hi}분으로 맞춰 주세요"
        if self.tired:
            return self.check_tired(segments, quiz) or self.check_sources(segments + quiz)
        # 스크립트 길이는 검사하지 않는다: 개요는 요지만, 첫 구간 전체 글은 저장 뒤 따로 만든다(PRD 9.4 G24)
        quiz_segments = sum(s["kind"] == "quiz" for s in segments)
        if len(quiz) < quiz_segments:
            return f"퀴즈 구간이 {quiz_segments}개인데 퀴즈 개념은 {len(quiz)}개예요. 퀴즈 구간 수 이상으로 맞춰 주세요"
        if minutes < 10 and len(quiz) != 3:
            return "이동이 10분 미만이면 퀴즈는 3문제예요"
        problem = split_problem(self.mode, segments)
        if problem:
            return problem
        if self.mode == "morning" and segments[0]["kind"] != "quiz":
            return "출근 확인 모드는 첫 구간이 퀴즈예요. 어제 단원·오답 퀴즈를 먼저 넣어 주세요"
        if self.wrong_names:
            first = segments[0]["title"] + segments[0]["script"]
            if not any(name in first for name in self.wrong_names):
                return f"첫 구간은 오답 개념({', '.join(self.wrong_names)}) 중 하나로, 제목에 개념 이름을 넣어 주세요"
        return self.check_sources(segments + quiz)

    def check_sources(self, items: list[dict]) -> str | None:
        allowed = set(self.found) | {NOT_IN_BOOK}
        for item in items:
            for src in item["source_pages"]:
                if src not in allowed:
                    return f"출처 '{src}'는 search_materials 결과에 없어요. 결과의 source를 그대로 쓰거나 비워 주세요"
        return None

    def check_tired(self, segments: list[dict], quiz: list[dict]) -> str | None:
        """피곤 모드 규칙(SPEC 3.4): 퀴즈 구간 없음, 마지막에 물어볼 한 문제, 새 개념 없이 이미 맞힌 쉬운 개념만."""
        if any(s["kind"] == "quiz" for s in segments):
            return "피곤 모드는 퀴즈 구간을 두지 않아요. 듣기와 정리만 넣어 주세요"
        if len(quiz) != 1:
            return "피곤 모드는 마지막에 물어볼 퀴즈 개념을 정확히 1개만 적어 주세요"
        if not self.easy_names:
            return None  # 아직 맞힌 개념이 없는 첫 사용: 다음 단원에서 쉬운 내용 하나
        listen = [s for s in segments if s["kind"] == "listen"]
        used = set()
        for s in listen:
            names = [n for n in self.easy_names if n in s["title"] + s["script"]]
            if not names:
                return f"피곤 모드는 새 개념 없이 이미 맞힌 개념({', '.join(self.easy_names)})만 다뤄요. 듣기 구간 제목에 개념 이름을 넣어 주세요"
            used.update(names)
        want = min(TIRED_CONCEPTS, len(self.easy_names))
        if len(used) != want:
            return f"이미 맞힌 쉬운 개념 {want}개를 모두 듣기로 넣어 주세요(지금 {len(used)}개)"
        return None

    def save_plan(self, plan: dict) -> dict:
        if self.plan_id is not None:
            return {"saved": True, "plan_id": self.plan_id}
        problem = self.check_plan(plan)
        if problem:
            return {"error": problem}
        segments = [
            {
                "kind": s["kind"],
                "title": s["title"],
                "script": s["script"],
                "source_pages": s["source_pages"] or [NOT_IN_BOOK],
                "minutes": int(s["minutes"]),
                "audio_id": None,
            }
            for s in plan["segments"]
        ]
        first = segments[0]
        if first["kind"] == "listen" and first["minutes"] > FIRST_LISTEN_MINUTES:
            # 첫 구간은 상한까지만, 나머지는 같은 내용의 다음 구간으로 듣는 동안 만든다(PRD 9.4 G24 ⑪)
            segments.insert(1, {**first, "minutes": first["minutes"] - FIRST_LISTEN_MINUTES})
            first["minutes"] = FIRST_LISTEN_MINUTES
        if self.tired:  # 퀴즈는 기본 없음. 마지막에 "딱 한 문제만?" 하고 물어볼 선택 구간만 서버가 붙인다(SPEC 3.4)
            segments.append({
                "kind": "quiz", "title": VOICE_COPY["one_more_title"], "script": VOICE_COPY["one_more_title"],
                "source_pages": plan["quiz"][0]["source_pages"] or [NOT_IN_BOOK], "minutes": 1, "audio_id": None, "optional": True,
            })
        # 퀴즈 내용(ear·eye·explanation)은 write_details가 채운다
        quiz = [{"concept": q["concept"], "source_pages": q["source_pages"] or [NOT_IN_BOOK]} for q in plan["quiz"]]
        used = {src for s in segments for src in s["source_pages"]}
        units = list(dict.fromkeys(r["unit"] for src, r in self.found.items() if src in used))
        self.insert(plan["reason"], segments, quiz, units)
        listen = [s["title"] for s in segments if s["kind"] == "listen"]
        if quiz:
            self.step_event(3, S["quiz_placed"](len(quiz)), _more([q["concept"] for q in quiz]))
        else:
            self.step_event(3, S["quiz_none"], "")
        self.step_event(4, S["listen_placed"](len(listen)), _more(listen))
        return {"saved": True, "plan_id": self.plan_id}

    # --- 개요 뒤: 첫 구간 글·퀴즈 내용(동시) → 첫 구간 음성 ---

    def _texts(self, sources: list[str]) -> str:
        texts = [f"[{src}]\n{self.found[src]['text']}" for src in sources if src in self.found]
        return "\n\n".join(texts) or NOT_IN_BOOK

    def write_script(self, segment: dict) -> str:
        want = segment["minutes"] * chars_per_minute(self.tired)
        prompt = (
            f"구간 제목: {segment['title']}\n다룰 요지: {segment['script']}\n"
            f"길이: 약 {want}자({segment['minutes']}분 분량){TIRED_SCRIPT_NOTE if self.tired else ''}\n\n"
            f"교재 내용:\n{self._texts(segment['source_pages'])}"
        )
        script, provider = llm.generate(SCRIPT_SYSTEM, prompt)
        self.providers.append(provider)
        if not want * 0.7 <= len(script) <= want * 1.3:  # 다시 쓰게 하지 않고 기록만(PRD 9.4 G24)
            log.info("첫 구간 길이 %d자(목표 %d자)", len(script), want)
        return script

    def write_quiz(self) -> tuple[list[dict], str]:
        concepts = self.plan["quiz"]
        prompt = "\n\n".join(
            f"{i}. 개념: {q['concept']}\n교재 내용:\n{self._texts(q['source_pages'])}" for i, q in enumerate(concepts, 1)
        )
        out, provider = llm.generate(QUIZ_SYSTEM, prompt, QUIZ_SCHEMA)
        made = out.get("quiz") if isinstance(out, dict) else None
        if not isinstance(made, list):  # 최상위 모양이 다르면 정리 카드로(PRD 9.4 G5)
            raise llm.LLMFailed(f"quiz shape: {type(out).__name__}")
        if len(made) < len(concepts):
            raise llm.LLMFailed(f"quiz {len(made)}/{len(concepts)}")
        try:
            return [self._quiz_item(q, m) for q, m in zip(concepts, made)], provider
        except (KeyError, TypeError) as e:  # LLM 출력 형식 오류도 정리 카드로(PRD 9.4 G5)
            raise llm.LLMFailed(f"quiz format: {e!r}") from e

    @staticmethod
    def _quiz_item(q: dict, m: dict) -> dict:
        ear, eye = m["ear"], m["eye"]
        if len(eye["choices"]) != 4 or eye["answer"] not in range(4):
            raise llm.LLMFailed("eye choices")
        if ear["type"] == "ox":
            if ear["answer"] not in ("O", "X"):
                raise llm.LLMFailed("ear ox answer")
            ear = {k: v for k, v in ear.items() if k != "choices"}
        elif ear["type"] != "two" or len(ear["choices"]) != 2 or ear["answer"] not in ear["choices"]:
            raise llm.LLMFailed("ear two choices")
        return {
            "concept": q["concept"],
            "ear": {**ear, "audio_id": None},
            "eye": {**eye, "audio_id": None},
            "explanation": m["explanation"],
            "explanation_audio_id": None,
            "source_pages": q["source_pages"],
        }

    def write_details(self) -> None:
        """첫 구간 전체 글과 퀴즈 내용을 동시에 만들고, 글이 나오면 바로 첫 구간 음성을 만든다."""
        first = self.plan["segments"][0]
        quiz_job = self.pool.submit(self.write_quiz) if self.plan["quiz"] else None
        script_job = self.pool.submit(self.write_script, first) if first["kind"] == "listen" else None
        self.jobs = [j for j in (quiz_job, script_job) if j]
        if script_job:
            first["script"] = self.wait(script_job)
        self.check_cancel()
        self.first_audio()
        if quiz_job:
            self.plan["quiz"], provider = self.wait(quiz_job)
            self.providers.append(provider)

    # --- 저장 ---

    def insert(self, reason: str, segments: list[dict], quiz: list[dict], units: list[str]) -> None:
        self.plan = {
            "mode": self.mode,
            "condition": self.req["condition"],
            "minutes": self.minutes,
            "trip_minutes": self.req["minutes"],
            "playback_rate": TIRED_RATE if self.tired else None,  # 피곤 모드는 0.85배로 시작(SPEC 5.4)
            "reason": reason,
            "listen_minutes": sum(s["minutes"] for s in segments if s["kind"] == "listen"),
            "quiz_count": len(quiz),
            "segments": segments,
            "quiz": quiz,
        }
        with db.connect() as conn:
            self.plan_id = conn.execute(
                "INSERT INTO plans (user_id, minutes, condition, topic, route_id, plan, units) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    self.user_id,
                    self.req["minutes"],
                    self.req["condition"],
                    self.req.get("topic"),
                    self.req.get("route_id"),
                    json.dumps(self.plan, ensure_ascii=False),
                    json.dumps(units, ensure_ascii=False),
                ),
            ).lastrowid

    def save_card(self) -> bool:
        """LLM이 모두 실패하면 가장 최근 정리 카드의 '오늘 배운 3가지'를 듣는 계획(PRD 9.4 G5)."""
        with db.connect() as conn:
            row = conn.execute(
                "SELECT summary FROM plans WHERE user_id = ? AND summary IS NOT NULL ORDER BY finished_at DESC, id DESC LIMIT 1",
                (self.user_id,),
            ).fetchone()
        learned = json.loads(row[0]).get("learned", []) if row else []
        if not learned:
            return False
        script = "\n".join(item["text"] for item in learned)
        sources = list(dict.fromkeys(src for item in learned for src in item.get("source_pages", [])))
        minutes = max(1, math.ceil(len(script) / CHARS_PER_MINUTE))
        segment = {
            "kind": "listen",
            "title": VOICE_COPY["card_title"],
            "script": script,
            "source_pages": sources or [NOT_IN_BOOK],
            "minutes": minutes,
            "audio_id": None,
        }
        self.insert(VOICE_COPY["card_reason"], [segment], [], [])
        self.step_event(3, S["card_used"], S["card_used_detail"])
        self.step_event(4, S["card_placed"](len(learned)), _more(sources))
        return True

    def first_audio(self) -> None:
        """첫 구간 mp3까지 만든다. 나머지는 듣는 동안(task5)."""
        first = self.plan["segments"][0]
        voice = tts.voice_of(self.user_id)  # 설정에서 고른 목소리(FR-017)
        try:
            # 만들기는 따로 돌리고 저장은 여기서: 취소 뒤 늦게 끝난 TTS가 mp3를 남기지 않는다
            data = self.wait(self.pool.submit(tts.synthesize, first["script"], voice["id"]))
        except (Cancelled, llm.LLMFailed):
            raise
        except Exception:
            log.exception("첫 구간 TTS 실패")
            self.check_cancel()
            self.step_event(5, S["audio_failed"], S["audio_failed_detail"])
            return
        self.check_cancel()
        first["audio_id"] = tts.save(data)
        self.step_event(5, S["audio_ready"], S["audio_ready_detail"](voice["name"]))

    def finish(self, provider: str | None, started: float) -> None:
        with db.connect() as conn:
            conn.execute(
                "UPDATE plans SET plan = ?, llm_provider = ?, generated_sec = ? WHERE id = ?",
                (json.dumps(self.plan, ensure_ascii=False), provider, round(time.monotonic() - started, 1), self.plan_id),
            )

    def delete(self) -> None:
        if self.plan_id is not None:
            with db.connect() as conn:
                conn.execute("DELETE FROM plans WHERE id = ?", (self.plan_id,))
            self.plan_id = None
        audio_id = self.plan and self.plan["segments"][0]["audio_id"]
        if audio_id:
            tts.remove(audio_id)


def _route_note(req: dict, user_id: int) -> str:
    """노선이 있으면 버스 구간을 알려 챕터를 구간 단위로 나누게 한다(SPEC 5.1)."""
    route = routes.get(user_id, req["route_id"]) if req.get("route_id") else None
    if not route or not route["legs"]:
        return ""
    parts = []
    for leg in route["legs"]:
        if leg["wait_minutes"]:
            parts.append(f"환승 대기 약 {leg['wait_minutes']}분")
        parts.append(f"{leg['bus_no'] or '버스'}번 약 {leg['minutes']}분")
    return f" 버스 구간: {', '.join(parts)}. 버스가 바뀌는 때에 맞춰 챕터를 나누고, 환승 직전에는 짧게 끝나는 구간을 둬 주세요."


def _prompt(req: dict, now: datetime, user_id: int) -> str:
    mode = _mode(now)
    # 사용자가 홈에서 단원을 골랐으면 그 단원만 다룬다(에이전트가 다른 단원을 섞지 않게)
    topic = f", 주제: {req['topic']} (사용자가 고른 단원이에요. 이 단원 내용으로만 계획을 짜 주세요)" if req.get("topic") else ""
    if req["condition"] == "tired":
        return (
            f"이동 {req['minutes']}분, 컨디션: tired, 현재 시각: {now:%Y-%m-%d %H:%M}{topic}. "
            f"피곤 모드: 이동 분의 약 {TIRED_PERCENT}%인 {tired_minutes(req['minutes'])}분만 계획해요. "
            f"이미 맞힌 쉬운 개념 {TIRED_CONCEPTS}개만 다시 듣고 퀴즈 구간은 두지 않아요. 계획을 만들어 주세요."
        )
    split = ", ".join(f"{kind} 약 {m}분" for kind, m in split_minutes(mode, req["minutes"]).items())
    if mode == "morning":
        units = [] if req.get("topic") else yesterday_units(user_id, now)
        extra = "" if req.get("topic") else f" 어제 공부한 단원: {', '.join(units)}." if units else " 어제 공부한 기록이 없어요."
    else:
        extra = " 오늘 배운 단원은 위 주제예요." if req.get("topic") else ""
    return (
        f"이동 {req['minutes']}분, 컨디션: {req['condition']}, 현재 시각: {now:%Y-%m-%d %H:%M}{topic}. "
        f"모드: {MODE_NAMES[mode]}, 배분: {split}.{extra}{_route_note(req, user_id)} 계획을 만들어 주세요."
    )


def build_plan(user_id: int, req: dict, emit, cancel: threading.Event) -> None:
    """에이전트를 돌려 계획을 저장한다. 끝나면 마지막 이벤트로 {plan_id} 또는 {error, text}."""
    started = time.monotonic()
    run = Run(user_id, req, emit, cancel)
    try:
        with db.connect() as conn:
            has_materials = conn.execute("SELECT 1 FROM materials WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
        if not has_materials:
            emit({"error": "no_materials", "text": VOICE_COPY["errors"]["no_materials"]})
            return
        try:
            provider = llm.run_agent(SYSTEM, _prompt(req, run.now, user_id), run.execute)
            if run.plan_id is None:
                raise llm.LLMFailed("plan not saved")
            run.check_cancel()
            run.write_details()
            # 계획의 일부라도 대체 공급자가 만들었으면 openai로 남긴다
            provider = "openai" if "openai" in [provider, *run.providers] else provider
        except llm.LLMFailed as e:
            log.warning("LLM으로 계획을 만들지 못함: %s", e)
            run.jobs = []  # 실패한 상세 호출이 정리 카드 TTS 기다림(Run.wait)을 깨지 않게 비운다
            run.delete()  # 개요만 저장된 계획은 지운다
            provider = None
            if not run.save_card():
                emit({"error": "generation_failed", "text": VOICE_COPY["errors"]["generation_failed"]})
                return
            run.check_cancel()
            run.first_audio()
        run.finish(provider, started)
        run.check_cancel()
        emit({"plan_id": run.plan_id})
    except Cancelled:
        run.delete()
    except Exception:
        log.exception("계획 생성 오류")
        run.delete()
        emit({"error": "generation_failed", "text": VOICE_COPY["errors"]["generation_failed"]})
    finally:
        run.pool.shutdown(wait=False, cancel_futures=True)  # 취소 뒤 남은 호출은 결과를 버린다


# --- 나머지 구간: 듣는 동안 뒤에서 글·mp3를 만든다(SPEC 4.1 먼저 듣기 시작, DEC-059) ---

PLAYABLE = ("listen", "summary")  # 음성으로 듣는 구간. 퀴즈 구간은 문제·해설 mp3를 만든다
QUIZ_PARTS = ("ear", "eye", "explanation")
SOURCE = re.compile(r"(.+) (\d+)(?:–(\d+))?쪽")  # tools.source_label 형식: 'cnn.pdf 47–48쪽'
_filling: set[int] = set()  # 지금 만드는 계획
_failed: dict[int, dict[tuple, int]] = {}  # 계획마다 구간·퀴즈 음성이 실패한 횟수. FILL_TRIES번까지만 다시 만든다(비용, DEC-100)
_written: set[tuple[int, int]] = set()  # 전체 글을 이미 쓴 (계획, 구간)
_fill_lock = threading.Lock()


def _source_texts(user_id: int, sources: list[str]) -> str:
    """출처 표시에서 파일·쪽을 읽어 교재 글을 꺼낸다."""
    texts = []
    for src in sources:
        m = SOURCE.fullmatch(src)
        if not m:
            continue
        first, last = int(m[2]), int(m[3] or m[2])
        got = materials.collection().get(
            where={"$and": [{"user_id": user_id}, {"file_name": m[1]}, {"page": {"$in": list(range(first, last + 1))}}]},
            include=["documents", "metadatas"],
        )
        pages = sorted(zip((meta["page"] for meta in got["metadatas"]), got["documents"]))
        if pages:
            texts.append(f"[{src}]\n" + "\n".join(text for _, text in pages))
    return "\n\n".join(texts) or NOT_IN_BOOK


def write_rest_script(user_id: int, segment: dict, before: dict, tired: bool = False) -> str:
    """나머지 구간 전체 글. 첫 구간과 같은 방식(SCRIPT_SYSTEM, llm.generate의 Claude→OpenAI 대체)."""
    want = segment["minutes"] * chars_per_minute(tired)
    # 4분 상한으로 나뉜 뒷부분(DEC-017)은 앞 구간 글에 이어 쓴다
    follow = (
        f"앞 구간에 이어지는 글이에요. 앞 구간에서 한 말은 되풀이하지 않아요.\n앞 구간 글:\n{before['script']}\n\n"
        if before["title"] == segment["title"]
        else ""
    )
    prompt = (
        f"구간 제목: {segment['title']}\n다룰 요지: {segment['script']}\n"
        f"길이: 약 {want}자({segment['minutes']}분 분량){TIRED_SCRIPT_NOTE if tired else ''}\n\n{follow}"
        f"교재 내용:\n{_source_texts(user_id, segment['source_pages'])}"
    )
    script, _ = llm.generate(SCRIPT_SYSTEM, prompt)
    return script


def _update_segment(plan_id: int, index: int, **fields) -> bool:
    """구간 하나만 고쳐 저장한다. 계획이 지워졌거나 끝났으면 False."""
    with db.connect() as conn:
        row = conn.execute("SELECT plan FROM plans WHERE id = ? AND finished_at IS NULL", (plan_id,)).fetchone()
        if not row:
            return False
        plan = json.loads(row[0])
        plan["segments"][index].update(fields)
        conn.execute("UPDATE plans SET plan = ? WHERE id = ?", (json.dumps(plan, ensure_ascii=False), plan_id))
    return True


def _fill_segment(user_id: int, plan_id: int, segments: list[dict], index: int, tired: bool = False) -> None:
    segment = segments[index]
    script = segment["script"]
    # 첫 구간은 계획을 만들 때 전체 글을 썼다. 글을 쓴 뒤 TTS만 실패했으면 글은 다시 쓰지 않는다(비용)
    if index > 0 and (plan_id, index) not in _written:
        script = write_rest_script(user_id, segment, segments[index - 1], tired)
        if not _update_segment(plan_id, index, script=script):
            return
        _written.add((plan_id, index))
    audio_id = tts.save(tts.synthesize(script, tts.voice_of(user_id)["id"]))
    if not _update_segment(plan_id, index, audio_id=audio_id):
        tts.remove(audio_id)


def _audio_ref(plan: dict, key: tuple) -> dict:
    """key가 가리키는 audio_id 자리: ('seg', i) 구간, ('quiz', q, 'ear'|'eye') 문제, ('quiz', q, 'explanation') 해설."""
    if key[0] == "seg":
        return plan["segments"][key[1]]
    item = plan["quiz"][key[1]]
    return item if key[2] == "explanation" else item[key[2]]


def _audio_field(key: tuple) -> str:
    return "explanation_audio_id" if key[-1] == "explanation" else "audio_id"


def _next_job(plan: dict, failed: dict) -> tuple | None:
    """구간 순서대로 음성이 없는 것. 퀴즈 구간에 닿으면 그 구간 문제마다 귀·눈·해설(DEC-064)."""
    groups = quiz.quiz_groups(plan["segments"], len(plan["quiz"]))
    for i, s in enumerate(plan["segments"]):
        keys = [("seg", i)] if s["kind"] in PLAYABLE else [("quiz", q, p) for q in groups.get(i, []) for p in QUIZ_PARTS]
        for key in keys:
            if failed.get(key, 0) < FILL_TRIES and not _audio_ref(plan, key)[_audio_field(key)]:
                return key
    return None


def _save_quiz_audio(plan_id: int, key: tuple, audio_id: str) -> bool:
    """퀴즈 mp3 하나를 저장한다. 계획이 지워졌거나 끝났으면 False."""
    with db.connect() as conn:
        row = conn.execute("SELECT plan FROM plans WHERE id = ? AND finished_at IS NULL", (plan_id,)).fetchone()
        if not row:
            return False
        plan = json.loads(row[0])
        _audio_ref(plan, key)[_audio_field(key)] = audio_id
        conn.execute("UPDATE plans SET plan = ? WHERE id = ?", (json.dumps(plan, ensure_ascii=False), plan_id))
    return True


def _fill_quiz(user_id: int, plan_id: int, plan: dict, key: tuple) -> None:
    text = quiz.speech_texts(plan["quiz"][key[1]])[key[2]]
    audio_id = tts.save(tts.synthesize(text, tts.voice_of(user_id)["id"]))
    if not _save_quiz_audio(plan_id, key, audio_id):
        tts.remove(audio_id)


def _fill_rest(user_id: int, plan_id: int) -> None:
    """음성이 없는 구간·퀴즈를 순서대로 하나씩 만든다. FILL_TRIES번 실패한 것은 앱이 글을 speechSynthesis로 읽는다."""
    try:
        failed = _failed.setdefault(plan_id, {})
        while True:
            with db.connect() as conn:
                row = conn.execute("SELECT plan FROM plans WHERE id = ? AND finished_at IS NULL", (plan_id,)).fetchone()
            if not row:
                return
            plan = json.loads(row[0])
            key = _next_job(plan, failed)
            if key is None:
                return
            try:
                if key[0] == "seg":
                    _fill_segment(user_id, plan_id, plan["segments"], key[1], plan.get("condition") == "tired")
                else:
                    _fill_quiz(user_id, plan_id, plan, key)
            except Exception:
                log.exception("%s 음성 만들기 실패(계획 %d)", key, plan_id)
                failed[key] = failed.get(key, 0) + 1
                time.sleep(FILL_RETRY_SEC * failed[key])  # 잠깐 쉬고 다시(한도·순간 오류)
    finally:
        with _fill_lock:
            _filling.discard(plan_id)


def start_filling(user_id: int, plan_id: int) -> None:
    """앱이 계획을 받을 때 부른다. 이미 만드는 중이면 그대로 둔다. 서버가 다시 시작돼도 이어서 만든다."""
    with _fill_lock:
        if plan_id in _filling:
            return
        _filling.add(plan_id)
    threading.Thread(target=_fill_rest, args=(user_id, plan_id), daemon=True).start()


async def plan_events(user_id: int, req: dict, is_disconnected):
    """SSE 스트림. 연결이 끊기면 생성을 멈추고 만들던 계획을 지운다(PRD 9.4 G6)."""
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()
    cancel = threading.Event()

    def emit(event: dict) -> None:
        try:
            loop.call_soon_threadsafe(queue.put_nowait, event)
        except RuntimeError:  # 응답이 이미 끝나 이벤트 루프가 닫힘
            pass

    worker = asyncio.ensure_future(asyncio.to_thread(build_plan, user_id, req, emit, cancel))
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), POLL_SEC)
            except TimeoutError:
                if await is_disconnected() or (worker.done() and queue.empty()):
                    return
                continue
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            if "plan_id" in event or "error" in event:
                return
    finally:
        cancel.set()  # 끊김·취소로 스트림이 닫히면 생성 스레드도 멈춘다
