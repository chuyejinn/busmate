"""노션 페이지를 교재로 가져오기(DEC-099): 페이지 글을 읽어 PDF와 같은 (쪽, 단원, 글) 묶음으로 만든다.
열쇠는 환경변수 NOTION_TOKEN(노션 연결의 비밀 값)으로만 받는다. 그 연결을 초대한 페이지만 읽을 수 있다."""

import os
import re
import time

import httpx

from app.constants import NOTION_CHUNK_CHARS, NOTION_MAX_BLOCKS, NOTION_VERSION

BASE = "https://api.notion.com/v1"
TIMEOUT = 15.0
TRIES = 5  # 노션이 "잠깐만요"(429)나 서버 오류를 주면 기다렸다 다시 묻는다
DEPTH = 3  # 접힌 글(토글·들여쓰기)은 이 깊이까지 읽는다
HEADINGS = ("heading_1", "heading_2")  # 이 제목마다 단원을 나눈다


class NotionError(Exception):
    """code: no_token(열쇠 없음) · bad_token(열쇠가 틀림) · bad_link(주소에서 페이지를 못 찾음)
    · no_access(연결을 초대하지 않았거나 없는 페이지) · failed:<까닭>(그 밖의 실패)"""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def page_id(link: str) -> str:
    """노션 주소나 ID에서 페이지 ID(32자리)를 꺼낸다. 주소 뒤 ?v=… 같은 꼬리는 보지 않는다."""
    tail = link.split("?")[0].split("#")[0].rstrip("/").split("/")[-1].lower()
    dashed = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", tail)
    plain = re.search(r"[0-9a-f]{32}$", tail)  # "제목-<ID>" 꼴의 끝 32자리
    if not (dashed or plain):
        raise NotionError("bad_link")
    return (dashed or plain).group().replace("-", "")


def _get(path: str, **params) -> dict:
    token = os.getenv("NOTION_TOKEN", "")
    if not token:
        raise NotionError("no_token")
    for attempt in range(TRIES):
        try:
            res = httpx.get(
                f"{BASE}/{path}", params=params, timeout=TIMEOUT,
                headers={"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION},
            )
        except httpx.HTTPError as e:
            raise NotionError("failed:network") from e
        if res.status_code == 200:
            return res.json()
        if res.status_code in (429, 500, 502, 503, 504) and attempt < TRIES - 1:
            time.sleep(min(10.0, float(res.headers.get("Retry-After") or 1 + attempt)))
            continue
        break
    if res.status_code == 401:
        raise NotionError("bad_token")
    if res.status_code in (403, 404):
        raise NotionError("no_access")
    try:
        code = res.json().get("code", "")
    except ValueError:
        code = ""
    raise NotionError(f"failed:{res.status_code}:{code}")


def _text(rich: list[dict]) -> str:
    return "".join(r.get("plain_text", "") for r in rich or [])


def _blocks(block_id: str, depth: int, count: list[int]):
    """페이지의 블록을 위에서 아래로 (종류, 글)로 내놓는다. 안에 든 블록은 바로 뒤에 이어진다."""
    cursor = None
    while count[0] < NOTION_MAX_BLOCKS:
        params = {"page_size": 100, **({"start_cursor": cursor} if cursor else {})}
        data = _get(f"blocks/{block_id}/children", **params)
        for b in data.get("results", []):
            count[0] += 1
            kind = b.get("type", "")
            body = b.get(kind) or {}
            text = _text(body.get("rich_text")) if isinstance(body, dict) else ""
            if kind == "table_row":
                text = " | ".join(_text(cell) for cell in body.get("cells", []))
            text = text.strip()
            for i in range(0, len(text), NOTION_CHUNK_CHARS):  # 아주 긴 한 줄(코드 등)은 잘라서 넘긴다
                yield kind, text[i : i + NOTION_CHUNK_CHARS]
            if b.get("has_children") and kind != "child_page" and depth < DEPTH:
                yield from _blocks(b["id"], depth + 1, count)
        cursor = data.get("next_cursor")
        if not data.get("has_more") or not cursor:
            break


def read_page(link: str) -> tuple[str, list[str], list[tuple[int, str, str]]]:
    """(페이지 제목, 단원 목록, [(쪽, 단원, 글)]). 큰 제목마다 단원을 나누고, 긴 글은 묶음(쪽)으로 자른다."""
    pid = page_id(link)
    props = _get(f"pages/{pid}").get("properties", {})
    title = next((_text(p.get("title")) for p in props.values() if p.get("type") == "title"), "").strip() or "노션 페이지"
    sections: list[tuple[str, list[str]]] = [(title, [])]
    for kind, text in _blocks(pid, 1, [0]):
        if kind in HEADINGS:
            sections.append((text, []))
        else:
            sections[-1][1].append(text)
    units, pages = [], []
    for unit, lines in sections:
        chunk = ""
        for line in [*lines, None]:  # None: 단원 끝
            if chunk and (line is None or len(chunk) + len(line) > NOTION_CHUNK_CHARS):
                pages.append((len(pages) + 1, unit, f"{unit}\n{chunk}" if unit != title else chunk))
                chunk = ""
            if line:
                chunk = f"{chunk}\n{line}" if chunk else line
        if lines and unit not in units:
            units.append(unit)
    return title, units, pages
