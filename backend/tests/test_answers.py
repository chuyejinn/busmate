"""task6 퀴즈: POST /plans/{id}/answers 채점·기록, 퀴즈 구간 묶음(quiz_ids), 퀴즈 mp3 뒤에서 만들기(SPEC 4.3, 6, 9)."""

import json

import pytest

from app import db, llm, plans, tools, tts
from app.constants import FILL_TRIES
from test_audio import material, seg, wait_filled  # noqa: F401  (fixture)
from test_plans import client  # noqa: F401  (fixture)

OX = {
    "ear": {"type": "ox", "question": "풀링층에는 학습하는 가중치가 있다", "choices": [], "answer": "X"},
    "eye": {"question": "2×2 맥스 풀링을 하면 특징 맵 크기는?", "choices": ["가로·세로가 반으로", "그대로 유지", "두 배로 커짐", "채널 수가 반으로"], "answer": 0},
    "explanation": "풀링은 고르기만 해서 가중치가 없어요.",
}
TWO = {
    "ear": {"type": "two", "question": "가장 큰 값을 고르는 풀링은?", "choices": ["맥스 풀링", "평균 풀링"], "answer": "맥스 풀링"},
    "eye": {"question": "합성곱층이 학습하는 것은?", "choices": ["커널 값", "풀링 크기", "입력 크기", "채널 순서"], "answer": 0},
    "explanation": "맥스 풀링은 가장 큰 값을 골라요.",
}


def quiz_item(concept, made, source=("cnn.pdf 2쪽",)):
    # 계획을 만들 때 쓰는 함수 그대로 저장 모양을 만든다(COMPOUND Task4 list_units)
    return plans.Run._quiz_item({"concept": concept, "source_pages": list(source)}, made)


def insert_plan(segments, quiz):
    plan = {
        "mode": "morning",
        "condition": "normal",
        "minutes": 30,
        "reason": "새 개념을 먼저 들어요",
        "listen_minutes": sum(s["minutes"] for s in segments if s["kind"] == "listen"),
        "quiz_count": len(quiz),
        "segments": segments,
        "quiz": quiz,
    }
    with db.connect() as conn:
        return conn.execute(
            "INSERT INTO plans (user_id, minutes, condition, plan) VALUES (1, 30, 'normal', ?)",
            (json.dumps(plan, ensure_ascii=False),),
        ).lastrowid


@pytest.fixture
def quiz_plan(client):  # noqa: F811
    segments = [seg("listen", "풀링층", "글", 5, tts.save(b"ID3")), seg("quiz", "퀴즈", "퀴즈", 3), seg("summary", "정리", "정리", 2)]
    return insert_plan(segments, [quiz_item("풀링층 가중치", OX), quiz_item("맥스 풀링", TWO)])


def answer(client, plan_id, quiz_id, mode, value, input_="tap"):  # noqa: F811
    return client.post(f"/plans/{plan_id}/answers", json={"quiz_id": quiz_id, "mode": mode, "answer": value, "input": input_})


def recorded(plan_id):
    with db.connect() as conn:
        return conn.execute(
            "SELECT quiz_id, concept, mode, answer, correct, input FROM answers WHERE plan_id = ? ORDER BY id", (plan_id,)
        ).fetchall()


def wrong_names():
    return [c["concept"] for c in tools.get_wrong_concepts(1, 10)]


# --- 채점·기록 ---


def test_answers_need_login(client, quiz_plan):  # noqa: F811
    del client.headers["Authorization"]
    assert answer(client, quiz_plan, 0, "ear", "X").status_code == 401


def test_ox_correct_is_recorded_and_not_wrong(client, quiz_plan):  # noqa: F811
    res = answer(client, quiz_plan, 0, "ear", "X")
    assert res.status_code == 200
    assert res.json() == {"quiz_id": 0, "correct": True, "skipped": False, "answer": "X"}
    assert recorded(quiz_plan) == [(0, "풀링층 가중치", "ear", "X", 1, "tap")]
    assert wrong_names() == []


def test_ox_wrong_saves_wrong_concept(client, quiz_plan):  # noqa: F811
    res = answer(client, quiz_plan, 0, "ear", "O")
    assert res.json()["correct"] is False and res.json()["answer"] == "X"
    assert wrong_names() == ["풀링층 가중치"]
    assert tools.get_wrong_concepts(1, 10)[0]["source_pages"] == ["cnn.pdf 2쪽"]


def test_two_choice_first_is_o_second_is_x(client, quiz_plan):  # noqa: F811
    # 2지선다는 1번 = O 자리, 2번 = X 자리(SPEC 6.1). 정답 '맥스 풀링'은 1번
    right = answer(client, quiz_plan, 1, "ear", "O").json()
    assert right["correct"] is True and right["answer"] == "O"
    assert answer(client, quiz_plan, 1, "ear", "X").json()["correct"] is False


def test_eye_four_choices_by_index(client, quiz_plan):  # noqa: F811
    assert answer(client, quiz_plan, 0, "eye", 0).json() == {"quiz_id": 0, "correct": True, "skipped": False, "answer": 0}
    assert answer(client, quiz_plan, 0, "eye", 3).json()["correct"] is False
    assert recorded(quiz_plan)[-1] == (0, "풀링층 가중치", "eye", "3", 0, "tap")


def test_null_answer_is_skip_not_wrong(client, quiz_plan):  # noqa: F811
    res = answer(client, quiz_plan, 0, "ear", None)
    assert res.json() == {"quiz_id": 0, "correct": None, "skipped": True, "answer": "X"}
    assert recorded(quiz_plan) == [(0, "풀링층 가중치", "ear", None, None, "tap")]
    assert wrong_names() == []  # 건너뜀은 오답 노트에 넣지 않는다(DEC-025)


def test_plan_lists_unanswered_quiz_for_retry(client, quiz_plan):  # noqa: F811
    # 건너뛴 문제는 안 푼 것으로 남고, 답하면 빠진다(DEC-101)
    answer(client, quiz_plan, 0, "ear", None)
    assert client.get(f"/plans/{quiz_plan}").json()["unanswered"] == [0, 1]
    answer(client, quiz_plan, 0, "ear", "O")
    assert client.get(f"/plans/{quiz_plan}").json()["unanswered"] == [1]


@pytest.mark.parametrize("input_", ["lock_screen", "earbud", "tap", "shortcut", "voice"])
def test_input_method_is_stored(client, quiz_plan, input_):  # noqa: F811
    assert answer(client, quiz_plan, 0, "ear", "X", input_).status_code == 200
    assert recorded(quiz_plan)[0][5] == input_


def test_same_concept_wrong_twice_is_one_wrong_entry(client, quiz_plan):  # noqa: F811
    answer(client, quiz_plan, 0, "ear", "O")
    answer(client, quiz_plan, 0, "eye", 2)
    assert wrong_names() == ["풀링층 가중치"]


@pytest.mark.parametrize(
    "mode, value",
    [("ear", 0), ("ear", "1"), ("ear", "맥스 풀링"), ("eye", "O"), ("eye", 4), ("eye", -1), ("eye", True), ("both", "O")],
)
def test_bad_answer_format_is_422(client, quiz_plan, mode, value):  # noqa: F811
    assert answer(client, quiz_plan, 0, mode, value).status_code == 422
    assert recorded(quiz_plan) == []


def test_bad_input_method_is_422(client, quiz_plan):  # noqa: F811
    assert answer(client, quiz_plan, 0, "ear", "X", "mouse").status_code == 422


def test_unknown_quiz_or_plan_is_404(client, quiz_plan):  # noqa: F811
    assert answer(client, quiz_plan, 2, "ear", "X").status_code == 404
    assert answer(client, quiz_plan, -1, "ear", "X").status_code == 404
    assert answer(client, quiz_plan + 1, 0, "ear", "X").status_code == 404


# --- 퀴즈 구간마다 낼 문제(quiz_ids) ---


def test_quiz_segments_split_quiz_in_order(client):  # noqa: F811
    segments = [
        seg("listen", "a", "a", 4, tts.save(b"ID3")),
        seg("quiz", "퀴즈", "q", 3),
        seg("listen", "b", "b", 4, tts.save(b"ID3")),
        seg("quiz", "퀴즈", "q", 3),
        seg("summary", "정리", "s", 2, tts.save(b"ID3")),
    ]
    plan_id = insert_plan(segments, [quiz_item(f"개념{i}", OX) for i in range(5)])
    got = client.get(f"/plans/{plan_id}").json()["segments"]
    assert [s.get("quiz_ids") for s in got] == [None, [0, 1], None, [2, 3, 4], None]


# --- 퀴즈 mp3: 나머지 구간과 같은 흐름으로 순서대로 만든다(DEC-059) ---


def test_quiz_audio_is_made_in_order_after_earlier_segments(material, monkeypatch):  # noqa: F811
    monkeypatch.setattr(llm, "generate", lambda system, prompt, schema=None: ("이어지는 글이에요.", "claude"))
    order = []
    monkeypatch.setattr(tts, "synthesize", lambda text, voice: order.append(text) or b"ID3quiz")
    segments = [
        seg("listen", "풀링층", "첫 글", 4, tts.save(b"ID3")),
        seg("listen", "풀링층", "요지", 4),
        seg("quiz", "퀴즈", "q", 3),
        seg("summary", "정리", "s", 2),
    ]
    plan_id = insert_plan(segments, [quiz_item("풀링층 가중치", OX), quiz_item("맥스 풀링", TWO)])
    material.get(f"/plans/{plan_id}")
    plan = wait_filled(plan_id)
    for q in plan["quiz"]:
        assert q["ear"]["audio_id"] and q["eye"]["audio_id"] and q["explanation_audio_id"]
    assert material.get(f"/audio/{plan['quiz'][0]['ear']['audio_id']}").content == b"ID3quiz"
    # 앞 듣기 구간 → 퀴즈(문제마다 귀·눈·해설) → 정리 순서
    assert order == [
        "이어지는 글이에요.",
        "풀링층에는 학습하는 가중치가 있다",
        "2×2 맥스 풀링을 하면 특징 맵 크기는? 1번, 가로·세로가 반으로. 2번, 그대로 유지. 3번, 두 배로 커짐. 4번, 채널 수가 반으로.",
        "풀링은 고르기만 해서 가중치가 없어요.",
        "가장 큰 값을 고르는 풀링은? 1번, 맥스 풀링. 2번, 평균 풀링.",
        "합성곱층이 학습하는 것은? 1번, 커널 값. 2번, 풀링 크기. 3번, 입력 크기. 4번, 채널 순서.",
        "맥스 풀링은 가장 큰 값을 골라요.",
        "이어지는 글이에요.",
    ]


def test_quiz_audio_failure_is_retried_a_few_times_only(material, monkeypatch):  # noqa: F811
    calls = []

    def synthesize(text, voice):
        calls.append(text)
        raise RuntimeError("tts down")

    monkeypatch.setattr(tts, "synthesize", synthesize)
    segments = [seg("listen", "풀링층", "첫 글", 4, tts.save(b"ID3")), seg("quiz", "퀴즈", "q", 3)]
    plan_id = insert_plan(segments, [quiz_item("풀링층 가중치", OX)])
    material.get(f"/plans/{plan_id}")
    plan = wait_filled(plan_id)
    # 받지 못한 문제·해설은 앱이 speechSynthesis로 읽는다(SPEC 5.4)
    assert plan["quiz"][0]["ear"]["audio_id"] is None and plan["quiz"][0]["explanation_audio_id"] is None
    assert len(calls) == 3 * FILL_TRIES  # 귀·눈·해설을 FILL_TRIES번씩(DEC-100)
    material.get(f"/plans/{plan_id}")
    wait_filled(plan_id)
    assert len(calls) == 3 * FILL_TRIES  # 그 뒤에는 다시 부르지 않는다(비용)


def test_audio_is_not_cached_by_browser(client):  # noqa: F811
    # 로그아웃 뒤 브라우저 캐시로 재생되지 않게(task5 남은 지적)
    res = client.get(f"/audio/{tts.save(b'ID3')}")
    assert res.headers["cache-control"] == "no-store"
