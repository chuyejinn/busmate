"""교재 PDF: 쪽 추출(PyMuPDF), 임베딩(bge-m3), Chroma 저장·검색 (FR-001, SPEC 2.2)."""

import os
import re
from functools import lru_cache
from pathlib import Path

import chromadb
import pymupdf

from app.constants import OPENAI_EMBED_MODEL

# 로컬은 저장소의 data/chroma, Railway는 볼륨 경로를 CHROMA_PATH로 준다.
CHROMA_PATH = Path(os.getenv("CHROMA_PATH") or Path(__file__).resolve().parents[2] / "data" / "chroma")
EMBED_MODEL = "BAAI/bge-m3"
# 파워포인트 PDF 내보내기가 쪽마다 붙이는 자동 목차 제목(PRD 9.4 G4 보완).
AUTO_TITLE = re.compile(r"(슬라이드|slide)?\s*\d+", re.IGNORECASE)
BATCH = 8  # 진행을 알리려고 쪽을 이만큼씩 임베딩·저장한다(task20, DEC-085)
# 올리는 중인 교재의 진행, 사용자별 1개(메모리만): {state, file_name, pages_done, pages_total}
_progress: dict[int, dict] = {}


def progress(user_id: int) -> dict:
    return _progress.get(user_id, {"state": "idle"})


def start(user_id: int, file_name: str, kind: str = "pdf") -> None:
    """kind: pdf(올리는 요청이 끝날 때까지) 또는 notion(뒤에서 돌아 화면을 나갔다 와도 이어 본다)."""
    extra = {} if kind == "pdf" else {"kind": kind}
    _progress[user_id] = {"state": "reading", "file_name": file_name, "pages_done": 0, "pages_total": 0, **extra}


def finish(user_id: int, state: str, **more) -> None:
    """done 또는 failed. 쪽 수는 그대로 둔다. more: 뒤에서 도는 가져오기(노션)의 결과(DEC-099)."""
    _progress[user_id] = {**_progress[user_id], "state": state, **more}


def busy(user_id: int) -> bool:
    return progress(user_id)["state"] in ("reading", "saving")


def reading(user_id: int, blocks: int) -> None:
    """노션에서 읽은 블록 수(진행 표시)."""
    _progress[user_id]["blocks"] = blocks


@lru_cache
def _model():
    from sentence_transformers import SentenceTransformer  # 무거워서 처음 쓸 때 불러온다

    return SentenceTransformer(EMBED_MODEL)


def provider() -> str:
    """임베딩을 어디서 만드는가(DEC-097). 기본 local(bge-m3, 메모리 2GB 이상), openai면 OpenAI API(서버가 가벼움)."""
    return "openai" if os.getenv("EMBED_PROVIDER", "").strip().lower() == "openai" else "local"


def embed(texts: list[str]) -> list[list[float]]:
    if provider() == "openai":
        import openai

        res = openai.OpenAI(max_retries=2, timeout=60.0).embeddings.create(model=OPENAI_EMBED_MODEL, input=texts)
        return [d.embedding for d in sorted(res.data, key=lambda d: d.index)]
    return _model().encode(texts, normalize_embeddings=True).tolist()


@lru_cache
def _collection(path: str, name: str = "materials"):
    client = chromadb.PersistentClient(path=path, settings=chromadb.Settings(anonymized_telemetry=False))
    return client.get_or_create_collection(name, embedding_function=None, configuration={"hnsw": {"space": "cosine"}})


def collection():
    # 두 방식은 벡터 길이가 달라 섞을 수 없다. 방식마다 다른 컬렉션을 쓴다
    return _collection(str(CHROMA_PATH), "materials_openai" if provider() == "openai" else "materials")


def read_pages(data: bytes, file_name: str) -> tuple[int, list[str], list[tuple[int, str, str]]]:
    """(전체 쪽 수, 단원 목록, [(쪽, 단원, 글)]). 글자가 공백뿐인 쪽은 빼고, PDF가 아니면 ValueError."""
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except pymupdf.FileDataError as e:
        raise ValueError("not a pdf") from e
    with doc:
        # 단원 = 목차 1단계 제목. 목차가 없거나 첫 제목 앞의 쪽은 파일명 단원(PRD 9.4 G4).
        starts = sorted((page, title) for level, title, page in doc.get_toc() if level == 1 and page >= 1)
        # 1단계 제목이 모두 '슬라이드 N'·'Slide N'·숫자면 목차가 없는 것으로 본다.
        if all(AUTO_TITLE.fullmatch(title.strip()) for _, title in starts):
            starts = []
        units, pages = [], []
        for no in range(1, doc.page_count + 1):
            unit = next((title for page, title in reversed(starts) if page <= no), file_name)
            if unit not in units:
                units.append(unit)
            text = doc[no - 1].get_text().strip()
            if text:
                pages.append((no, unit, text))
        return doc.page_count, units, pages


def add(user_id: int, material_id: int, file_name: str, pages: list[tuple[int, str, str]]) -> None:
    kind = {k: v for k, v in _progress.get(user_id, {}).items() if k == "kind"}
    state = {"state": "saving", "file_name": file_name, "pages_done": 0, "pages_total": len(pages), **kind}
    _progress[user_id] = state
    try:
        for i in range(0, len(pages), BATCH):
            batch = pages[i : i + BATCH]
            collection().add(
                ids=[f"{material_id}:{no}" for no, _, _ in batch],
                embeddings=embed([text for _, _, text in batch]),
                documents=[text for _, _, text in batch],
                metadatas=[
                    {"user_id": user_id, "material_id": material_id, "file_name": file_name, "page": no, "unit": unit}
                    for no, unit, _ in batch
                ],
            )
            state["pages_done"] += len(batch)
    except Exception:
        remove(material_id)  # 묶음으로 나눠 저장하므로, 실패하면 이미 저장한 묶음을 지워 한 번에 저장할 때와 같게 둔다
        raise


def remove(material_id: int) -> None:
    collection().delete(where={"material_id": material_id})


def search(user_id: int, query: str, k: int) -> list[dict]:
    col = collection()
    n = min(k, col.count())
    if n == 0:
        return []
    found = col.query(query_embeddings=embed([query]), n_results=n, where={"user_id": user_id})
    return [
        {"file_name": meta["file_name"], "page": meta["page"], "unit": meta["unit"], "text": text}
        for meta, text in zip(found["metadatas"][0], found["documents"][0])
    ]
