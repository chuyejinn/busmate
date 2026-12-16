"""퀴즈(FR-004, SPEC 6): 퀴즈 구간마다 낼 문제, 소리로 읽을 글, 채점·답 기록·오답 저장."""

import json

from app import db

EAR_SIDES = ("O", "X")  # 귀 모드 답은 자리로 받는다: 왼쪽·⏭ = O(2지선다 1번), 오른쪽·⏮ = X(2번)(SPEC 6.1)


def quiz_groups(segments: list[dict], quiz_count: int) -> dict[int, list[int]]:
    """퀴즈 구간 번호 → 그 구간에서 낼 문제 번호. 퀴즈를 구간 순서대로 고르게 나눈다(DEC-064).
    문제가 퀴즈 구간보다 적으면 구간마다 한 문제씩 내고, 남는 구간은 앞 문제를 복습으로 다시 낸다(DEC-084)."""
    at = [i for i, s in enumerate(segments) if s["kind"] == "quiz"]
    if quiz_count < len(at):
        return {i: [k % quiz_count] if quiz_count else [] for k, i in enumerate(at)}
    return {i: list(range(k * quiz_count // len(at), (k + 1) * quiz_count // len(at))) for k, i in enumerate(at)}


def _numbered(question: str, choices: list[str]) -> str:
    return " ".join([question, *(f"{n}번, {c}." for n, c in enumerate(choices, 1))])


def speech_texts(item: dict) -> dict[str, str]:
    """mp3로 만들 글: 귀 문제(2지선다는 보기까지), 눈 문제(보기 4개까지), 해설. 앱의 기기 음성 대체(quiz.js)와 같은 글."""
    ear, eye = item["ear"], item["eye"]
    return {
        "ear": _numbered(ear["question"], ear.get("choices", [])) if ear["type"] == "two" else ear["question"],
        "eye": _numbered(eye["question"], eye["choices"]),
        "explanation": item["explanation"],
    }


def _correct_answer(item: dict, mode: str):
    """정답을 답과 같은 형식으로: 귀는 'O'/'X'(자리), 눈은 보기 번호(0~3)."""
    if mode == "eye":
        return item["eye"]["answer"]
    ear = item["ear"]
    return ear["answer"] if ear["type"] == "ox" else EAR_SIDES[ear["choices"].index(ear["answer"])]


def valid_answer(mode: str, answer) -> bool:
    if answer is None:
        return True
    if mode == "ear":
        return answer in EAR_SIDES
    return isinstance(answer, int) and 0 <= answer <= 3


def unanswered(user_id: int, plan_id: int, quiz_count: int) -> list[int]:
    """답한 적이 없는 문제 번호. 건너뜀(correct NULL)은 답한 것으로 치지 않는다(DEC-101)."""
    with db.connect() as conn:
        done = {
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT quiz_id FROM answers WHERE user_id = ? AND plan_id = ? AND correct IS NOT NULL", (user_id, plan_id)
            )
        }
    return [i for i in range(quiz_count) if i not in done]


def record(user_id: int, plan_id: int, quiz_id: int, item: dict, mode: str, answer, input_: str) -> dict:
    """채점해 기록하고 오답이면 오답 개념에 넣는다. answer None은 건너뜀(오답 아님, DEC-025)."""
    right = _correct_answer(item, mode)
    correct = None if answer is None else answer == right
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO answers (user_id, plan_id, quiz_id, concept, mode, answer, correct, input) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, plan_id, quiz_id, item["concept"], mode, None if answer is None else str(answer), correct, input_),
        )
        if correct:  # 오답 노트의 개념을 맞히면 연속 맞힘 +1, 2가 되면 목록에서 빠진다(SPEC 7)
            conn.execute(
                "UPDATE wrong_concepts SET correct_streak = correct_streak + 1 WHERE user_id = ? AND concept = ? AND correct_streak < 2",
                (user_id, item["concept"]),
            )
        elif correct is False:
            found = conn.execute(
                "SELECT id FROM wrong_concepts WHERE user_id = ? AND concept = ? AND correct_streak < 2",
                (user_id, item["concept"]),
            ).fetchone()
            if found:  # 같은 개념은 한 줄: 다시 틀리면 최근 틀린 날짜만 바꾸고 연속 맞힘을 0으로
                conn.execute(
                    "UPDATE wrong_concepts SET wrong_at = CURRENT_TIMESTAMP, correct_streak = 0 WHERE id = ?", (found[0],)
                )
            else:
                conn.execute(
                    "INSERT INTO wrong_concepts (user_id, concept, source_pages) VALUES (?, ?, ?)",
                    (user_id, item["concept"], json.dumps(item["source_pages"], ensure_ascii=False)),
                )
    return {"quiz_id": quiz_id, "correct": correct, "skipped": answer is None, "answer": right}
