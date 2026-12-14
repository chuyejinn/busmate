# task7 · 정리 카드·오답 노트·다음 계획 첫 구간

## id

F07 · 근거: FR-005 · SPEC 7, 8.2(목록·빈 상태), 9 (`/plans/{id}/finish`, `GET /plans/{id}` summary, `/wrong-concepts`), PRD 9.4 G10 · DESIGN 10, 8

## behavior

- 마지막 구간 또는 "오늘은 여기까지" → `POST /plans/{id}/finish` → 진행 저장 + 정리 카드 생성·반환.
- 정리 카드(10): 도착 정류장·시각(노선 없으면 시각만), 오늘 공부 시간, 정답률, 오늘 배운 3가지(각각 출처 쪽), "내일 출근길은 이것부터"(틀린 개념, 먼저 풀 구간), 홈으로. 미션·연속 기록 칸은 해당 Should task 전까지 비워 둔다.
- 다시 열기: `GET /plans/{id}`의 `summary`.
- 오답 노트(8): `GET /wrong-concepts` → 개념명·출처 쪽·틀린 날짜·연속 맞힘(0~2). 비면 "아직 다시 볼 개념이 없어요".
- 규칙: 틀린 개념은 다음 계획 첫 segment(task4 `get_wrong_concepts`), 한 번 맞히면 남고, 두 번 연속 맞히면 목록에서 빠진다.

하지 않는 것: 홈 최근 목록(task15), 오답 노트 개념 시트·한 번에 다시 풀기(task19).

## verification

```bash
cd backend && uv run pytest tests/test_finish.py tests/test_wrong_concepts.py -q
cd frontend && npm run lint && npm run build
```

- 테스트: finish → 카드에 배운 3가지 각각 `source_pages`, 틀린 개념이 `/wrong-concepts`에, 다음 계획 첫 segment가 그 개념, 맞힘 1번 → 남음, 2번 연속 → 빠짐.
- e2e_tester: 한 문제를 일부러 틀림 → 오늘은 여기까지 → 정리 카드 확인 → 오답 노트에 개념 → 다시 출발 → 첫 구간이 그 개념.
- 사람 확인: 위 순서를 직접 해 보고 카드의 출처 쪽을 PDF와 맞춰 본다.

## state

passing

## evidence

loop 2 verifier 재판정(2026-12-10 11:57 KST, verify_only): **완료**.

- verifier 재실행(11:57)
  - `uv run pytest tests/test_finish.py tests/test_wrong_concepts.py -q`: 38 passed
  - `npm run lint`: exit 0 / `npm run build`: 성공(dist/sw.js, workbox 생성, precache 5 entries)
  - 스크린샷 존재 확인: .playwright-mcp/task7-loop2-summary-66s.png, -32s.png, -wrong.png, -wrong-list.png 및 loop 1의 task7-summary.png, task7-summary-plan2.png, task7-wrong-list.png, task7-wrong-streak1.png, task7-wrong-empty.png(화면 내용은 아래 loop 2·loop 1 기록)
- evaluator 최종 Verdict(loop 2): static_reviewer PASS / unit_tester PASS / e2e_tester PASS
- 사람 확인(프로젝트 담당 아이폰 홈 화면 앱, 2026-12-10 11:54, loop 2 배포 11:30 버전, 다시 설치 없이 자동 반영 — DEC-068)
  - 첫 듣기 구간(out_channels, 4분)을 1분 넘게 듣고 "오늘은 여기까지" → 정리 카드 "오늘 1분 공부했어요", 정답률 0/0, 미션·연속 기록 "–"
  - 오늘 배운 3가지: 1) out_channels는 커널 개수이자 Feature Map 개수예요(cnn.pdf 20쪽) 2) kernel_size는 커널 개수가 아니라 한 변의 길이예요(cnn.pdf 20쪽) 3) RGB 이미지를 넣으면 in_channels는 3이에요(cnn.pdf 20쪽)
  - 내일 출근길은 이것부터: nn.Conv2d의 out_channels와 Feature Map 개수 · 틀린 개념을 첫 구간에서 먼저 풀어요
  - 출처 대조: 프로젝트 담당이 cnn.pdf 20쪽 원문 이미지 제공("in_channels (입력 채널수) : 3 (RGB이미지)", "out_channels (출력 채널수) : 16 = 커널(필터)이 16개 = Feature Map이 16개 생성된다", "Kernel_size : 3 = 각 커널(필터)의 사이즈가 3*3짜리") → 세 항목 모두 20쪽과 일치, 교재에 없는 내용 없음
  - 결정: DEC-076의 60초 기준과 빈 목록 문구 "아직 끝까지 들은 구간이 없어요"는 그대로(프로젝트 담당 승인, "60초 기준은 그대로 하자"). DECISION.md DEC-076 Status 갱신은 메인 세션 몫
- PRD 7.2 FR-005 체크박스(3/3 충족)
  - ① 오늘 틀린 개념이 다음 계획 첫 구간에 들어간다: test_wrong_answer_goes_to_next_plan_first_segment + 아이폰 사람 확인(11:15~11:19, 새 계획 첫 구간이 오답 개념) — 충족
  - ② 두 번 연속 맞히면 오답에서 빠진다: test_one_correct_stays_two_in_a_row_removed 외 3개 + e2e task7-wrong-streak1/empty — 충족
  - ③ 정리 카드에 오늘 배운 3가지와 출처: test_card_has_learned_three_each_with_source_pages, test_current_listen_segment_counts_as_learned_from_60_sec + e2e task7-loop2-summary-66s + 아이폰 사람 확인(11:54, 3가지 모두 cnn.pdf 20쪽, 원문 대조 일치) — 충족

loop 2 verifier 판정(2026-12-10 11:22 KST): 미완료, 사람 확인만 남음(generator가 고칠 것 없음).

- 사람 확인(loop 1 이후, 2026-12-10 11:15~11:19, 배포 주소, 아이폰 홈 화면 앱, 새 버전 자동 반영)
  - 오답 노트: 'nn.Conv2d의 out_channels와 Feature Map 개수', cnn.pdf 20쪽, 오늘, 연속 0/2, 안내 문구 정상(오른쪽 '연속 0 / 2' 줄바꿈 minor)
  - 새 계획(110분, 29초 생성) 첫 구간이 그 오답 개념(듣기 4분, cnn.pdf 20쪽), 계획 이유 '틀렸던 out_channels 개념부터' → **FR-005 ① 충족**
  - 정리 카드: 첫 구간 약 1분 듣고 "오늘은 여기까지"(사용자: "1분 쯤 들은 뒤에 눌렀어") → "오늘 0분 공부했어요", 정답률 0/0, "오늘 배운 3가지" 칸 없음 → FR-005 ③ 이 경로에서 미충족 → loop 2에서 수정(DEC-076 `played_sec`)
- loop 2 수정 근거
  - verifier 재실행: `uv run pytest tests/test_finish.py tests/test_wrong_concepts.py -q` 38 passed / `npm run lint` exit 0 / `npm run build` 성공(dist/sw.js 생성)
  - evaluator 최종 Verdict(loop 2): static_reviewer PASS / unit_tester PASS(백엔드 173 passed, vitest 51 passed) / e2e_tester PASS. blocker·major 없음, minor 7건(static 3: Summary.jsx 들여쓰기, played_sec 상한 없음, learnedNone 문구 / unit 2: 상한 없음(36000초 → 600분), 빈 목록 렌더 단위 테스트 없음 / e2e 2: 30~59초면 "1분"+빈 목록, 다시 출발 브라우저 미검증)
  - 경계 테스트: test_played_sec_adds_minutes_rounded_and_at_least_one(0/1/29/59/60/89/90/150초), test_current_listen_segment_counts_as_learned_from_60_sec, test_current_quiz_segment_is_not_learned, test_bad_played_sec_is_422, summary.test.js(경로 ?at=N&sec=S, loadSummary 본문 {segment_index, played_sec})
  - e2e 스크린샷(cleaner가 지움, verifier가 파일 존재 확인)
    - .playwright-mcp/task7-loop2-summary-66s.png: `#/summary/1?at=0&sec=66`, "오늘 1분 공부했어요", 배운 3가지 "1 풀링층 cnn.pdf 40쪽", 미션·연속 "–" — 사용자가 본 문제가 재현 경로에서 해소
    - .playwright-mcp/task7-loop2-summary-32s.png: sec=32, "오늘 1분", 제목 유지 + "아직 끝까지 들은 구간이 없어요"
    - .playwright-mcp/task7-loop2-summary-wrong.png: "오늘 9분", 정답률 0 / 1, 내일 출근길은 '풀링층 가중치'
    - .playwright-mcp/task7-loop2-wrong-list.png: "풀링층 가중치 / cnn.pdf 12쪽 · 오늘 / 연속 0 / 2"
- PRD 7.2 FR-005 체크박스
  - ① 오늘 틀린 개념이 다음 계획 첫 구간: test_wrong_answer_goes_to_next_plan_first_segment + 사람 확인(11:15~11:19) — **충족**
  - ② 두 번 연속 맞히면 빠짐: loop 1 근거(test_one_correct_stays_two_in_a_row_removed 외 3개, e2e task7-wrong-streak1/empty) — **충족**
  - ③ 정리 카드에 배운 3가지와 출처: 테스트·e2e 충족, 단 아이폰 사람 확인에서 중간 종료 경로 실패 → loop 2 수정은 **배포 뒤 사람 재확인 대기**, 출처 쪽 PDF 대조도 대기
- 남은 사람 확인
  1. loop 2 코드를 Railway·Vercel에 배포하고 아이폰에서 새 번들 해시가 실렸는지 확인(COMPOUND Task6)
  2. 듣기 구간을 **60초 넘게** 듣고 "오늘은 여기까지" → 분이 0이 아니고 배운 3가지에 그 구간·출처 쪽이 있는지. 60초 미만이면 설계상 "1분" + "아직 끝까지 들은 구간이 없어요"(DEC-076, 60초 기준은 확인 대기)
  3. 카드 출처 쪽을 PDF와 대조

loop 1 verifier 판정(2026-12-10 10:50 KST): 미완료, 사람 확인만 남음(generator가 고칠 것 없음).

- verifier 재실행
  - `uv run pytest tests/test_finish.py tests/test_wrong_concepts.py -q`: 29 passed
  - `npm run lint`: 오류 없음, `npm run build`: 성공(dist/sw.js 생성)
- evaluator 최종 Verdict(loop 1): static_reviewer PASS / unit_tester PASS / e2e_tester PASS. blocker·major 없음, minor 7건(static 2, unit 3, e2e 2)
- PRD 7.2 FR-005 체크박스와 근거
  - ① 오늘 틀린 개념이 다음 계획 첫 구간에 들어간다: test_wrong_concepts.py::test_wrong_answer_goes_to_next_plan_first_segment(실제 /plans SSE·save_plan, 에이전트 루프만 가짜). e2e 시나리오 12는 가짜 LLM 키로 계획 생성 실패 → 브라우저 미검증, 도구 get_wrong_concepts 출력에 오답 개념이 있는 것만 확인. **사람 확인 대기**
  - ② 두 번 연속 맞히면 오답에서 빠진다: test_one_correct_stays_two_in_a_row_removed, test_wrong_between_corrects_resets_streak, test_skip_does_not_change_streak, test_removed_concept_wrong_again_comes_back. e2e 시나리오 8·9: 1번 맞힘 → "연속 1 / 2"로 남음(.playwright-mcp/task7-wrong-streak1.png), 2번 연속 → 빈 상태 "아직 다시 볼 개념이 없어요"(.playwright-mcp/task7-wrong-empty.png 문구와 같음) — 충족
  - ③ 정리 카드에 배운 3가지와 출처: test_card_has_learned_three_each_with_source_pages, test_learned_bad_segment_number_falls_back_to_titles, test_learned_llm_failure_falls_back_to_titles. e2e 시나리오 5(.playwright-mcp/task7-summary.png): 10:59, "오늘 12분 공부했어요"(코랄), 정답률 1 / 2, 미션·연속 기록 "–", 배운 것 "풀링층 cnn.pdf 12쪽", "합성곱층 cnn.pdf 14쪽"(대체 경로라 2개), 내일 출근길은 이것부터 → 풀링층 가중치, 홈으로. 실제 LLM 문장·출처 쪽 PDF 대조는 **사람 확인 대기**
- 그 밖 behavior
  - 다시 열기: test_summary_reopens_with_get_plan_and_finish_is_saved, e2e 시나리오 6(새로고침 뒤 GET만, 같은 카드)
  - 오답 노트 목록: e2e 시나리오 7(.playwright-mcp/task7-wrong-list.png: "풀링층 가중치 / cnn.pdf 12쪽 · 오늘 / 연속 0 / 2", "아직 못 맞힌 개념 1개"), 빈 상태 시나리오 2
  - 인증·경계: finish·wrong-concepts 무인증 401, 없는 계획 404, 재finish 같은 카드(e2e 11, pytest)
- 스크린샷(cleaner가 지움, 위에 화면 내용 기록): .playwright-mcp/task7-wrong-empty.png, task7-summary.png, task7-summary-plan2.png, task7-wrong-list.png, task7-wrong-streak1.png — verifier가 파일 존재 확인
- 남은 사람 확인(task verification "사람 확인")
  1. 배포 URL에서 실제 키로 한 문제를 틀림 → 오늘은 여기까지 → 정리 카드 → 오답 노트 → 다시 출발 → 첫 구간이 그 개념인지
  2. 정리 카드 배운 3가지의 출처 쪽을 PDF와 대조
  3. (함께 보면 좋음) 아이폰 홈 화면 앱에서 마지막 구간 끝 → 정리 카드 자동 이동
