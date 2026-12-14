# task13 · 노선 등록·노선 선택 시트

## id

F13 · 근거: FR-009 · SPEC 2.3, 3.2, 9 (`/routes`, `/bus/search`, `/bus/{route_id}/stops`) · DESIGN 1-3, 1-4

## behavior

- 노선 CRUD(`/routes`), 출근/퇴근 2방향 등록. 새 노선 추가(1-4): 이름, 버스마다 탈 곳·내릴 곳, 환승 버스 추가, 예상 이동 시간, 저장.
- 노선 선택 시트(1-3): 출근 / 퇴근 / 다른 노선 / 시간만(20·40·60·90분) / 새 노선 추가, 버스/지하철 세그먼트(마지막 선택 기억). 고른 노선은 이번 이동에만. 시각으로 기본 노선 자동 선택(15시 전 출근).
- 홈 티켓 카드: 출발 = 지금, 도착 = 지금 + 구간 예상 분 합계.

**blocked**: SPEC 2.3은 노선에 "공공 API용 노선 ID·정류장 ID"를 저장한다고 하지만, SPEC 9 `POST /routes`의 `stops`에는 버스 번호·노선 ID·정류장 ID가 없다(PRD–SPEC 대조 C1). 저장 필드 결정이 필요하다. 302·8106 실제 ID는 PRD 9.4 Q5.

## verification

```bash
cd backend && uv run pytest tests/test_routes.py -q
```

- e2e_tester: 티켓 → 시트 → 출근 선택 → 티켓 시각 갱신, 시간만 40분 → 출발, 새 노선 추가 → 저장 → 시트에 표시.
- 사람 확인: 실제 출근 노선을 등록하고 티켓 시각이 맞는지 본다.

## state

active

## evidence

- pytest 출력, 1-3·1-4 스크린샷
- evaluator 3개 리뷰 결과

구현 세션 2026-12-14 · 판정: 구현·자동 확인 끝, 사람·실기기 확인 대기

- 테스트: `tests/test_routes.py` — 노선 CRUD, 정류장 필드(DEC-089로 C1 해소), 시간대별 기본 노선, `/bus/search`·`/bus/{id}/stops`(가짜 TAGO 응답)
- 자동 확인(2026-12-14, 구현 세션): `uv run pytest -q` → 300 passed / `npm run lint` → 0건 / `npx vitest run` → 123 passed / `npm run build` → OK(dist/sw.js가 push-sw.js를 불러옴)
- 화면 확인: 헤드리스 Chrome(402×874) 데모 서버로 21개 화면을 찍어 눈으로 확인(겹침·넘침 고침). 스크린샷은 저장소 밖에 있어 함께 내지 않음
- evaluator 3개 리뷰(task-pipeline)는 돌리지 않았다 — 그래서 state는 `active`로 둔다
- 남은 것 — 사람 확인: 실제 `DATA_GO_KR_API_KEY`로 302·8106을 검색해 노선을 등록한다. 이 환경은 apis.data.go.kr가 막혀 실제 호출을 못 했다(도시 코드 23·31050·31020도 미확인, DEC-090)
