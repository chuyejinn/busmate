# task15 · 기록과 연속 기록

## id

F15 · 근거: FR-010 · SPEC 3.1(1-2), 3.5, 8.3(9-1), 9 (`/stats`, `/settings`) · DESIGN 1(D+N 칩), 1-2, 9-1

## behavior

- `/stats`: 날짜별 공부 분·정답률, `{streak, freezes_left, rest_days[]}`, `recent: [{plan_id, date, minutes, title}]`.
- 인정 기준: 퀴즈 1문제 이상 또는 듣기 5분 이상(피곤 모드 포함). 공부일 기본 월~금, 쉬는 날엔 유지 + 공부하면 +1, 공휴일 자동 쉼(특일 정보 API, 하루 1번 캐시, `DATA_GO_KR_API_KEY`), 보호권 매달 1일 2개(이월 없음), 빠진 공부일 다음 날 0시 자동 사용, 0개면 D+0.
- 저녁 알림: 공부일 18:30(설정)까지 기록 없으면 Web Push 한 번, 쉬는 날 제외.
- 화면: 홈 D+N 칩, 홈 스크롤 아래(1-2) 이번 주 막대·최근 목록(누르면 정리 카드), 설정 › 연속 기록(9-1).

## verification

```bash
cd backend && uv run pytest tests/test_streak.py -q
```

- 테스트: 날짜를 고정해 공부일·쉬는 날·공휴일·보호권 사용·D+0 초기화, 저녁 알림 조건.
- e2e_tester: 홈 칩·1-2·9-1의 D+N이 같은 값, 요일·스위치 토글 저장, 최근 목록 → 정리 카드.
- 사람 확인: 공부일 요일을 바꾸고 이번 주 막대의 "쉼" 표시를 본다.

## state

active

## evidence

- pytest 출력(날짜별 시나리오), 1-2·9-1 스크린샷
- evaluator 3개 리뷰 결과

구현 세션 2026-12-14 · 판정: 구현·자동 확인 끝, 사람·실기기 확인 대기

- 테스트: `tests/test_streak.py` — 공부 요일만 셈, 공휴일 쉬는 날, 한 달 2번 얼리기, 오늘은 끊긴 날로 안 셈, 주간 막대·최근 공부
- 자동 확인(2026-12-14, 구현 세션): `uv run pytest -q` → 300 passed / `npm run lint` → 0건 / `npx vitest run` → 123 passed / `npm run build` → OK(dist/sw.js가 push-sw.js를 불러옴)
- 화면 확인: 헤드리스 Chrome(402×874) 데모 서버로 21개 화면을 찍어 눈으로 확인(겹침·넘침 고침). 스크린샷은 저장소 밖에 있어 함께 내지 않음
- evaluator 3개 리뷰(task-pipeline)는 돌리지 않았다 — 그래서 state는 `active`로 둔다
- 남은 것 — 사람 확인: 며칠 써 보고 연속 기록 숫자를 본다. 공휴일은 특일 정보 API(같은 키)라 실제 호출은 미확인
