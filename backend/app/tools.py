"""계획 에이전트 도구(SPEC 4.3). 도구 이름·정의는 두 LLM 공급자가 함께 쓴다(PRD 9.4 Q8)."""

import json
import re

from app import db, materials

# 줄 맨 앞의 번호 "1." "2)" — 쪽 사이로 번호가 이어지는지 본다(PRD 9.4 G22).
LIST_NO = re.compile(r"^\s*(\d+)[.)]", re.MULTILINE)


def _title(text: str) -> str:
    return text.strip().splitlines()[0].strip()


def _continues(before: str, after: str) -> bool:
    """앞 쪽과 뒤 쪽이 같은 제목이거나 번호가 이어지면 한 내용으로 본다."""
    if _title(before) == _title(after):
        return True
    a, b = LIST_NO.findall(before), LIST_NO.findall(after)
    return bool(a and b and int(a[-1]) + 1 == int(b[0]))


def source_label(file_name: str, pages: list[int]) -> str:
    span = f"{pages[0]}–{pages[-1]}" if len(pages) > 1 else f"{pages[0]}"
    return f"{file_name} {span}쪽"


def _neighbors(user_id: int, file_name: str, page: int) -> dict[int, str]:
    got = materials.collection().get(
        where={"$and": [{"user_id": user_id}, {"file_name": file_name}, {"page": {"$in": [page - 1, page + 1]}}]},
        include=["documents", "metadatas"],
    )
    return {meta["page"]: text for meta, text in zip(got["metadatas"], got["documents"])}


def search_materials(user_id: int, query: str, k: int) -> list[dict]:
    """검색한 쪽마다 앞뒤 쪽이 이어지는 내용이면 묶는다. 저장·검색 API는 쪽 단위 그대로."""
    groups = []
    for hit in materials.search(user_id, query, k):
        name, page = hit["file_name"], hit["page"]
        covered = {p for g in groups if g["file_name"] == name for p in g["source_pages"]}
        if page in covered:
            continue
        texts = {page: hit["text"]}
        near = _neighbors(user_id, name, page)
        if page - 1 in near and page - 1 not in covered and _continues(near[page - 1], hit["text"]):
            texts[page - 1] = near[page - 1]
        if page + 1 in near and page + 1 not in covered and _continues(hit["text"], near[page + 1]):
            texts[page + 1] = near[page + 1]
        pages = sorted(texts)
        groups.append({
            "file_name": name,
            "unit": hit["unit"],
            "source_pages": pages,
            "source": source_label(name, pages),
            "text": "\n".join(texts[p] for p in pages),
        })
    return groups


def get_wrong_concepts(user_id: int, limit: int) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT concept, source_pages FROM wrong_concepts WHERE user_id = ? AND correct_streak < 2 "
            "ORDER BY wrong_at DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [{"concept": c, "source_pages": json.loads(s)} for c, s in rows]


def get_easy_concepts(user_id: int, limit: int) -> list[dict]:
    """이미 맞힌 쉬운 개념(피곤 모드, SPEC 3.4·4.3): 맞힌 적이 있고 지금 오답 노트에 없는 개념, 최근 맞힌 순."""
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT concept FROM answers WHERE user_id = ? AND correct = 1 AND concept NOT IN "
            "(SELECT concept FROM wrong_concepts WHERE user_id = ? AND correct_streak < 2) "
            "GROUP BY concept ORDER BY MAX(id) DESC LIMIT ?",
            (user_id, user_id, limit),
        ).fetchall()
    return [{"concept": c} for (c,) in rows]


def list_units(user_id: int) -> dict:
    """교재 단원 목록과 다음 단원: 기록이 없으면 첫 단원, 있으면 마지막으로 공부한 단원의 다음(PRD 9.4 G5)."""
    with db.connect() as conn:
        rows = conn.execute("SELECT file_name, units FROM materials WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
        last = conn.execute(
            "SELECT units FROM plans WHERE user_id = ? AND finished_at IS NOT NULL ORDER BY finished_at DESC, id DESC LIMIT 1",
            (user_id,),
        ).fetchone()
    units = [{"file_name": name, "unit": unit} for name, names in rows for unit in json.loads(names)]
    if not units:
        return {"units": [], "next_unit": None}
    studied = json.loads(last[0]) if last else []
    # plans.units는 save_plan이 저장한 단원 이름 목록이다
    index = next((i for i, u in enumerate(units) if studied and u["unit"] == studied[-1]), None)
    next_unit = units[0] if index is None else units[min(index + 1, len(units) - 1)]
    return {"units": units, "next_unit": next_unit}


SOURCE_PAGES = {
    "type": "array",
    "items": {"type": "string"},
    "description": "search_materials 결과의 source 값 그대로(예: 'cnn.pdf 47–48쪽'). 근거가 없으면 빈 배열",
}

# save_plan은 개요만 받는다. 첫 구간 전체 글과 퀴즈 내용은 저장 뒤 따로 동시에 만든다(PRD 9.4 G24).
PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string", "description": "계획 이유 한 줄(해요체)"},
        "segments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": ["listen", "quiz", "summary"]},
                    "title": {"type": "string"},
                    "script": {"type": "string", "description": "이 구간에서 다룰 내용 요지 짧은 한 문장(전체 글은 따로 만든다)"},
                    "source_pages": SOURCE_PAGES,
                    "minutes": {"type": "integer", "minimum": 1},
                },
                "required": ["kind", "title", "script", "source_pages", "minutes"],
            },
        },
        "quiz": {
            "type": "array",
            "description": "퀴즈로 낼 개념(문제 내용은 따로 만든다)",
            "items": {
                "type": "object",
                "properties": {"concept": {"type": "string"}, "source_pages": SOURCE_PAGES},
                "required": ["concept", "source_pages"],
            },
        },
    },
    "required": ["reason", "segments", "quiz"],
}

TOOLS = [
    {
        "name": "get_wrong_concepts",
        "description": "아직 못 맞힌 개념을 최근 틀린 순으로 가져온다",
        "parameters": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "minimum": 1}},
            "required": ["limit"],
        },
    },
    {
        "name": "get_easy_concepts",
        "description": "피곤 모드용. 이미 맞힌 쉬운 개념을 최근 맞힌 순으로 가져온다",
        "parameters": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "minimum": 1}},
            "required": ["limit"],
        },
    },
    {
        "name": "search_materials",
        "description": "교재에서 관련 쪽을 검색한다. 이어지는 앞뒤 쪽은 묶어서 준다. 결과의 source를 출처로 쓴다",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}, "k": {"type": "integer", "minimum": 1}},
            "required": ["query", "k"],
        },
    },
    {
        "name": "list_units",
        "description": "교재 단원 목록과 다음에 공부할 단원(next_unit)",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "save_plan",
        "description": "계획 개요를 저장한다. 규칙에 맞지 않으면 error로 고칠 점을 돌려준다",
        "parameters": {"type": "object", "properties": {"plan": PLAN_SCHEMA}, "required": ["plan"]},
    },
]
