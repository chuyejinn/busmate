# task19 · 하단 탭 완성·오답 노트 시트·고급 설정

## id

F19 · 근거: FR-018 · SPEC 8, 8.2(시트·한 번에 다시 풀기), 8.3(9-2), 5.5 · DESIGN 8, 9, 9-2

## behavior

- 하단 탭 4개 동작 정리(선택 탭만 흰색, 듣기·퀴즈에서 숨김).
- 오답 노트 "한 번에 다시 풀기"(귀/눈, 예상 시간), 개념 시트: 해설 다시 듣기 / 내가 틀린 문제 보기 / 교재 페이지 보기 / 지금 다시 풀기(맞히면 연속 맞힘 +1). 이 메뉴들의 API는 SPEC에 없다(대조 G13) → 시작 전 해석을 정해 PRD 9.4에 기록.
- 설정 › 고급(9-2): 알림 방식 소리/진동/둘 다(`/settings.alert_method`).

## verification

```bash
cd backend && uv run pytest tests/test_wrong_review.py -q
```

- e2e_tester: 오답 개념 시트 4가지 메뉴, 지금 다시 풀기 → 연속 맞힘 증가, 고급 설정 저장.
- 사람 확인: 오답 노트에서 개념을 골라 다시 풀어 본다.

## state

active

## evidence

- pytest 출력, 시트·9-2 스크린샷
- evaluator 3개 리뷰 결과

구현 세션 2026-12-14 · 판정: 구현·자동 확인 끝, 사람·실기기 확인 대기

- 테스트: `tests/test_wrong_review.py`, `src/trip.test.js` — 오답 시트(다시 풀기·자료 보기·다음 계획에 넣기·지우기), 다시 풀기 답 기록(DEC-094), 고급 설정 저장(DEC-088)
- 자동 확인(2026-12-14, 구현 세션): `uv run pytest -q` → 300 passed / `npm run lint` → 0건 / `npx vitest run` → 123 passed / `npm run build` → OK(dist/sw.js가 push-sw.js를 불러옴)
- 화면 확인: 헤드리스 Chrome(402×874) 데모 서버로 21개 화면을 찍어 눈으로 확인(겹침·넘침 고침). 스크린샷은 저장소 밖에 있어 함께 내지 않음
- evaluator 3개 리뷰(task-pipeline)는 돌리지 않았다 — 그래서 state는 `active`로 둔다
- 남은 것 — 사람 확인: 탭 4개와 설정의 각 줄(내 노선·연속 기록·고급)이 열리는지 본다
