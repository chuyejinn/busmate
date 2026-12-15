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
DEPTH = 4  # 접힌 글(토글·들여쓰기·표)은 이 깊이까지 읽는다
PAGE_DEPTH = 3  # 페이지 안의 하위 페이지는 이 깊이까지 따라 들어간다
HEADINGS = ("heading_1", "heading_2")  # 맨 위 페이지에서는 이 제목마다 단원을 나눈다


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


def _blocks(block_id: str, depth: int, pages: int, count: list[int], tick):
    """블록을 위에서 아래로 (종류, 글, 페이지 깊이)로 내놓는다. 안에 든 블록과 하위 페이지의 글은 바로 뒤에 이어진다.
    하위 페이지는 ("child_page", 제목, 깊이)를 먼저 내놓고 그 안으로 들어간다."""
    cursor = None
    while count[0] < NOTION_MAX_BLOCKS:
        params = {"page_size": 100, **({"start_cursor": cursor} if cursor else {})}
        data = _get(f"blocks/{block_id}/children", **params)
        for b in data.get("results", []):
            count[0] += 1
            tick(count[0])
            kind = b.get("type", "")
            body = b.get(kind) or {}
            if kind == "child_page":
                yield kind, (body.get("title") or "").strip() or "이름 없는 페이지", pages + 1
                if pages < PAGE_DEPTH:
                    yield from _blocks(b["id"], 1, pages + 1, count, tick)
                continue
            text = _text(body.get("rich_text")) if isinstance(body, dict) else ""
            if kind == "table_row":
                text = " | ".join(_text(cell) for cell in body.get("cells", []))
            text = text.strip()
            for i in range(0, len(text), NOTION_CHUNK_CHARS):  # 아주 긴 한 줄(코드 등)은 잘라서 넘긴다
                yield kind, text[i : i + NOTION_CHUNK_CHARS], pages
            if b.get("has_children") and depth < DEPTH:
                yield from _blocks(b["id"], depth + 1, pages, count, tick)
        cursor = data.get("next_cursor")
        if not data.get("has_more") or not cursor:
            break


def page_title(link: str) -> tuple[str, str]:
    """(페이지 ID, 제목). 열쇠·주소·권한 문제는 여기서 바로 드러난다."""
    pid = page_id(link)
    props = _get(f"pages/{pid}").get("properties", {})
    title = next((_text(p.get("title")) for p in props.values() if p.get("type") == "title"), "").strip()
    return pid, title or "노션 페이지"


def read_page(link: str, tick=lambda n: None) -> tuple[str, list[str], list[tuple[int, str, str]], bool]:
    """(페이지 제목, 단원 목록, [(쪽, 단원, 글)], 다 못 읽었는지).
    단원은 맨 위 페이지의 큰 제목(제목 1·2)과 바로 아래 하위 페이지마다 나눈다. 하위 페이지 안은 더 나누지 않는다.
    긴 글은 묶음(쪽)으로 자른다. tick(n)은 블록을 n개 읽을 때마다 불린다(진행 표시)."""
    pid, title = page_title(link)
    count = [0]
    sections: list[tuple[str, list[str]]] = [(title, [])]
    for kind, text, pages in _blocks(pid, 1, 0, count, tick):
        if (kind in HEADINGS and pages == 0) or (kind == "child_page" and pages == 1):
            sections.append((text, []))
        elif text:
            sections[-1][1].append(text)
    units, out = [], []
    for unit, lines in sections:
        chunk = ""
        for line in [*lines, None]:  # None: 단원 끝
            if chunk and (line is None or len(chunk) + len(line) > NOTION_CHUNK_CHARS):
                out.append((len(out) + 1, unit, f"{unit}\n{chunk}" if unit != title else chunk))
                chunk = ""
            if line:
                chunk = f"{chunk}\n{line}" if chunk else line
        if lines and unit not in units:
            units.append(unit)
    return title, units, out, count[0] >= NOTION_MAX_BLOCKS
