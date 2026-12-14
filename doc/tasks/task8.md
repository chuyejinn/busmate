# task8 · 계획 미리 만들기·재사용

## id

F08 · 근거: FR-002 · SPEC 4.1(미리 만들기, 비용 제한), 9 (`POST /plans/prefetch`), DECISION DEC-020(C3)·G8

## behavior

- 홈에 들어오면 `POST /plans/prefetch` → `{plan_id, ready}`. 노선(task13)이 없는 지금은 **서버에 저장된 가장 최근 계획의 이동 분(`minutes`) + 기본 컨디션(보통)**으로 "시간만" 계획을 미리 만든다(DEC-020). `route_id`는 선택 항목(있으면 원문대로 그 노선). 이전 계획이 없으면(첫 사용) 미리 만들지 않는다. 뒤에서 모든 구간 mp3까지 만든다.
- 출발 때 조건(이동 분·컨디션, 노선이 있으면 노선)이 같고 30분 안이면 그대로 쓰고 바로 계획 확인(3초 이내). 다르면 새로 만든다(task4).
- 홈 진입당 1번, 하루 최대 4번. 출발하지 않은 계획은 30분 뒤 삭제.

~~blocked~~ → 2026-12-10 DEC-020으로 해제(노선 없이 최근 계획의 이동 분으로).

## verification

```bash
cd backend && uv run pytest tests/test_prefetch.py -q
```

- 테스트: 최근 계획 70분 → prefetch가 70분·보통으로 만듦, 이전 계획 없음 → 만들지 않음, 같은 조건·30분 안 → 같은 plan_id 재사용, 조건 다름 → 새 계획, 31분 뒤 → 삭제·새 계획, 하루 5번째 → 만들지 않음.
- e2e_tester: 홈 진입 → 잠시 뒤 출발 → 3초 안에 계획 확인 화면.
- 사람 확인: 홈에서 몇 초 기다린 뒤 출발해 바로 계획이 뜨는지, 컨디션을 바꾸면 1-5 진행 화면이 나오는지 본다.

## state

passing

## evidence

verifier 1회차 (2026-12-10 13:10 KST, loop 1/3)

- 다시 실행한 커맨드
  - `cd backend && uv run pytest tests/test_prefetch.py -q` → 15 passed (2.06s)
  - `cd backend && uv run pytest -q` → 188 passed (15.10s)
  - `cd frontend && npm run lint` → exit 0 / `npx vitest run` → 61 passed / `npm run build` → 성공(dist/sw.js 생성)
- task 테스트 6가지 ↔ 테스트 이름 (test_prefetch.py)
  - 최근 70분 → 70분·보통: test_prefetch_uses_latest_plan_minutes_and_normal
  - 이전 계획 없음: test_no_previous_plan_makes_nothing
  - 같은 조건·30분 안 재사용(3초 미만): test_same_condition_within_30_minutes_reuses_plan, test_prefetch_sse_is_still_event_stream
  - 조건 다름: test_different_condition_makes_new_plan
  - 31분 뒤 삭제·새 계획: test_after_30_minutes_prefetched_plan_is_deleted_and_made_again, test_after_30_minutes_departure_makes_new_plan
  - 하루 5번째: test_fifth_prefetch_in_a_day_makes_nothing, test_yesterday_prefetches_do_not_count
  - 인증: test_prefetch_needs_login (401)
- e2e (e2e_tester, 로컬 build+preview, 402x874)
  - `.playwright-mcp/t8-01-home.png`: 홈 진입, POST /plans/prefetch 200 1회, prefetches(110분, normal) 약 31초 뒤 ready
  - `.playwright-mcp/t8-02-plan-review-reused.png`: 약 40초 뒤 출발(보통) → 진행 단계 없이 #/plan/4, '오늘 계획 1시간 50분'과 구간 목록(출처 페이지 포함)이 43 ms에 보임. 우측 위 '계획 생성 31초'는 뒤에서 만든 시간(minor)
  - `.playwright-mcp/t8-03-making-tired.png`: 피곤 선택 → '계획을 만들고 있어요 110분 · 컨디션 피곤', 단계 줄 2개 완료·3번째 진행 중(40%) → #/plan/5 (새 계획)
  - 뒤로 가기 → 홈, 홈 재진입 3회에도 prefetches 행 1개 그대로
  - 스크린샷은 cleaner가 지우므로 내용은 위 글로 남김
- evaluator 최종 Verdict(loop 1): static_reviewer PASS / unit_tester PASS / e2e_tester PASS
- PRD 7.2 FR-002 체크박스
  - "미리 만든 계획은 3초 안에 보인다": 로컬 e2e 43 ms, pytest 3초 미만으로 근거 있음. 아이폰 배포 환경 사람 확인 대기
  - "만드는 동안 진행 단계가 한 줄씩 보인다": 조건이 다를 때 1-5 진행 화면(t8-03). 아이폰 사람 확인 대기
- 남은 것: task verification의 사람 확인(아이폰 홈 화면 앱에서 홈 몇 초 대기 → 출발 시 바로 계획, 컨디션 변경 시 1-5 진행 화면). 결과 없음
- 고치지 않은 Finding: e2e major 1건(task6 영역 퀴즈 구간 어긋남, task8 diff 무관, 따로 분류), minor 5건(30분 기준 시점 DEC-082 미기재, 미리 만드는 중 출발 시 대기 상한·단계 줄 없음, 경계값 테스트 일부 빠짐, wait_filling assert 없음, 재사용 화면 '계획 생성 31초' 표시)

verifier 2회차 (2026-12-10 14:33 KST, loop 2/3)

- 다시 실행한 커맨드
  - `cd backend && uv run pytest tests/test_prefetch.py -q` → 20 passed (2.81s)
  - `cd backend && uv run pytest -q` → 193 passed (15.86s)
  - `cd frontend && npm run lint` → exit 0 / `npx vitest run` → 96 passed / `npm run build` → 성공(dist/sw.js 생성)
- loop 2 추가 테스트
  - 만드는 중 출발 시 단계 1-5 뒤 plan_id·used: test_departure_while_prefetch_runs_waits_for_it
  - 중간에 끼어든 출발 시 끝난 단계 바로·남은 단계 이어서·plan_id 한 번: test_departure_joining_midway_replays_done_steps
  - GET /plans/prefetch 상태(401, 이전 계획 없음, building→ready 동안 새로 만들지 않음·기록 수 그대로, 실패 뒤): test_prefetch_status_* 4개
  - vitest prefetchNote 3개, watchPrefetch 5개(ready면 재조회 없음, building 동안 GET, 만들지 않으면 한 번, stop 뒤 멈춤, 오프라인)
- e2e (e2e_tester, DEC-062 임시 서버 :8011 + 4초 간격 가짜 build_plan, build+preview, 402x874). 스크린샷 파일 존재 확인(cleaner가 지우므로 내용을 글로 남김)
  - `.playwright-mcp/t8l2-01-home-building.png`: 홈 안내 아래 12px 3차 글자색 '다음 계획을 미리 만들고 있어요 · 바로 출발해도 돼요'(role=status), POST /plans/prefetch 1회
  - `.playwright-mcp/t8l2-02-making-from-building.png`: 진입 약 10초 뒤 출발(보통) → #/plan/making에서 단계 1~3 완료로 바로, 4 진행 중(60%), 5까지 이어진 뒤 '계획 보기' → #/plan/6. 홈 이탈 뒤 GET 재조회 0회
  - `.playwright-mcp/t8l2-03-home-ready.png`: 홈 대기 약 20초 만에 '다음 계획이 준비됐어요'로 바뀜. 빌드 중 GET 8회, 준비 뒤 8초 동안 GET 0회
  - `.playwright-mcp/t8l2-04-plan-reused.png`: 준비 상태에서 출발 → 진행 단계 없이 23 ms 만에 #/plan/7 '오늘 계획'
  - `.playwright-mcp/t8l2-05-making-tired.png`: 피곤 선택 시 한 줄 숨김 → 출발 시 '110분 · 컨디션 피곤' 1-5 진행 → #/plan/8(새 계획), prefetch 기록 늘지 않음
  - 회귀: 로그인 401/성공, 새로고침 유지, 듣기 시작, 정리 카드, 탭 이동 정상
- evaluator 최종 Verdict(loop 2): static_reviewer PASS / unit_tester PASS / e2e_tester PASS
- 사람 확인 결과(사용자, 14:20경 아이폰 홈 화면 앱, 빌드 14:08 = loop 1 코드)
  - 홈 1분 대기 뒤 보통으로 출발 → 계획 확인이 바로 뜸: FR-002 "미리 만든 계획은 3초 안에 보인다" 충족
  - 홈 10초 대기 뒤 출발 → 10초 넘게 진행 표시 없음: loop 2에서 고침(e2e t8l2-02로 확인), 아이폰 재확인 대기
  - 컨디션 변경 시 1-5 진행(사람 확인 2): 아직 안 함
- PRD 7.2 FR-002 체크박스(이 task 범위)
  - "미리 만든 계획은 3초 안에 보인다": 충족(아이폰 사람 확인 14:20 + e2e 23 ms + pytest)
  - "만드는 동안 진행 단계가 한 줄씩 보인다"(미리 만드는 중 출발·컨디션 변경 경로): e2e t8l2-02·t8l2-05와 테스트로 근거 있음, 아이폰 사람 확인 대기
- 남은 것(사용자): loop 2 배포본(번들 해시 먼저 확인)을 아이폰에서 — 홈 진입 직후 출발 시 1-5 단계 이어짐, 홈 한 줄 '만들고 있어요'→'준비됐어요', 컨디션 변경 시 한 줄 숨김·1-5 진행. 만드는 중 출발 뒤 '계획 보기'를 눌러 이동하는 흐름 유지 여부 결정
- 고치지 않은 Finding(minor): used 계획에도 '다음 계획이 준비됐어요'가 뜸(evaluator 3곳 공통, COMPOUND 기록), 미리 만들기 도중 실패 시 단계 덮어쓰기(DEC-083 Impact), Home.jsx 연결 단위 테스트 없음(e2e로 확인), DESIGN.md 홈 구성 미반영(DEC-083 확정 뒤)

verifier 3회차 (2026-12-10 14:45 KST, verify_only — loop 2 결과 + 사용자 확인)

- 다시 실행한 커맨드
  - `cd backend && uv run pytest tests/test_prefetch.py -q` → 20 passed (2.74s)
  - `cd backend && uv run pytest -q` → 193 passed (15.74s)
  - `cd frontend && npm run lint` → exit 0 / `npx vitest run` → 96 passed / `npm run build` → 성공(dist/sw.js 있음)
- 스크린샷 파일 존재 확인: `.playwright-mcp/t8-01~03`, `.playwright-mcp/t8l2-01~05` 모두 있음(내용은 위 1·2회차 글)
- evaluator 최종 Verdict(loop 2): static_reviewer PASS / unit_tester PASS / e2e_tester PASS
- 실기기 확인(사용자, 14:45경 아이폰 홈 화면 앱, 빌드 12/10 14:33 = loop 2 코드): ① 홈 한 줄 '다음 계획을 미리 만들고 있어요 · 바로 출발해도 돼요' → '다음 계획이 준비됐어요' 전환 정상 ② 홈 진입 직후 보통으로 출발 → 1-5 진행 단계가 이어서 보임 정상. 프로젝트 담당 보고 "둘 다 정상 작동해"
- 사람 확인(사용자): 14:20 홈 1분 대기 뒤 출발 → 계획 확인 바로 뜸(3초 안) / 14:25경 컨디션 변경 시 1-5 진행으로 새 계획 — "나머지는 이상없어"
- 사용자 결정: ① 미리 만드는 중 출발 뒤 다 만들어지면 '계획 보기' 버튼으로 이동하는 지금 흐름 유지 ② used 계획에도 '다음 계획이 준비됐어요'가 뜨는 minor는 다음 버그 수정(퀴즈 구간 빈 문제, DEC-064 보완)에서 함께 고침
- PRD 7.2 FR-002 체크박스(이 task 범위) 충족 2/2
  - "미리 만든 계획은 3초 안에 보인다": 아이폰 사람 확인(14:20) + e2e t8l2-04 23 ms + test_same_condition_within_30_minutes_reuses_plan
  - "만드는 동안 진행 단계가 한 줄씩 보인다"(미리 만드는 중 출발·컨디션 변경 경로): 아이폰 확인(14:45 ②, 14:25) + e2e t8l2-02·t8l2-05 + test_departure_joining_midway_replays_done_steps
