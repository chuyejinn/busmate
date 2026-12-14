# task12 · 피곤 모드

## id

F12 · 근거: FR-008 · SPEC 3.4, 4.3(`get_easy_concepts`) · DESIGN 1(컨디션 카드)

## behavior

- 컨디션 3단계(쌩쌩/보통/피곤). 피곤: 이동 분의 약 30%, 새 개념 없이 이미 맞힌 쉬운 개념 3개, 기본 퀴즈 없음 + 마지막에 "딱 한 문제만?", 재생 0.85배 + 긴 쉼, 더 어두운 화면 + 버튼 2개(멈춤/그만). 연속 기록에 포함.
- 22시 이후 퇴근 또는 2일 연속 중단 시 에이전트가 먼저 피곤 모드를 제안.

## verification

```bash
cd backend && uv run pytest tests/test_tired.py -q
```

- 테스트: 피곤 70분 → 약 21분, 새 개념 0, 쉬운 개념 3, 퀴즈 0(+선택 1), 22시 이후 → 제안 플래그.
- e2e_tester: 피곤 선택 → 계획 → 듣기 화면이 어둡고 버튼 2개, `playbackRate` 0.85.
- 사람 확인: 피곤으로 출발해 분량·속도·화면을 본다.

## state

active

## evidence

- pytest 출력, 피곤 모드 화면 스크린샷
- evaluator 3개 리뷰 결과

구현 세션 2026-12-14 · 판정: 구현·자동 확인 끝, 사람·실기기 확인 대기

- 테스트: `tests/test_tired.py` — 피곤 70분 → 21분, 새 개념 0·쉬운 개념 3(`get_easy_concepts`), 기본 퀴즈 0 + 선택 1문제(`optional`), 0.85배, 22시 이후 또는 2번 연속 중단이면 `/stats.suggest_tired`
- 자동 확인(2026-12-14, 구현 세션): `uv run pytest -q` → 300 passed / `npm run lint` → 0건 / `npx vitest run` → 123 passed / `npm run build` → OK(dist/sw.js가 push-sw.js를 불러옴)
- 화면 확인: 헤드리스 Chrome(402×874) 데모 서버로 21개 화면을 찍어 눈으로 확인(겹침·넘침 고침). 스크린샷은 저장소 밖에 있어 함께 내지 않음
- evaluator 3개 리뷰(task-pipeline)는 돌리지 않았다 — 그래서 state는 `active`로 둔다
- 남은 것 — 사람 확인: 피곤으로 출발해 분량·속도·어두운 화면·버튼 2개를 본다
