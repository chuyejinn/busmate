# task16 · 내 버스 따라가기

## id

F16 · 근거: FR-011 · SPEC 5.1(내 버스 따라가기), 5.3(환승 도착 정보), 9 (`/plans/{id}/board`, `/board/confirm`, `/position`, `/replan`), PRD 9.1, 8장 보안

## behavior

- "탔어요" → `board {route_no, stop_id}` → 공공 버스 위치 API(302 인천 `BUS_NUM_PLATE`·`LATEST_STOP_ID`, 8106 경기도)로 방금 그 정류장을 지난 버스 → 번호판 기억. 후보 2대 이상이면 "번호판 끝자리 1234 맞아요?"(`board/confirm`).
- 서버가 1분마다 마지막 정류장 확인 → 구간 전환, 2정거장 전 하차 알림, 늦으면 replan. 환승 버스 도착 분(1분 간격)을 3·3-2 카드에.
- 키 없음·버스 못 찾음·3번 연속 실패 → 시간 기준(task14)으로 자동 전환, 추적 방식 표시.
- 이동이 끝나면 번호판 삭제(PRD 8장 보안, 대조 G12).

선행: task13(노선 ID·정류장 ID, C1).

## verification

```bash
cd backend && uv run pytest tests/test_bus_tracking.py -q
```

- 테스트: 공공 API 응답을 녹화한 가짜 응답으로 차량 선택·후보 2대 확인·3회 실패 전환·finish 뒤 번호판 삭제.
- 사람 확인(실제 버스): 302번에 타서 "탔어요" → 번호판 확인 → 구간 전환·하차 알림 시점 기록.

## state

active

## evidence

- pytest 출력, 실제 탑승 기록(시각·구간 전환·알림 시점)
- evaluator 3개 리뷰 결과

구현 세션 2026-12-14 · 판정: 구현·자동 확인 끝, 사람·실기기 확인 대기

- 테스트: `tests/test_bus_tracking.py` — 탔어요 → 후보 번호판 → 확정 → 위치로 구간 전환, 3번 실패하면 시간 기준, 지연 3분 이상이면 다시 계획(DEC-093), 끝나면 번호판 삭제
- 자동 확인(2026-12-14, 구현 세션): `uv run pytest -q` → 300 passed / `npm run lint` → 0건 / `npx vitest run` → 123 passed / `npm run build` → OK(dist/sw.js가 push-sw.js를 불러옴)
- 화면 확인: 헤드리스 Chrome(402×874) 데모 서버로 21개 화면을 찍어 눈으로 확인(겹침·넘침 고침). 스크린샷은 저장소 밖에 있어 함께 내지 않음
- evaluator 3개 리뷰(task-pipeline)는 돌리지 않았다 — 그래서 state는 `active`로 둔다
- 남은 것 — 사람 확인(실제 탑승): 302·8106을 타고 구간 전환·알림 시점을 적는다. 실제 TAGO 응답은 미확인
