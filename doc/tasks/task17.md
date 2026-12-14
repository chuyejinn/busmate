# task17 · 노선 미션 탭

## id

F17 · 근거: FR-015 · SPEC 8.1, 9 (`/stats` 오늘 미션) · DESIGN 7

## behavior

- 굵은 세로 노선(지나온 곳 흰색, 남은 곳 회색, 환승 기다림 점선), 정류장 원(도착 코랄), 구간마다 버스 칩 + 설명, 지금 위치 코랄 버스 아이콘 + "지금 여기".
- 구간 미션(예: "어제 오답 퀴즈 5문제", "퀴즈 10문제 중 7개 맞히기", "정리 카드 저장"). 해내면 자동 체크(손으로 못 누름) + "띵" + 취소선 효과, 완료 수/전체.
- 미션을 누가 만드는지 SPEC에 없다(대조 G14) → 시작 전 해석을 정해 PRD 9.4에 기록.

## verification

```bash
cd backend && uv run pytest tests/test_missions.py -q
```

- e2e_tester: 퀴즈를 풀어 미션 조건 달성 → 탭에서 자동 체크·취소선, 체크 영역을 눌러도 바뀌지 않음.
- 사람 확인: 이동 중 탭을 열어 지금 위치와 미션 체크를 본다.

## state

active

## evidence

- pytest 출력, 미션 탭 스크린샷(달성 전후)
- evaluator 3개 리뷰 결과

구현 세션 2026-12-14 · 판정: 구현·자동 확인 끝, 사람·실기기 확인 대기

- 테스트: `tests/test_missions.py` — 계획에서 규칙으로 미션을 만들고 기록으로 자동 체크(DEC-092), 정리 카드에 `missions {done,total}`
- 자동 확인(2026-12-14, 구현 세션): `uv run pytest -q` → 300 passed / `npm run lint` → 0건 / `npx vitest run` → 123 passed / `npm run build` → OK(dist/sw.js가 push-sw.js를 불러옴)
- 화면 확인: 헤드리스 Chrome(402×874) 데모 서버로 21개 화면을 찍어 눈으로 확인(겹침·넘침 고침). 스크린샷은 저장소 밖에 있어 함께 내지 않음
- evaluator 3개 리뷰(task-pipeline)는 돌리지 않았다 — 그래서 state는 `active`로 둔다
- 남은 것 — 사람 확인: 한 번 다녀온 뒤 미션 탭의 달성 표시를 본다
