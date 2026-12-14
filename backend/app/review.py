"""오답 노트 시트와 다시 풀기(FR-018, SPEC 8.2). 틀렸던 문제를 그대로 다시 쓴다(DEC-094):
해설 다시 듣기, 내가 틀린 문제 보기, 교재 페이지 보기, 지금 다시 풀기, 한 번에 다시 풀기."""

import json
import re

from app import db, materials, quiz

REVIEW_PLAN_ID = 0  # 다시 풀기 답은 계획 번호 0으로 기록한다(계획 정답률과 섞이지 않게)
SECONDS_PER_ITEM = 40  # 한 번에 다시 풀기 예상 시간 계산용
SOURCE = re.compile(r"^(?P<file>.+) (?P<a>\d+)(?:–(?P<b>\d+))?쪽$")  # tools.source_label이 만든 글


def _concept(conn, user_id: int, concept_id: int):
    return conn.execute(
        "SELECT id, concept, source_pages, correct_streak FROM wrong_concepts WHERE id = ? AND user_id = ? AND correct_streak < 2",
        (concept_id, user_id),
    ).fetchone()


def _last_wrong(conn, user_id: int, concept: str):
    """이 개념을 가장 최근에 틀린 답과 그 문제. 계획이 지워졌으면 None."""
    for plan_id, quiz_id, mode, answer in conn.execute(
        "SELECT plan_id, quiz_id, mode, answer FROM answers WHERE user_id = ? AND concept = ? AND correct = 0 ORDER BY id DESC",
        (user_id, concept),
    ):
        row = conn.execute("SELECT plan FROM plans WHERE id = ? AND user_id = ?", (plan_id, user_id)).fetchone()
        items = json.loads(row[0])["quiz"] if row else []
        if quiz_id < len(items) and items[quiz_id].get("concept") == concept and "ear" in items[quiz_id]:
            return items[quiz_id], mode, answer
    return None


def _pages(user_id: int, sources: list[str]) -> list[dict]:
    """출처 글("cnn.pdf 47–48쪽")을 교재 쪽 글로 바꾼다."""
    out = []
    for src in sources:
        m = SOURCE.match(src)
        if not m:
            continue
        nums = list(range(int(m["a"]), int(m["b"] or m["a"]) + 1))
        got = materials.collection().get(
            where={"$and": [{"user_id": user_id}, {"file_name": m["file"]}, {"page": {"$in": nums}}]},
            include=["documents", "metadatas"],
        )
        found = sorted(zip(got["metadatas"], got["documents"]), key=lambda x: x[0]["page"])
        out += [{"file_name": m["file"], "page": meta["page"], "text": text} for meta, text in found]
    return out


def _my_answer(item: dict, mode: str, answer: str | None) -> str | None:
    """내가 고른 답을 글로: 귀 O/X(2지선다는 고른 보기), 눈 보기 글."""
    if answer is None:
        return None
    if mode == "eye":
        return item["eye"]["choices"][int(answer)]
    ear = item["ear"]
    return answer if ear["type"] == "ox" else ear["choices"][quiz.EAR_SIDES.index(answer)]


def detail(user_id: int, concept_id: int) -> dict | None:
    """개념 시트에 필요한 것 전부: 문제·해설(+mp3)·내가 고른 답·교재 쪽."""
    with db.connect() as conn:
        row = _concept(conn, user_id, concept_id)
        if not row:
            return None
        last = _last_wrong(conn, user_id, row[1])
    sources = json.loads(row[2])
    out = {"id": row[0], "concept": row[1], "source_pages": sources, "correct_streak": row[3], "item": None, "wrong": None}
    out["pages"] = _pages(user_id, sources)
    if last:
        item, mode, answer = last
        out["item"] = item
        question = item[mode]["question"]
        right = item["eye"]["choices"][item["eye"]["answer"]] if mode == "eye" else item["ear"]["answer"]
        out["wrong"] = {"mode": mode, "question": question, "my_answer": _my_answer(item, mode, answer), "answer": right}
    return out


def retry(user_id: int, concept_id: int, mode: str, answer, input_: str) -> dict | None:
    """지금 다시 풀기: 틀렸던 문제로 채점한다. 맞히면 연속 맞힘 +1, 틀리면 0으로(quiz.record와 같은 규칙)."""
    with db.connect() as conn:
        row = _concept(conn, user_id, concept_id)
        last = row and _last_wrong(conn, user_id, row[1])
    if not row or not last:
        return None
    out = quiz.record(user_id, REVIEW_PLAN_ID, concept_id, last[0], mode, answer, input_)
    with db.connect() as conn:
        streak = conn.execute("SELECT correct_streak FROM wrong_concepts WHERE id = ?", (concept_id,)).fetchone()[0]
    return {**out, "correct_streak": streak, "explanation": last[0]["explanation"]}


def all_items(user_id: int) -> dict:
    """한 번에 다시 풀기: 다시 풀 수 있는 오답 개념 전부와 예상 분."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, concept, source_pages, correct_streak FROM wrong_concepts WHERE user_id = ? AND correct_streak < 2 "
            "ORDER BY wrong_at DESC, id DESC",
            (user_id,),
        ).fetchall()
        items = []
        for concept_id, concept, sources, streak in rows:
            last = _last_wrong(conn, user_id, concept)
            if last:
                items.append({"id": concept_id, "concept": concept, "source_pages": json.loads(sources), "correct_streak": streak, "item": last[0]})
    return {"count": len(items), "minutes": max(1, round(len(items) * SECONDS_PER_ITEM / 60)) if items else 0, "items": items}
