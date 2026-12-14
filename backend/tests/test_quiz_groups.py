"""퀴즈 구간마다 낼 문제(DEC-064, 보완 DEC-084): 어떤 퀴즈 구간도 비지 않는다."""

import pytest

from app.quiz import quiz_groups
from test_plans import FOUND, client, good_plan, make_run  # noqa: F401  (fixture)


def segs(kinds):
    return [{"kind": k} for k in kinds]


def test_more_quiz_segments_than_questions_reported_case():
    """2026-12-10 e2e: 퀴즈 구간 6개, 문제 5개 → 첫 퀴즈 구간이 비어 건너뛰어졌다."""
    groups = quiz_groups(segs(["listen", "quiz"] * 6 + ["summary"]), 5)
    assert all(groups[i] for i in groups), groups
    assert sorted({q for ids in groups.values() for q in ids}) == [0, 1, 2, 3, 4]  # 모든 문제를 낸다
    assert groups[1] == [0]  # 첫 퀴즈 구간은 첫 문제


@pytest.mark.parametrize("k,q", [(1, 1), (1, 5), (3, 3), (3, 7), (4, 2), (6, 5), (5, 1)])
def test_no_quiz_segment_is_empty(k, q):
    groups = quiz_groups(segs(["quiz"] * k), q)
    assert len(groups) == k and all(groups.values())
    assert {x for ids in groups.values() for x in ids} == set(range(q))


def test_enough_questions_keeps_dec064_split():
    assert quiz_groups(segs(["quiz", "listen", "quiz"]), 4) == {0: [0, 1], 2: [2, 3]}


def test_no_questions_leaves_groups_empty():
    assert quiz_groups(segs(["listen", "quiz"]), 0) == {1: []}


def test_plan_needs_at_least_one_question_per_quiz_segment(client):  # noqa: F811
    plan = good_plan(FOUND, quiz_n=1)
    # 퀴즈 구간을 둘로 나눈다(분 합계와 종류별 배분은 그대로)
    plan["segments"][1]["minutes"] //= 2
    plan["segments"].insert(1, dict(plan["segments"][1]))
    problem = make_run(70).check_plan(plan)
    assert problem and "퀴즈 구간" in problem
    plan["quiz"].append({"concept": "개념1", "source_pages": plan["quiz"][0]["source_pages"]})
    assert make_run(70).check_plan(plan) is None
