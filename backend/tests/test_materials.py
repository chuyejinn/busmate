import hashlib
import math
import re

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app import db, materials
from app.main import app

PASSWORD = "test-password"


def fake_embed(texts):
    # bge-m3 대신 쓰는 단어 해시 벡터. 같은 단어가 많을수록 가깝다.
    vectors = []
    for text in texts:
        v = [0.0] * 64
        for word in re.findall(r"\w+", text.lower()):
            v[int(hashlib.md5(word.encode()).hexdigest(), 16) % 64] += 1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        vectors.append([x / norm for x in v])
    return vectors


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "busmate.db")
    monkeypatch.setattr(materials, "CHROMA_PATH", tmp_path / "chroma")
    monkeypatch.setattr(materials, "embed", fake_embed)
    monkeypatch.setattr(materials, "_progress", {})
    monkeypatch.setenv("APP_PASSWORD", PASSWORD)
    c = TestClient(app)
    token = c.post("/auth/login", json={"password": PASSWORD}).json()["token"]
    c.headers["Authorization"] = f"Bearer {token}"
    return c


def make_pdf(pages, toc=None):
    # pages: 쪽마다 넣을 글. 빈 문자열이면 글자 없는 쪽(스캔 쪽 대신).
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    if toc:
        doc.set_toc(toc)
    data = doc.tobytes()
    doc.close()
    return data


def upload(client, name, data, overwrite=False):
    url = "/materials?overwrite=true" if overwrite else "/materials"
    return client.post(url, files={"file": (name, data, "application/pdf")})


def search(client, q, k=3):
    res = client.get("/materials/search", params={"q": q, "k": k})
    assert res.status_code == 200
    return res.json()


def test_pdf_with_text_saves_every_page(client):
    res = upload(client, "cnn.pdf", make_pdf(["convolution kernel", "pooling layer", "fully connected"]))
    assert res.status_code == 200
    body = res.json()
    assert body["file_name"] == "cnn.pdf"
    assert body["pages_total"] == 3
    assert body["pages_saved"] == 3
    assert body["pages_skipped"] == []
    assert isinstance(body["material_id"], int)


def test_blank_pages_are_skipped_with_page_numbers(client):
    res = upload(client, "scan.pdf", make_pdf(["first page", "", "third page", "   "]))
    body = res.json()
    assert body["pages_total"] == 4
    assert body["pages_saved"] == 2
    assert body["pages_skipped"] == [2, 4]
    pages = {r["page"] for r in search(client, "page", k=10)}
    assert pages == {1, 3}


def test_list_shows_file_name_and_pages(client):
    upload(client, "a.pdf", make_pdf(["alpha", "beta"]))
    res = client.get("/materials")
    assert res.status_code == 200
    [item] = res.json()
    assert item["file_name"] == "a.pdf"
    assert item["pages_total"] == 2
    assert item["units"] == ["a.pdf"]


def test_search_returns_file_name_page_unit_text(client):
    pdf = make_pdf(
        ["intro to networks", "convolution kernel stride", "pooling layer max pooling", "recurrent network"],
        toc=[[1, "CNN", 2], [2, "Pooling detail", 3], [1, "RNN", 4]],
    )
    upload(client, "lecture3.pdf", pdf)
    results = search(client, "max pooling layer", k=3)
    assert len(results) == 3
    assert results[0] == {
        "file_name": "lecture3.pdf",
        "page": 3,
        "unit": "CNN",
        "text": "pooling layer max pooling",
    }
    units = {r["page"]: r["unit"] for r in search(client, "network", k=4)}
    # 목차 1단계로 나눈다. 첫 목차 앞의 쪽은 파일명 단원.
    assert units == {1: "lecture3.pdf", 2: "CNN", 3: "CNN", 4: "RNN"}
    assert client.get("/materials").json()[0]["units"] == ["lecture3.pdf", "CNN", "RNN"]


@pytest.mark.parametrize("titles", [["슬라이드 1", "슬라이드 2", "슬라이드 3"], ["Slide 1", "slide 2", "SLIDE3"], ["1", "2", "3"]])
def test_auto_generated_toc_is_ignored(client, titles):
    # 파워포인트 PDF 내보내기처럼 쪽마다 자동 제목이 붙은 목차는 목차가 없는 것으로 본다(PRD 9.4 G4 보완).
    pdf = make_pdf(["intro", "convolution", "pooling"], toc=[[1, t, i + 1] for i, t in enumerate(titles)])
    upload(client, "slides.pdf", pdf)
    assert client.get("/materials").json()[0]["units"] == ["slides.pdf"]
    assert {r["unit"] for r in search(client, "pooling", k=3)} == {"slides.pdf"}


def test_same_file_name_is_409(client):
    first = upload(client, "cnn.pdf", make_pdf(["old content"])).json()
    res = upload(client, "cnn.pdf", make_pdf(["new content"]))
    assert res.status_code == 409
    assert res.json() == {"material_id": first["material_id"], "file_name": "cnn.pdf"}
    assert len(client.get("/materials").json()) == 1


def test_overwrite_replaces_chunks(client):
    upload(client, "cnn.pdf", make_pdf(["old apple", "old banana"]))
    res = upload(client, "cnn.pdf", make_pdf(["new cherry"]), overwrite=True)
    assert res.status_code == 200
    assert res.json()["pages_total"] == 1
    [item] = client.get("/materials").json()
    assert item["pages_total"] == 1
    texts = [r["text"] for r in search(client, "old apple banana cherry", k=10)]
    assert texts == ["new cherry"]


def test_delete_removes_from_search(client):
    keep = upload(client, "keep.pdf", make_pdf(["kernel size"])).json()
    gone = upload(client, "gone.pdf", make_pdf(["kernel stride"])).json()
    assert {r["file_name"] for r in search(client, "kernel")} == {"keep.pdf", "gone.pdf"}
    assert client.delete(f"/materials/{gone['material_id']}").status_code == 204
    assert {r["file_name"] for r in search(client, "kernel")} == {"keep.pdf"}
    assert [m["material_id"] for m in client.get("/materials").json()] == [keep["material_id"]]
    assert client.delete(f"/materials/{gone['material_id']}").status_code == 404


def test_search_with_no_materials_is_empty(client):
    assert search(client, "anything") == []


def test_not_a_pdf_is_400(client):
    res = client.post("/materials", files={"file": ("x.pdf", b"not a pdf", "application/pdf")})
    assert res.status_code == 400


def test_without_token_is_401(client):
    upload(client, "cnn.pdf", make_pdf(["text"]))
    del client.headers["Authorization"]
    assert client.get("/materials").status_code == 401
    assert upload(client, "b.pdf", make_pdf(["text"])).status_code == 401
    assert client.get("/materials/search", params={"q": "text"}).status_code == 401
    assert client.delete("/materials/1").status_code == 401


# task20: 올리는 동안 진행(GET /materials/progress)
def test_progress_is_idle_before_any_upload(client):
    res = client.get("/materials/progress")
    assert res.status_code == 200
    assert res.json() == {"state": "idle"}


def test_progress_without_token_is_401(client):
    del client.headers["Authorization"]
    assert client.get("/materials/progress").status_code == 401


def test_progress_counts_saved_pages_per_batch(client, monkeypatch):
    seen = []

    def recording_embed(texts):
        # 묶음을 임베딩하기 직전의 진행을 기록한다.
        seen.append(dict(materials.progress(1)))
        return fake_embed(texts)

    monkeypatch.setattr(materials, "embed", recording_embed)
    texts = [f"page {i} text" for i in range(1, 21)]  # 20쪽 → 8·8·4
    res = upload(client, "big.pdf", make_pdf(texts))
    assert res.status_code == 200
    assert res.json()["pages_saved"] == 20
    assert [p["pages_done"] for p in seen] == [0, 8, 16]
    assert all(p["state"] == "saving" and p["pages_total"] == 20 and p["file_name"] == "big.pdf" for p in seen)
    assert client.get("/materials/progress").json() == {
        "state": "done", "file_name": "big.pdf", "pages_done": 20, "pages_total": 20,
    }
    # 묶음으로 나눠도 저장 결과는 같다.
    assert {r["page"] for r in search(client, "text", k=30)} == set(range(1, 21))


def test_progress_total_excludes_blank_pages(client):
    upload(client, "scan.pdf", make_pdf(["first page", "", "third page"]))
    assert client.get("/materials/progress").json() == {
        "state": "done", "file_name": "scan.pdf", "pages_done": 2, "pages_total": 2,
    }


def test_progress_is_readable_while_upload_runs(client, monkeypatch):
    import threading

    started, release = threading.Event(), threading.Event()

    def slow_embed(texts):
        started.set()
        assert release.wait(5)
        return fake_embed(texts)

    monkeypatch.setattr(materials, "embed", slow_embed)
    result = {}
    worker = threading.Thread(target=lambda: result.update(res=upload(client, "slow.pdf", make_pdf(["a", "b"]))))
    worker.start()
    assert started.wait(5)
    mid = client.get("/materials/progress").json()
    release.set()
    worker.join(5)
    assert mid == {"state": "saving", "file_name": "slow.pdf", "pages_done": 0, "pages_total": 2}
    assert result["res"].status_code == 200


def test_progress_failed_and_record_rolled_back(client, monkeypatch):
    calls = []

    def failing_embed(texts):
        calls.append(len(texts))
        if len(calls) == 2:
            raise RuntimeError("embed failed")
        return fake_embed(texts)

    monkeypatch.setattr(materials, "embed", failing_embed)
    client_no_raise = TestClient(app, raise_server_exceptions=False)
    client_no_raise.headers.update(client.headers)
    res = upload(client_no_raise, "bad.pdf", make_pdf([f"p{i}" for i in range(10)]))
    assert res.status_code == 500
    progress = client.get("/materials/progress").json()
    assert progress["state"] == "failed"
    assert progress["file_name"] == "bad.pdf"
    assert client.get("/materials").json() == []
    assert search(client, "p1 p2 p3", k=10) == []  # 먼저 저장한 묶음도 지워진다


def test_not_a_pdf_sets_progress_failed(client):
    client.post("/materials", files={"file": ("x.pdf", b"not a pdf", "application/pdf")})
    assert client.get("/materials/progress").json()["state"] == "failed"
