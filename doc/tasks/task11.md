# task11 · 출근 확인 / 퇴근 정리 자동 모드

## id

F11 · 근거: FR-007 · SPEC 3.3, 4.3(배분 규칙) · DESIGN 1(날짜·모드 한 줄)

## behavior

- 서버 시각(KST) 15시 전 = 출근 확인: 어제 단원 + 오답으로 퀴즈 먼저, 틀린 것만 다시 설명, 퀴즈 50 / 다시 듣기 40 / 정리 10.
- 15시 이후 = 퇴근 정리: 오늘 배운 단원 선택(`topic`) → 듣기 요약 + 짧은 퀴즈, 듣기 70 / 퀴즈 20 / 정리 10.
- 홈의 날짜·모드 한 줄과 인사가 모드를 보여 준다(`VOICE_COPY`).

하지 않는 것: 피곤 모드(task12).

## verification

```bash
cd backend && uv run pytest tests/test_modes.py -q
```

- 테스트: 시각을 고정해 14:59 → 출근 배분, 15:00 → 퇴근 배분, 배분 비율 ±10% 안.
- e2e_tester: 시각을 바꿔(브라우저·서버 시각 고정) 홈 문구와 계획 확인 막대 비율 확인.
- 사람 확인: 오전·오후에 각각 계획을 만들어 막대 비율과 구간 순서를 본다.

## state

active

## evidence

- pytest 출력, 두 모드 계획 확인 스크린샷
- evaluator 3개 리뷰 결과

구현 세션 2026-12-14 · 판정: 구현·자동 확인 끝, 사람·실기기 확인 대기

- 테스트: `tests/test_modes.py` — 15시 전은 출근 확인(퀴즈 먼저·퀴즈 비중 큼), 15시부터는 퇴근 정리(듣기 비중 큼). 결정 DEC-087
- 자동 확인(2026-12-14, 구현 세션): `uv run pytest -q` → 300 passed / `npm run lint` → 0건 / `npx vitest run` → 123 passed / `npm run build` → OK(dist/sw.js가 push-sw.js를 불러옴)
- 화면 확인: 헤드리스 Chrome(402×874) 데모 서버로 21개 화면을 찍어 눈으로 확인(겹침·넘침 고침). 스크린샷은 저장소 밖에 있어 함께 내지 않음
- evaluator 3개 리뷰(task-pipeline)는 돌리지 않았다 — 그래서 state는 `active`로 둔다
- 남은 것 — 사람 확인: 아침·저녁에 각각 계획을 만들어 순서와 비중을 본다
