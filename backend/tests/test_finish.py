"""task7 정리 카드: POST /plans/{id}/finish, GET /plans/{id}의 summary(FR-005, SPEC 7, 9)."""

import json
import re

import pytest

from app import db, llm, tts
from test_answers import OX, TWO, answer, insert_plan, quiz_item
from test_audio import seg
from test_plans import client  # noqa: F401  (fixture)


def segments():
    return [
        seg("listen", "풀링층", "풀링은 크기를 줄여요.", 5, tts.save(b"ID3"), source_pages=("cnn.pdf 40쪽",)),
        seg("quiz", "퀴즈", "q", 3),
        seg("listen", "스트라이드", "스트라이드가 크면 출력이 작아져요.", 4, source_pages=("cnn.pdf 21–22쪽",)),
        seg("listen", "맥스 풀링", "맥스 풀링은 가중치가 없어요.", 6, source_pages=("cnn.pdf 42쪽",)),
        seg("summary", "정리", "정리해요", 2, source_pages=("교재에 없음",)),
    ]


@pytest.fixture
def plan_id(client):  # noqa: F811
    return insert_plan(segments(), [quiz_item("풀링층 가중치", OX), quiz_item("맥스 풀링", TWO)])


def fake_learned(items, log=None):
    """정리 카드 '배운 3가지' LLM 호출을 가짜로. segment는 받은 구간 목록의 번호(1부터)."""

    def generate(system, prompt, schema=None):
        if log is not None:
            log.append(prompt)
        return {"learned": [{"text": t, "segment": n} for t, n in items]}, "claude"

    return generate


THREE = [("풀링은 크기를 줄이고 중요한 값만 남겨요", 1), ("스트라이드가 크면 출력이 작아져요", 2), ("맥스 풀링은 가중치가 없어요", 3)]


def finish(client, plan_id, body=None):  # noqa: F811
    return client.post(f"/plans/{plan_id}/finish", json=body if body is not None else {})


def test_finish_needs_login_and_404(client, plan_id):  # noqa: F811
    assert finish(client, plan_id + 1).status_code == 404
    del client.headers["Authorization"]
    assert finish(client, plan_id).status_code == 401


def test_card_has_learned_three_each_with_source_pages(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned(THREE))
    res = finish(client, plan_id)
    assert res.status_code == 200
    card = res.json()
    assert [item["text"] for item in card["learned"]] == [t for t, _ in THREE]
    # 출처는 LLM이 쓰지 않고, 고른 구간의 출처를 그대로 붙인다
    assert [item["source_pages"] for item in card["learned"]] == [["cnn.pdf 40쪽"], ["cnn.pdf 21–22쪽"], ["cnn.pdf 42쪽"]]


def test_learned_uses_only_studied_listen_segments(client, plan_id, monkeypatch):  # noqa: F811
    log = []
    monkeypatch.setattr(llm, "generate", fake_learned(THREE[:2], log))
    card = finish(client, plan_id, {"segment_index": 3}).json()  # 0~2번 구간까지 끝냄
    assert "스트라이드" in log[0] and "맥스 풀링은 가중치" not in log[0]
    assert len(card["learned"]) == 2


def test_learned_bad_segment_number_falls_back_to_titles(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned([("지어낸 내용", 9)]))
    card = finish(client, plan_id).json()
    assert card["learned"] == [
        {"text": "풀링층", "source_pages": ["cnn.pdf 40쪽"]},
        {"text": "스트라이드", "source_pages": ["cnn.pdf 21–22쪽"]},
        {"text": "맥스 풀링", "source_pages": ["cnn.pdf 42쪽"]},
    ]


def test_learned_llm_failure_falls_back_to_titles(client, plan_id, monkeypatch):  # noqa: F811
    def down(system, prompt, schema=None):
        raise llm.LLMUnavailable("down")

    monkeypatch.setattr(llm, "generate", down)
    res = finish(client, plan_id)
    assert res.status_code == 200
    assert [item["text"] for item in res.json()["learned"]] == ["풀링층", "스트라이드", "맥스 풀링"]


def test_nothing_studied_has_no_learned_and_no_llm_call(client, plan_id, monkeypatch):  # noqa: F811
    def never(system, prompt, schema=None):
        raise AssertionError("들은 구간이 없으면 부르지 않아요")

    monkeypatch.setattr(llm, "generate", never)
    card = finish(client, plan_id, {"segment_index": 0}).json()
    assert card["learned"] == [] and card["studied_minutes"] == 0


def test_studied_minutes_accuracy_and_time(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned(THREE))
    answer(client, plan_id, 0, "ear", "O")  # 틀림
    answer(client, plan_id, 1, "ear", "O")  # 맞힘
    answer(client, plan_id, 1, "eye", None)  # 건너뜀은 정답률에서 뺀다
    card = finish(client, plan_id, {"segment_index": 2}).json()
    assert card["studied_minutes"] == 8  # 0·1번 구간(5 + 3분)
    assert (card["correct"], card["answered"]) == (1, 2)
    assert card["arrive_stop"] is None  # 노선이 없으면 시각만
    assert re.fullmatch(r"\d\d:\d\d", card["arrive_time"])
    assert card["missions"]["total"] >= 1 and card["streak"] == 1  # 미션(task17)·연속 기록(task15)


def test_whole_plan_when_no_segment_index(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned(THREE))
    assert finish(client, plan_id).json()["studied_minutes"] == 20


def test_tomorrow_lists_wrong_concepts(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned(THREE))
    answer(client, plan_id, 0, "ear", "O")
    answer(client, plan_id, 1, "ear", "X")
    card = finish(client, plan_id).json()
    assert card["tomorrow"] == {"concepts": ["맥스 풀링", "풀링층 가중치"]}


def test_tomorrow_empty_without_wrong(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned(THREE))
    assert finish(client, plan_id).json()["tomorrow"] == {"concepts": []}


def test_summary_reopens_with_get_plan_and_finish_is_saved(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned(THREE))
    card = finish(client, plan_id).json()
    assert client.get(f"/plans/{plan_id}").json()["summary"] == card
    with db.connect() as conn:
        finished_at, summary = conn.execute("SELECT finished_at, summary FROM plans WHERE id = ?", (plan_id,)).fetchone()
    assert finished_at and json.loads(summary) == card


def test_finish_twice_returns_same_card_without_new_llm_call(client, plan_id, monkeypatch):  # noqa: F811
    log = []
    monkeypatch.setattr(llm, "generate", fake_learned(THREE, log))
    first = finish(client, plan_id).json()
    assert finish(client, plan_id, {"segment_index": 0}).json() == first
    assert len(log) == 1


def test_unfinished_plan_has_no_summary(client, plan_id):  # noqa: F811
    assert "summary" not in client.get(f"/plans/{plan_id}").json()


def test_card_feeds_next_fallback_plan_format(client, plan_id, monkeypatch):  # noqa: F811
    """LLM이 모두 실패할 때 대체 계획이 읽는 형식(learned[].text·source_pages, DEC-008)."""
    monkeypatch.setattr(llm, "generate", fake_learned(THREE))
    finish(client, plan_id)
    with db.connect() as conn:
        learned = json.loads(conn.execute("SELECT summary FROM plans WHERE id = ?", (plan_id,)).fetchone()[0])["learned"]
    assert all(isinstance(i["text"], str) and isinstance(i["source_pages"], list) for i in learned)


@pytest.mark.parametrize("value", [-1, 6, "2", 1.5])
def test_bad_segment_index_is_422(client, plan_id, value):  # noqa: F811
    assert finish(client, plan_id, {"segment_index": value}).status_code == 422


# DEC-076(DEC-073 보완): "오늘은 여기까지"는 지금 구간에서 들은 초(played_sec)도 보낸다
def test_played_sec_adds_minutes_rounded_and_at_least_one(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned(THREE))
    cases = {0: 0, 1: 1, 29: 1, 59: 1, 60: 1, 89: 1, 90: 2, 150: 3}  # 1초라도 들었으면 최소 1분, 그 위는 반올림
    for sec, minutes in cases.items():
        pid = insert_plan(segments(), [])
        card = finish(client, pid, {"segment_index": 0, "played_sec": sec}).json()
        assert card["studied_minutes"] == minutes, sec


def test_played_sec_on_top_of_finished_segments(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned(THREE[:2]))
    card = finish(client, plan_id, {"segment_index": 2, "played_sec": 120}).json()
    assert card["studied_minutes"] == 5 + 3 + 2


def test_current_listen_segment_counts_as_learned_from_60_sec(client, plan_id, monkeypatch):  # noqa: F811
    def never(system, prompt, schema=None):
        raise AssertionError("들은 구간이 없으면 부르지 않아요")

    monkeypatch.setattr(llm, "generate", never)
    card = finish(client, plan_id, {"segment_index": 0, "played_sec": 59}).json()
    assert card["learned"] == []  # 59초는 아직 배운 것으로 치지 않는다

    log = []
    monkeypatch.setattr(llm, "generate", fake_learned([("풀링은 크기를 줄여요", 1)], log))
    pid = insert_plan(segments(), [])
    card = finish(client, pid, {"segment_index": 0, "played_sec": 60}).json()
    assert card["learned"] == [{"text": "풀링은 크기를 줄여요", "source_pages": ["cnn.pdf 40쪽"]}]
    assert "풀링은 크기를 줄여요." in log[0] and "스트라이드" not in log[0]


def test_current_quiz_segment_is_not_learned(client, plan_id, monkeypatch):  # noqa: F811
    log = []
    monkeypatch.setattr(llm, "generate", fake_learned([("풀링은 크기를 줄여요", 1)], log))
    card = finish(client, plan_id, {"segment_index": 1, "played_sec": 120}).json()  # 지금 구간이 퀴즈
    assert len(card["learned"]) == 1 and "제목: 퀴즈" not in log[0]
    assert card["studied_minutes"] == 5 + 2


def test_played_sec_ignored_without_current_segment(client, plan_id, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", fake_learned(THREE))
    assert finish(client, plan_id, {"played_sec": 120}).json()["studied_minutes"] == 20  # 끝까지 함
    pid = insert_plan(segments(), [])
    assert finish(client, pid, {"segment_index": 5, "played_sec": 120}).json()["studied_minutes"] == 20


@pytest.mark.parametrize("value", [-1, "30", 1.5, None])
def test_bad_played_sec_is_422(client, plan_id, value):  # noqa: F811
    assert finish(client, plan_id, {"segment_index": 0, "played_sec": value}).status_code == 422
