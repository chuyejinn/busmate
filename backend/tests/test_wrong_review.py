"""task19 오답 노트 시트·다시 풀기(FR-018, SPEC 8.2): 해설·내가 틀린 문제·교재 쪽, 지금 다시 풀기, 한 번에 다시 풀기."""

import pytest

from app import db, tts
from test_answers import OX, TWO, answer, insert_plan, quiz_item
from test_audio import seg
from test_materials import make_pdf, upload
from test_plans import client  # noqa: F401  (fixture)


@pytest.fixture
def wrong(client):  # noqa: F811
    """교재 1개, 퀴즈 2문제를 모두 틀린 상태. (client, plan_id, 오답 개념 id들)"""
    upload(client, "cnn.pdf", make_pdf(["convolution kernel size", "pooling layer weights", "batch norm"]))
    segments = [seg("listen", "풀링층", "글", 5, tts.save(b"ID3")), seg("quiz", "퀴즈", "퀴즈", 3), seg("summary", "정리", "정리", 2)]
    plan_id = insert_plan(segments, [quiz_item("풀링층 가중치", OX), quiz_item("맥스 풀링", TWO, source=("cnn.pdf 2–3쪽",))])
    answer(client, plan_id, 0, "ear", "O")
    answer(client, plan_id, 1, "eye", 2)
    ids = {c["concept"]: c["id"] for c in client.get("/wrong-concepts").json()}
    return client, plan_id, ids


def retry(c, concept_id, mode, value):
    return c.post(f"/wrong-concepts/{concept_id}/answers", json={"mode": mode, "answer": value, "input": "tap"})


def test_sheet_detail_has_explanation_my_wrong_answer_and_pages(wrong):
    c, _, ids = wrong
    got = c.get(f"/wrong-concepts/{ids['풀링층 가중치']}").json()
    assert got["concept"] == "풀링층 가중치" and got["correct_streak"] == 0
    assert got["item"]["explanation"] == OX["explanation"]  # 해설 다시 듣기
    assert got["wrong"] == {"mode": "ear", "question": OX["ear"]["question"], "my_answer": "O", "answer": "X"}  # 내가 틀린 문제
    assert [(p["file_name"], p["page"]) for p in got["pages"]] == [("cnn.pdf", 2)] and "pooling" in got["pages"][0]["text"]
    eye = c.get(f"/wrong-concepts/{ids['맥스 풀링']}").json()
    assert eye["wrong"] == {"mode": "eye", "question": TWO["eye"]["question"], "my_answer": "입력 크기", "answer": "커널 값"}
    assert [p["page"] for p in eye["pages"]] == [2, 3]  # 이어진 쪽
    assert c.get("/wrong-concepts/999").status_code == 404


def test_retry_right_adds_streak_and_twice_removes(wrong):
    c, _, ids = wrong
    cid = ids["풀링층 가중치"]
    got = retry(c, cid, "ear", "X").json()
    assert got["correct"] is True and got["correct_streak"] == 1 and got["explanation"] == OX["explanation"]
    assert retry(c, cid, "eye", 0).json()["correct_streak"] == 2  # 눈 모드로도 다시 풀 수 있다
    assert "풀링층 가중치" not in [w["concept"] for w in c.get("/wrong-concepts").json()]
    assert retry(c, cid, "ear", "X").status_code == 404  # 빠진 개념


def test_retry_wrong_resets_streak(wrong):
    c, _, ids = wrong
    cid = ids["풀링층 가중치"]
    retry(c, cid, "ear", "X")
    got = retry(c, cid, "ear", "O").json()
    assert got["correct"] is False and got["correct_streak"] == 0 and got["answer"] == "X"
    assert retry(c, cid, "ear", None).json()["skipped"] is True  # 건너뜀은 오답이 아니다
    assert retry(c, cid, "ear", 3).status_code == 422


def test_retry_answers_do_not_change_the_plan_accuracy(wrong):
    c, plan_id, ids = wrong
    retry(c, ids["풀링층 가중치"], "ear", "X")
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM answers WHERE plan_id = ?", (plan_id,)).fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM answers WHERE plan_id = 0").fetchone()[0] == 1


def test_review_all_lists_items_with_estimated_minutes(wrong):
    c, _, ids = wrong
    got = c.get("/wrong-concepts/review").json()
    assert got["count"] == 2 and got["minutes"] == 1
    assert {i["id"] for i in got["items"]} == set(ids.values())
    assert all({"ear", "eye", "explanation"} <= set(i["item"]) for i in got["items"])
    for cid in ids.values():
        retry(c, cid, "eye", 0)
        retry(c, cid, "eye", 0)
    assert c.get("/wrong-concepts/review").json() == {"count": 0, "minutes": 0, "items": []}


def test_concept_without_its_question_is_skipped_in_review(client):  # noqa: F811
    with db.connect() as conn:
        cid = conn.execute("INSERT INTO wrong_concepts (user_id, concept) VALUES (1, '문제 없는 개념')").lastrowid
    assert client.get("/wrong-concepts/review").json()["count"] == 0
    assert client.get(f"/wrong-concepts/{cid}").json()["item"] is None
    assert retry(client, cid, "ear", "O").status_code == 404
