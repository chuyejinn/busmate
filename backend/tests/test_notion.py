"""노션 페이지를 교재로 가져오기(DEC-099): 가짜 노션 API 응답으로 확인한다."""

import httpx
import pytest

from app import main, materials, notion
from test_materials import client  # noqa: F401  (fixture)

PAGE = "1234567890abcdef1234567890abcdef"
LINK = f"https://www.notion.so/me/DB-{PAGE}?v=ffffffffffffffffffffffffffffffff"


def block(kind, text, children=False, block_id="b"):
    return {"id": block_id, "type": kind, "has_children": children, kind: {"rich_text": [{"plain_text": text}]}}


class Api:
    def __init__(self, monkeypatch, status=200):
        self.status, self.seen = status, []
        self.children = {
            PAGE: [
                block("paragraph", "들어가는 글"),
                block("heading_1", "1. 정규화"),
                block("paragraph", "정규화는 표를 쪼개서 중복을 없애는 일이에요."),
                block("toggle", "더 보기", children=True, block_id="t1"),
                block("heading_2", "2. 트랜잭션"),
                block("bulleted_list_item", "원자성: 모두 되거나 모두 안 되거나"),
                {"id": "x", "type": "divider", "has_children": False, "divider": {}},
            ],
            "t1": [block("paragraph", "1정규형은 칸 하나에 값 하나")],
        }
        monkeypatch.setenv("NOTION_TOKEN", "secret-test")
        monkeypatch.setattr(main, "_spawn", lambda work: work())  # 테스트는 뒤로 미루지 않고 바로 돌린다
        monkeypatch.setattr(httpx, "get", self.get)

    def get(self, url, params, timeout, headers):
        self.seen.append((url, headers))
        api = self

        class Res:
            status_code = api.status.pop(0) if isinstance(api.status, list) else api.status
            headers = {"Retry-After": "0"}

            def json(self):
                if "/pages/" in url:
                    return {"properties": {"이름": {"type": "title", "title": [{"plain_text": "DB 정리"}]}}}
                return {"results": api.children[url.split("/")[-2]], "has_more": False, "next_cursor": None}

        return Res()


def test_page_id_from_link_or_id():
    assert notion.page_id(LINK) == PAGE
    assert notion.page_id("12345678-90ab-cdef-1234-567890abcdef") == PAGE
    assert notion.page_id(f"https://www.notion.so/{'%EC%A0%95' * 200}-{PAGE}?source=copy_link") == PAGE  # 한글 제목이 든 긴 주소
    with pytest.raises(notion.NotionError) as e:
        notion.page_id("https://www.notion.so/me")
    assert e.value.code == "bad_link"


def test_read_page_splits_units_by_heading_and_reads_nested(monkeypatch):
    api = Api(monkeypatch)
    title, units, pages, truncated = notion.read_page(LINK)
    assert (title, units, truncated) == ("DB 정리", ["DB 정리", "1. 정규화", "2. 트랜잭션"], False)
    assert [(no, unit) for no, unit, _ in pages] == [(1, "DB 정리"), (2, "1. 정규화"), (3, "2. 트랜잭션")]
    assert "1정규형" in pages[1][2] and pages[1][2].startswith("1. 정규화")
    assert api.seen[0][1]["Authorization"] == "Bearer secret-test" and api.seen[0][1]["Notion-Version"]


def test_long_unit_is_cut_into_pages(monkeypatch):
    api = Api(monkeypatch)
    api.children[PAGE] = [block("heading_1", "긴 단원")] + [block("paragraph", "가" * 500) for _ in range(5)]
    _, units, pages, _ = notion.read_page(PAGE)
    assert units == ["긴 단원"] and len(pages) == 3 and {unit for _, unit, _ in pages} == {"긴 단원"}


def child(title, block_id):
    return {"id": block_id, "type": "child_page", "has_children": True, "child_page": {"title": title}}


def test_hub_page_reads_child_pages_as_units(monkeypatch):
    """하위 페이지만 모아 둔 페이지(DEC-099): 바로 아래 하위 페이지가 단원이 되고, 그 안의 제목·더 깊은 페이지는 같은 단원이다."""
    api = Api(monkeypatch)
    api.children[PAGE] = [child("Python", "p1"), child("Deep Learning", "p2")]
    api.children["p1"] = [block("heading_1", "pip의 뜻"), block("paragraph", "pip는 파이썬의 앱스토어"), child("단축키", "p3")]
    api.children["p2"] = [block("paragraph", "CNN은 사진을 보는 인공지능")]
    api.children["p3"] = [block("paragraph", "Ctrl+S는 저장")]
    seen = []
    _, units, pages, _ = notion.read_page(PAGE, seen.append)
    assert units == ["Python", "Deep Learning"] and seen[-1] == 7
    assert [unit for _, unit, _ in pages] == ["Python", "Deep Learning"]
    assert "pip의 뜻" in pages[0][2] and "Ctrl+S는 저장" in pages[0][2]


def done(client):  # noqa: F811
    return client.get("/materials/progress").json()


def test_import_saves_material_and_reimport_replaces(client, monkeypatch):  # noqa: F811
    Api(monkeypatch)
    res = client.post("/materials/notion", json={"link": LINK})
    assert (res.status_code, res.json()) == (202, {"started": True, "file_name": "DB 정리"})
    p = done(client)
    assert (p["state"], p["pages_saved"], p["truncated"]) == ("done", 3, False)
    first = client.get("/materials").json()[0]["material_id"]
    client.post("/materials/notion", json={"link": LINK})
    got = client.get("/materials").json()
    assert [(m["file_name"], m["units"]) for m in got] == [("DB 정리", ["DB 정리", "1. 정규화", "2. 트랜잭션"])]
    assert got[0]["material_id"] != first
    assert materials.search(1, "정규화 중복", 1)[0]["unit"] == "1. 정규화"


def test_import_errors(client, monkeypatch):  # noqa: F811
    Api(monkeypatch, status=404)
    assert client.post("/materials/notion", json={"link": LINK}).json() == {"detail": "no_access"}
    assert client.post("/materials/notion", json={"link": "notion"}).json() == {"detail": "bad_link"}
    api = Api(monkeypatch)
    api.children[PAGE] = []
    assert client.post("/materials/notion", json={"link": LINK}).status_code == 202
    assert (done(client)["state"], done(client)["error"]) == ("failed", "empty")
    monkeypatch.delenv("NOTION_TOKEN")
    res = client.post("/materials/notion", json={"link": LINK})
    assert (res.status_code, res.json()) == (400, {"detail": "no_token"})
    assert client.get("/materials").json() == []


def test_second_import_while_one_runs_is_refused(client, monkeypatch):  # noqa: F811
    Api(monkeypatch)
    monkeypatch.setattr(main, "_spawn", lambda work: None)  # 아직 안 끝난 척
    assert client.post("/materials/notion", json={"link": LINK}).status_code == 202
    assert client.post("/materials/notion", json={"link": LINK}).json() == {"detail": "busy"}


def test_rate_limit_waits_and_retries_and_other_failures_say_why(client, monkeypatch):  # noqa: F811
    Api(monkeypatch, status=[429, 200, 200, 429, 200, 200])
    assert client.post("/materials/notion", json={"link": LINK}).status_code == 202 and done(client)["state"] == "done"
    Api(monkeypatch, status=401)
    assert client.post("/materials/notion", json={"link": LINK}).json() == {"detail": "bad_token"}
    Api(monkeypatch, status=400)
    res = client.post("/materials/notion", json={"link": LINK})
    assert (res.status_code, res.json()["detail"]) == (502, "failed:400:")


def test_very_long_line_is_cut(monkeypatch):
    api = Api(monkeypatch)
    api.children[PAGE] = [block("code", "x" * 3000)]
    _, _, pages, _ = notion.read_page(PAGE)
    assert len(pages) == 3 and max(len(text) for _, _, text in pages) <= 1200


def test_long_korean_link_is_accepted(client, monkeypatch):  # noqa: F811
    Api(monkeypatch)
    link = f"https://www.notion.so/{'%EC%A0%95' * 200}-{PAGE}?source=copy_link"
    assert len(link) > 500 and client.post("/materials/notion", json={"link": link}).status_code == 202
