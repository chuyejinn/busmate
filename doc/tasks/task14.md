# task14 · 시간 기준 구간 챕터·환승·하차 알림

## id

F14 · 근거: FR-009 · SPEC 2.4, 5.1(시간 기준), 5.2(노선 진행 막대·정류장), 5.3, 5.5, 9 (`/plans/{id}/board`, `/position`, `/replan`, `/push/subscribe`) · DESIGN 3, 3-1, 3-2

## behavior

- "탔어요" 시각 + 구간 예상 분으로 현재 구간 계산(`GET /plans/{id}/position`, 추적 방식 `time`). 구간이 바뀌면 다음 챕터 + "또롱".
- 듣기 화면: 노선 진행 막대, 환승할 곳/내릴 곳 + 남은 정류장, 추적 방식 표시.
- 환승 2정거장 전(3): "곧 내려요" + 음성 안내 + 구간 정리. 환승 대기(3-2): 1분 요약(눈 모드면 대기 시간에 맞춘 4지선다), "8106번에 탔어요" → 다시 맞추고 예상 차이로 replan.
- 하차 2정거장 전 Web Push(처음 출발 때 알림 허용, `POST /push/subscribe`). 대체로 하차 전 챕터 mp3 끝에 알림음 + "곧 내려요".
- 진동은 안드로이드만.

하지 않는 것: 사용자가 멈춘 시간에 따른 재계획(PRD 9.4 G20, 의뢰인 확인 전까지 하지 않음), 실시간 버스 위치(task16), 환승 버스 도착 정보(공공 API, task16).

## verification

```bash
cd backend && uv run pytest tests/test_position.py tests/test_push.py -q
```

- 테스트: 탑승 시각 + 경과 분 → 현재 구간·남은 정류장, 환승 "탔어요" 지연 → replan 호출, 2정거장 전 → 푸시 발송 호출.
- e2e_tester: 시각을 앞으로 돌려 구간 전환·환승 직전·환승 대기 화면 확인.
- 사람 확인(실기기): 홈 화면 앱에서 알림을 허용하고 하차 전 푸시가 오는지.

## state

active

## evidence

- pytest 출력, 3·3-1·3-2 스크린샷
- 아이폰 푸시 수신 화면(실기기)
- evaluator 3개 리뷰 결과

구현 세션 2026-12-14 · 판정: 구현·자동 확인 끝, 사람·실기기 확인 대기

- 테스트: `tests/test_position.py`, `tests/test_push.py` — 시간 기준 구간·환승 대기·하차 2정거장 전 알림 1회, 구독 저장, 키가 없으면 앱 안 알림(DEC-091)
- 자동 확인(2026-12-14, 구현 세션): `uv run pytest -q` → 300 passed / `npm run lint` → 0건 / `npx vitest run` → 123 passed / `npm run build` → OK(dist/sw.js가 push-sw.js를 불러옴)
- 화면 확인: 헤드리스 Chrome(402×874) 데모 서버로 21개 화면을 찍어 눈으로 확인(겹침·넘침 고침). 스크린샷은 저장소 밖에 있어 함께 내지 않음
- evaluator 3개 리뷰(task-pipeline)는 돌리지 않았다 — 그래서 state는 `active`로 둔다
- 남은 것 — 사람 확인(실기기): 아이폰 홈 화면 앱에서 푸시 수신. `pywebpush` 설치와 VAPID 키 3개가 있어야 한다. 없으면 앱이 켜져 있을 때 소리·진동·음성 알림만 된다
