"""교재 임베딩 방식 스위치(DEC-097): 기본은 서버 안 bge-m3, EMBED_PROVIDER=openai면 OpenAI API."""

from types import SimpleNamespace

from app import materials
from app.constants import OPENAI_EMBED_MODEL


def test_default_is_local(monkeypatch):
    monkeypatch.delenv("EMBED_PROVIDER", raising=False)
    assert materials.provider() == "local"
    monkeypatch.setenv("EMBED_PROVIDER", "OpenAI ")
    assert materials.provider() == "openai"


def test_openai_embed_keeps_input_order_and_uses_own_collection(monkeypatch, tmp_path):
    import openai

    seen = {}

    class Fake:
        def __init__(self, **kwargs):
            self.embeddings = self

        def create(self, model, input):
            seen.update(model=model, input=input)
            # 순서를 뒤집어 돌려줘도 index로 다시 맞춘다
            return SimpleNamespace(data=[SimpleNamespace(index=i, embedding=[float(i)]) for i in reversed(range(len(input)))])

    monkeypatch.setenv("EMBED_PROVIDER", "openai")
    monkeypatch.setattr(openai, "OpenAI", Fake)
    assert materials.embed(["가", "나"]) == [[0.0], [1.0]]
    assert seen == {"model": OPENAI_EMBED_MODEL, "input": ["가", "나"]}
    monkeypatch.setattr(materials, "CHROMA_PATH", tmp_path)
    assert materials.collection().name == "materials_openai"
    monkeypatch.delenv("EMBED_PROVIDER")
    assert materials.collection().name == "materials"
