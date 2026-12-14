"""task7 오답 노트: GET /wrong-concepts, 연속 맞힘 규칙, 다음 계획 첫 구간(FR-005, SPEC 7, 8.2, 9)."""

import re

from app import db, llm, tools
from test_answers import OX, TWO, answer, insert_plan, quiz_item, quiz_plan, wrong_names  # noqa: F401  (fixture)
from test_audio import seg
from test_plans import client, good_plan, with_material  # noqa: F401  (fixture)


def test_wrong_concepts_needs_login(client):  # noqa: F811
    del client.headers["Authorization"]
    assert client.get("/wrong-concepts").status_code == 401


def test_empty_list(client):  # noqa: F811
    res = client.get("/wrong-concepts")
    assert res.status_code == 200 and res.json() == []


def test_wrong_answer_shows_in_list_with_fields(client, quiz_plan):  # noqa: F811
    answer(client, quiz_plan, 0, "ear", "O")
    got = client.get("/wrong-concepts").json()
    assert len(got) == 1
    item = got[0]
    assert item["concept"] == "풀링층 가중치"
    assert item["source_pages"] == ["cnn.pdf 2쪽"]
    assert item["correct_streak"] == 0
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", item["wrong_at"])  # UTC ISO, 앱이 날짜로 바꾼다
    assert isinstance(item["id"], int)


def test_latest_wrong_first(client, quiz_plan):  # noqa: F811
    answer(client, quiz_plan, 0, "ear", "O")
    answer(client, quiz_plan, 1, "ear", "X")
    assert [c["concept"] for c in client.get("/wrong-concepts").json()] == ["맥스 풀링", "풀링층 가중치"]


def test_one_correct_stays_two_in_a_row_removed(client, quiz_plan):  # noqa: F811
    answer(client, quiz_plan, 0, "ear", "O")  # 틀림
    answer(client, quiz_plan, 0, "ear", "X")  # 맞힘 1번 → 남는다
    got = client.get("/wrong-concepts").json()
    assert [(c["concept"], c["correct_streak"]) for c in got] == [("풀링층 가중치", 1)]
    answer(client, quiz_plan, 0, "eye", 0)  # 두 번 연속 → 빠진다
    assert client.get("/wrong-concepts").json() == []
    assert wrong_names() == []  # 다음 계획 에이전트 도구에서도 빠진다


def test_wrong_between_corrects_resets_streak(client, quiz_plan):  # noqa: F811
    answer(client, quiz_plan, 0, "ear", "O")
    answer(client, quiz_plan, 0, "ear", "X")
    answer(client, quiz_plan, 0, "ear", "O")  # 다시 틀리면 0부터
    answer(client, quiz_plan, 0, "ear", "X")
    got = client.get("/wrong-concepts").json()
    assert [(c["concept"], c["correct_streak"]) for c in got] == [("풀링층 가중치", 1)]


def test_skip_does_not_change_streak(client, quiz_plan):  # noqa: F811
    answer(client, quiz_plan, 0, "ear", "O")
    answer(client, quiz_plan, 0, "ear", "X")
    answer(client, quiz_plan, 0, "ear", None)  # 건너뜀은 맞힘도 틀림도 아니다
    assert client.get("/wrong-concepts").json()[0]["correct_streak"] == 1
    answer(client, quiz_plan, 0, "ear", "X")
    assert client.get("/wrong-concepts").json() == []


def test_correct_without_wrong_entry_adds_nothing(client, quiz_plan):  # noqa: F811
    answer(client, quiz_plan, 0, "ear", "X")
    assert client.get("/wrong-concepts").json() == []


def test_removed_concept_wrong_again_comes_back(client, quiz_plan):  # noqa: F811
    for value in ("O", "X", "X", "O"):  # 틀림 → 두 번 맞혀 빠짐 → 다시 틀림
        answer(client, quiz_plan, 0, "ear", value)
    got = client.get("/wrong-concepts").json()
    assert [(c["concept"], c["correct_streak"]) for c in got] == [("풀링층 가중치", 0)]


def test_wrong_answer_goes_to_next_plan_first_segment(with_material, monkeypatch):  # noqa: F811
    """오답 API로 틀린 개념이 다음 계획의 get_wrong_concepts에 나오고, 첫 구간이 그 개념이어야 저장된다."""
    plan_id = insert_plan([seg("quiz", "퀴즈", "q", 3)], [quiz_item("풀링층 가중치", OX), quiz_item("맥스 풀링", TWO)])
    answer(with_material, plan_id, 0, "ear", "O")  # 틀림
    with_material.post(f"/plans/{plan_id}/finish", json={})
    log = []

    def run(system, prompt, execute):
        log.append(execute("get_wrong_concepts", {"limit": 5}))
        found = execute("search_materials", {"query": "pooling", "k": 3})["results"]
        log.append(execute("save_plan", {"plan": good_plan(found, first_title="새 단원")}))
        log.append(execute("save_plan", {"plan": good_plan(found, first_title="풀링층 가중치 다시 보기")}))

    monkeypatch.setattr(llm, "run_claude", run)
    events = with_material.post("/plans", json={"minutes": 70, "condition": "normal"}).text
    assert [c["concept"] for c in log[0]["concepts"]] == ["풀링층 가중치"]
    assert "error" in log[1]  # 첫 구간이 오답 개념이 아니면 저장하지 않는다
    new_id = int(re.findall(r'"plan_id": (\d+)', events)[-1])
    assert with_material.get(f"/plans/{new_id}").json()["segments"][0]["title"] == "풀링층 가중치 다시 보기"


def test_wrong_concepts_are_per_user(client, quiz_plan):  # noqa: F811
    with db.connect() as conn:
        conn.execute("INSERT INTO wrong_concepts (user_id, concept) VALUES (2, '다른 사람 개념')")
    assert client.get("/wrong-concepts").json() == []
    assert tools.get_wrong_concepts(1, 10) == []
