# task4 · 계획 만들기(SSE 진행)·계획 확인

## id

F04 · 근거: FR-002 · SPEC 4.1, 4.2, 4.3, 9 (`POST /plans`, `GET /plans/{id}`), PRD 9.4 G5·G6 · DESIGN 1-5, 2

## behavior

- 홈(이동 분·컨디션) → 출발하기 → `POST /plans {minutes, condition, topic?, route_id?}`(이 task에서는 노선 없이 시간만).
- 에이전트(Claude `claude-sonnet-5-5`를 상수 `CLAUDE_MODEL`에서 읽음, 응답에서 `text` 블록만 사용 — thinking 블록이 앞에 온다, SPEC 4.3 도구 이름 그대로 `search_materials`·`get_wrong_concepts`·`list_units`·`save_plan` 등): 오답 확인 → 교재 검색 → 흔들리는 구간 배치 → 조용한 구간 배치 → 첫 음성 준비. 도구 호출이 끝날 때마다 SSE `{step, text, detail}`를 실제 결과로 보낸다.
- 계획 JSON은 SPEC 4.3 출력 그대로(`segments[].source_pages`, `quiz[].ear/eye`, `audio_id`). 모든 학습 구간에 출처 쪽, 근거 없으면 "교재에 없음". 스크립트 길이 = 듣기 분 × 300자.
- 쪽 사이로 이어지는 내용(PRD 9.4 G22): `search_materials`가 찾은 쪽의 앞뒤 쪽이 같은 제목이거나 번호가 이어지면 함께 묶어 넘기고 `source_pages`를 여러 쪽으로 붙인다. 저장·`GET /materials/search`는 쪽 단위 그대로.
- LLM 대체(PRD 9.4 Q8): Claude 실패(크레딧·인증·과부하·한도·시간 초과, SDK 재시도 뒤) → OpenAI(`gpt-6.2-sol`을 상수 `OPENAI_FALLBACK_MODEL`에서 읽음)로 같은 도구·같은 계획 JSON 스키마 → 그래도 실패하면 최근 정리 카드. `refusal`은 넘어가지 않음. 계획에 `llm_provider` 저장. LLM 호출은 함수 하나로 감싼다.
- 예외(G5): 오답 없음 → 첫/다음 단원, 10분 미만 → 퀴즈 3문제, LLM 실패 → 1회 재시도 → 최근 정리 카드, 교재 없음 → `no_materials`, 모두 실패 → `generation_failed`.
- 취소(G6): 앱이 요청 중단 → 서버가 생성 중지·계획 삭제 → 홈.
- 계획 만드는 중(1-5)·계획 확인(2) 화면을 task1 더미에서 실제 값으로 바꾼다.
- "첫 음성 준비" 단계는 첫 구간 TTS mp3 생성까지(OpenAI TTS `gpt-4o-mini-tts-2025-12-15`를 상수 `TTS_MODEL`에서, 목소리는 `VOICES` 기본 `marin`, `audio_id` 채움). 재생은 task5.
- **30초 구조(2026-12-09 결정, DECISION.md)**: 실측 109.6초(검색 11.7 · save_plan 거절 후 재작성 38.2+25.6 · 첫 구간 TTS 34). ① 에이전트 루프의 `save_plan`은 **개요**만 받는다 — `reason`, `segments[]{kind, title, minutes, source_pages, script=요지 짧은 한 문장}`, 퀴즈는 개념·출처만. ② 개요가 저장되면 **첫 구간 스크립트**(분×300자, 첫 듣기 구간은 최대 4분 — 더 길면 서버가 앞 4분과 나머지로 나눔)와 **퀴즈 내용**(ear·eye·explanation)을 LLM 호출 2개로 **동시에** 만든다. 둘 다 Q8 대체 규칙(Claude→OpenAI)을 따르고, 결과는 SPEC 4.3 계획 JSON 그대로 채운다(퀴즈는 계획에 포함). ③ 첫 구간 길이가 ±30%를 벗어나도 계획 전체를 다시 쓰게 하지 않는다(기록만). ④ 첫 구간 TTS는 조각을 **동시에** 만들어 이어 붙인다(`audio_id`는 구간당 하나 그대로). ⑤ 3단계(퀴즈)·4단계(듣기) 이벤트는 개요 저장 뒤, 5단계는 TTS 뒤. 목표: 켜져 있는 서버에서 실제 키 70분·보통 30초 이내.

하지 않는 것: 미리 만들기·재사용(task8), 자동 모드 배분(task11), 피곤 모드(task12), 노선·재계획.

필요: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`. 테스트는 LLM·TTS를 가짜로 바꿔 돌리고, 실제 호출은 사람 확인에서 한다.

## verification

```bash
cd backend && uv run pytest tests/test_plans.py -q
cd frontend && npm run lint && npm run build
```

- 테스트: 47·48쪽처럼 제목이 이어지는 쪽을 찾으면 두 쪽이 묶이고 `source_pages`가 [47, 48], Claude 호출 실패(가짜) → OpenAI로 계획 생성·`llm_provider: openai`, Claude `refusal` → OpenAI로 넘어가지 않음, 둘 다 실패 → 최근 정리 카드, SSE 이벤트 5단계 순서와 `{step, text, detail}` 형식, 모든 segment에 `source_pages`, 오답 있으면 첫 segment가 오답 개념, 70분 → 합계 63~77분, 10분 미만 → 퀴즈 3문제, 교재 없음 → `no_materials`, 중간에 연결 끊으면 계획이 저장되지 않음.
- e2e_tester: 로그인 → 교재 있는 상태로 출발 → 단계 5줄이 실제 문구로 채워짐 → 계획 보기 → 계획 확인 화면 값 확인 → 다시 출발해 중간에 취소 → 홈.
- 사람 확인: 실제 키로 70분·보통 계획을 만들고 걸린 시간(30초 이내)을 재고, 진행 문구 5줄과 구간별 출처 쪽을 PDF와 대조한다.

## state

passing

## evidence

verifier 판정(2026-12-09 22:49 KST, verify_only — 사용자 확인 결과 반영): **완료 → passing**. 지난 판정(22:41)에서 남은 것은 사용자 확인·결정 4가지뿐이었고 모두 받았다.
- verification 커맨드 재실행(verifier, 22:48 KST): `cd backend && uv run pytest tests/test_plans.py -q` → 64 passed, 5 warnings(SWIG) / `cd frontend && npm run lint` → oxlint 0건 / `npm run build` → 성공, dist/sw.js·workbox 생성
- evaluator 최종(마지막 회차): static_reviewer PASS / unit_tester PASS / e2e_tester FAIL(환경 — `.env` 비밀번호를 읽지 못해 UI 시나리오 미실행, 코드 결함 없음, API 시나리오는 모두 정상). UI 시나리오는 사용자 결정으로 아래 사람 확인 ①로 대신함
- 사람 확인(프로젝트 담당, 2026-12-09 22:40~22:47, 맥 Chrome localhost:5173)
  - ① UI 흐름 정상: 로그인 → 홈(더미 110분·보통) → 출발 → 1-5 진행 문구 5줄이 실제 결과로 한 줄씩 채워짐 → 계획 보기 → 계획 확인(2) 화면 값 정상 → 다시 출발해 진행 중 취소 → 홈 복귀. 이동 분 110분 고정은 노선 선택 시트(task13) 범위, 재생은 task5 범위
  - ② 출처 대조: 계획 #4(70분·보통) 구간 4개의 출처 쪽이 cnn.pdf 내용과 일치. 패딩 구간은 개념 24쪽만 출처로 나오고 코드 예시 25쪽('Pytorch : Padding 적용하기')은 제목이 달라 묶이지 않음 → 지금대로 두기로 사용자 결정(G22 규칙 '같은 제목이거나 번호가 이어지면'과 맞음)
  - ③ 결정: 새 계획 30초 결과(실측 8회 중 7회, 최대 30.7초, 중앙값 29.0초)를 받아들임(PRD 작성자 판단, DECISION '확인 대기'). 첫 듣기 구간 4분 상한·개요 요지 '짧은 한 문장' 유지, task4.md behavior 문구를 맞춤(작업 트리 diff로 확인)
  - effort low 글·퀴즈 품질은 task9 배포 뒤 아이폰에서 task5와 함께 확인 예정(FR-003 '교재에 없는 내용이 없다' 범위)
- 스크린샷(.playwright-mcp/, 존재 확인 22:48): `page-2026-12-09T13-36-57-663Z.yml`(로그인 화면·틀린 비밀번호 alert), `task4-making-start.png`·`task4-making-tts.png`·`task4-making-done.png`·`task4-plan-review.png`·`task4-making-2nd-before-cancel.png`·`task4-home-after-cancel.png` 등 task4 화면 파일 있음. 지금 코드 기준 UI 근거는 사람 확인 ①
- PRD 7.2 FR-002 체크박스(이 task 범위)
  - "70분 입력 시 총 63~77분" 충족: test_70_minutes_boundaries, plan 18~23 합계 70분, 사람 확인 계획 #4(70분)
  - "오답이 있으면 첫 구간이 오답 개념" 충족: test_wrong_concept_must_be_first_segment
  - "모든 구간에 출처 페이지" 충족: test_plan_json_follows_spec_and_is_readable, plan 23 10구간 모두 source_pages, 사람 확인 ② PDF 대조
  - "새로 만들면 30초" 충족(사용자 수용): 8회 중 7회 30초 이내, 최대 30.7초 — 사람 확인 ③. "미리 만든 계획 3초"는 task8 범위
  - "만드는 동안 진행 단계가 한 줄씩 보인다" 충족: test_sse_five_steps_in_order_then_plan_id, e2e API SSE 타임라인(1.0→3.6→13.8→28.6초), 사람 확인 ①
  - (task 범위 G6) 생성 중 취소 → 홈: test_cancel_during_script_call_deletes_outline_without_waiting, e2e API 연결 끊기 → plan 24 삭제, 사람 확인 ① UI 취소→홈
- DECISION.md DEC-053 '개념 쪽 뒤의 코드 예시 쪽은 출처로 묶지 않음' 기록 확인(작업 트리). 실기기(아이폰) 확인이 필요한 기준은 이 task에 없음

verifier 판정(2026-12-09 22:41 KST, 추가 loop 3/3 마지막): 미완료 → **active(사용자 확인 대기)**. static_reviewer PASS(minor 2) / unit_tester PASS(minor 1) / e2e_tester FAIL(환경 blocker: e2e 에이전트가 권한 분류기에 막혀 `.env` 비밀번호·발급 토큰을 읽지 못해 UI 로그인 뒤 시나리오를 못 돌림. 코드 결함은 발견되지 않음). generator가 코드로 고칠 것은 남지 않았다.
- verification 커맨드 재실행(verifier, 22:4x KST)
  - `cd backend && uv run pytest tests/test_plans.py -q` → 64 passed, 5 warnings(SWIG). 전체 `uv run pytest -q` → 88 passed
  - `cd frontend && npm run lint` → oxlint 0건 / `npm run build` → 성공, dist/sw.js 생성
- 지난 회차 blocker 해결: `run.jobs = []`(plans.py build_plan `except llm.LLMFailed`) — static이 diff로 확인, unit이 HEAD 코드에서 새 테스트 3개 실패·고친 코드에서 통과를 직접 재현, 느린 카드 TTS 변형 4가지도 통과. 퀴즈 최상위 모양 검사(test_quiz_output_list_top_level_goes_to_summary_card) 해결
- 30초 측정(실제 키, 켜진 서버, 70분·보통): generator 30.7/29.0/29.0/28.5/27.9초(중앙값 29.0, plan 18~22), e2e API 28.7/26.7/28.2초(plan 23·25·26). **8회 중 7회 30초 이내, 최대 30.7초**
- e2e(API로 확인): SSE 1.0초 1단계 "다시 볼 오답이 없어요" → 3.6~3.8초 2단계(4→14쪽, cnn.pdf 4, 9, 18–19쪽 외) → 13.8초 3·4단계(퀴즈 4, 듣기 5) → 28.6초 5단계 "첫 구간 음성을 준비했어요" → plan_id 23. GET /plans/23: 합계 70분, 10구간 모두 source_pages(47–48 묶음, G22), 첫 구간 4분·1128자·audio_id·mp3 있음, quiz ear/eye, llm_provider claude. 16초에 연결 끊기 → plan 24 삭제, mp3 20→20
- e2e 스크린샷: `.playwright-mcp/page-2026-12-09T13-36-57-663Z.yml`(존재 확인) — 로그인 화면 "비밀번호를 입력해요", 틀린 비밀번호 입력 뒤 alert "비밀번호가 맞지 않아요. 다시 입력해 주세요". 1-5·2 화면과 UI 취소→홈, task1~3 UI 회귀는 이번 회차 미실행(앞 회차 e2e-t4r3b-01~07 스크린샷에서는 정상이었으나 지금 코드 기준 근거는 아님)
- PRD 7.2 FR-002 체크박스(이 task 범위)
  - 체크박스 1 충족: 63~77분(test_70_minutes_boundaries, plan 23 합계 70분), 오답 첫 구간(test_wrong_concept_must_be_first_segment), 모든 구간 출처(test_plan_json_follows_spec_and_is_readable, plan 23)
  - 체크박스 2 부분: 진행 문구 실제 결과(test_sse_five_steps_in_order_then_plan_id, e2e API 시나리오 4)는 충족. 새 계획 30초 이내는 8회 중 7회(1회 30.7초) — 사용자 판단 필요. 사전 계획 3초는 task8 범위
  - 체크박스 3 부분: 생성 중 취소 → 중단은 API·단위 테스트로 충족, UI 취소→홈은 이번 회차 미확인. 조건 변경·30분 재생성은 task8 범위
- 남은 minor: task behavior ①이 '요지 2~3문장'인데 코드는 '짧은 한 문장'(DECISION '확인 대기'), test_outline_gist_is_one_sentence는 문구만 검사
- 사람 확인: 없음(진행 문구 5줄·출처 쪽 PDF 대조, effort low 글·퀴즈 품질 미실시)

generator 회차 4(사용자 추가 loop, 마지막, 2026-12-09) — 사용자 지적 ①~⑤ 반영
- ① blocker: `build_plan`의 `except llm.LLMFailed` 분기에서 `run.jobs = []`로 비운 뒤 정리 카드로 간다. 회귀 테스트 `test_card_path_survives_slow_tts_after_detail_failure`(가짜 TTS 1.2초 = POLL_SEC×2.4) — 고치기 전 실패, 고친 뒤 통과
- ② 개요 요지를 "짧은 한 문장"으로(`plans.SYSTEM`, `tools.py` save_plan `script` 설명). `test_outline_gist_is_one_sentence`. 첫 구간 길이·퀴즈 형식 규칙은 그대로
- ③ `write_quiz`가 최상위 dict·`quiz` list를 검사해 아니면 LLMFailed → 정리 카드. `test_quiz_output_list_top_level_goes_to_summary_card`(`[]` 반환) — 고치기 전 실패, 고친 뒤 통과
- ④ PRD.md는 고치지 않았다. 새 해석은 DECISION.md 맨 위에 적었다
- ⑤ 측정(실제 키, lifespan으로 bge-m3 미리 로드한 켜진 서버, 70분·보통, cnn.pdf, scratchpad `measure_plan2.py`): **30.7 · 29.0 · 29.0 · 28.5 · 27.9초, 중앙값 29.0초**, 5회 중 4회 30초 이내(plan 18~22, 모두 claude, 합계 70분, 모든 구간 source_pages, 첫 구간 4분 1055~1205자·audio 있음). 개요 13.3~14.8초(마지막 save_plan 턴 9.3~11.1초, 출력 1477~1761토큰 — 전 회차 10.6~14.4초·1664~2361토큰) · 첫 구간 글 9.0~10.4초 ∥ 퀴즈 5.5~11.3초 · TTS 4.6~6.1초
- effort low 적용 위치(그대로 유지): `backend/app/llm.py` `claude_generate`의 `output_config={"effort": "low"}` — 개요 뒤 단발 호출 2개(첫 구간 글 `write_script`, 퀴즈 내용 `write_quiz`)에만. 에이전트 개요 루프(`run_claude`)와 OpenAI 대체 경로에는 적용하지 않았다
- `cd backend && uv run pytest -q` → 88 passed(test_plans 64) / `cd frontend && npm run lint` → 0건 / `npm run build` → 성공, dist/sw.js

verifier 판정(2026-12-09 21:47 KST, 추가 loop 3/3): 미완료 → **blocked**. static_reviewer FAIL / unit_tester PASS / e2e_tester FAIL. 막힌 이유는 두 가지다. (1) 새 계획 30초 이내를 매번 지키지 못한다. (2) LLM이 실패해 정리 카드로 갈 때 `run.jobs`에 실패한 future가 남는다(static blocker, 코드로 확인함).
- verification 커맨드 재실행(verifier, 21:4x KST)
  - `cd backend && uv run pytest tests/test_plans.py -q` → 61 passed, 5 warnings(SWIG). 전체 `uv run pytest -q` → 85 passed
  - `cd frontend && npm run lint` → oxlint 0건
  - `npm run build` → 성공, dist/sw.js 생성
- 30초 측정(실제 키, 서버 켜 둔 상태): generator 28.6 / 33.1 / 29.5초(70분·보통, plan 11·12·13). e2e는 110분 UI 31.2초(plan 14), 70분 API 33.2·32.8초(plan 16·17). **6회 중 2회만 30초 이내.** 개요 단계(에이전트 마지막 save_plan 턴)가 약 14~18초 걸리고 편차도 크다
- static blocker 확인: `backend/app/plans.py` build_plan의 `except llm.LLMFailed` 분기(422~430행)에 `run.jobs`를 비우는 코드가 없다. 그래서 카드 TTS가 0.5초를 넘으면 `Run.wait`가 남은 LLMFailed를 다시 올린다. 결과는 카드 계획 삭제와 `generation_failed`다. reviewer가 임시 테스트(synthesize 1.2초)로 재현했고, 저장소 테스트는 가짜 TTS가 바로 끝나 이 경로를 놓친다
- minor 미해결: 퀴즈 출력 최상위가 list이면 AttributeError가 나서 generation_failed로 간다(unit #2). PRD 9.4 G24 ⑩에 'TTS 450자'가 남아 있다(⑪·코드는 200자). 1-5 '처음부터 다시 보기' 링크가 없다
- 해결 확인: 생성 중 취소 → 1초 안에 개요 행 삭제, 고아 mp3 없음(e2e 시나리오 8, test_cancel_during_script_call_deletes_outline_without_waiting, test_cancel_during_tts_deletes_outline_and_leaves_no_mp3)
- e2e 스크린샷(.playwright-mcp/, 회차 3, 존재 확인. cleaner가 지울 수 있어 내용을 적어 둠)
  - e2e-t4r3b-02-making-step2.png · 03-making-ready.png: 5단계가 채워진 시각은 1.7초 "다시 볼 오답이 없어요", 4.1초 "관련 페이지 14쪽 / cnn.pdf 1, 4, 9쪽 외", 16.6초 "퀴즈 5문제"·"듣기 구간 6개", 31.3초 "첫 구간 음성을 준비했어요 / 따뜻한 안내형 목소리", 100%
  - e2e-t4r3b-04-plan-review.png: "1시간 50분", 막대 듣기 79·퀴즈 21·정리 10, 구간 11개 모두 출처, "계획 생성 31초"
  - e2e-t4r3b-05-making-step4-before-cancel.png → 06-cancel-home.png: 취소하면 바로 홈으로 가고, 개요 행이 1초 안에 삭제됨
  - e2e-t4r3b-01-home.png, 07-materials-upload.png: 회귀(task1~3) 정상
- PRD 7.2 FR-002 체크박스(이 task 범위)
  - 체크박스 1 충족: 63~77분(test_70_minutes_boundaries, plan 16·17 합계 70분), 오답 첫 구간(test_wrong_concept_must_be_first_segment), 모든 구간 출처(test_plan_json_follows_spec_and_is_readable, e2e plan 14·16·17)
  - 체크박스 2 미충족: 진행 문구가 실제 결과로 채워지는 것은 충족했다(test_sse_five_steps_in_order_then_plan_id, e2e 시나리오 3). "새 계획 30초 이내"는 6회 중 2회만 통과해 미충족. 사전 계획 3초는 task8 범위
  - 체크박스 3 부분: 생성 중 취소 → 중단·홈은 충족. 조건 변경과 30분 재생성은 task8 범위
- 사람 확인: 없음(진행 문구 5줄과 출처 쪽의 PDF 대조, effort low로 만든 글·퀴즈 품질 모두 미실시)

generator 회차 3(추가 loop 2/2, 2026-12-09) — 사용자 결정 "추천대로"(첫 듣기 구간 상한 4분, PRD 9.4 G24 ⑪) 반영 후 실측. 실제 키, lifespan으로 bge-m3 미리 로드, 70분·보통, cnn.pdf, scratchpad `measure_plan2.py`
- 상한만 적용(effort 기본, TTS 조각 450자): 43.8초 · 38.5초 (개요 16.7~17.6 · 글 11~18 · TTS 9.2~9.5)
- 상한 + 단발 호출 effort low + TTS 조각 200자: **28.6초 · 33.1초 · 29.5초** (plan 11·12·13, claude). 개요 13.8 / 18.2 / 16.7초(마지막 save_plan 턴 10.6~14.4초, 출력 1664~2361토큰) · 첫 구간 글 9.7 / 10.0 / 7.4초(856~1173자) ∥ 퀴즈 5.1~6.9초 · TTS 4.9~5.4초. 첫 구간은 세 번 모두 에이전트가 4분으로 저장(서버 나누기 불필요)
- 3번 중 2번 30초 이내. 남은 시간 대부분은 개요(에이전트 마지막 턴, 요지 2~3문장 × 구간 9~10개 출력)이고 개요 시간 편차(13.8~18.2초)로 30초를 넘을 때가 있다
- `cd backend && uv run pytest -q` → 85 passed / `cd frontend && npm run lint` → 0건

generator 회차 2(추가 loop, 2026-12-09) 실측 — 실제 키, bge-m3를 서버 시작 때 미리 불러 둔 상태(`with TestClient(app)` lifespan, 시작 4.7~5.0초), 70분·보통, cnn.pdf. 측정 스크립트 scratchpad `measure_plan2.py`
- 시도 1: 총 **61.3초** (plan 5, claude). 검색 4회 합 0.3초 · 개요(에이전트 3턴) 15.5초 · 이후 동시에 [첫 구간 스크립트 34.5초(13분, 3762자) → TTS 11.3초(9조각 동시)] ∥ [퀴즈 4문제 15.0초]
- 시도 2: 총 **68.8초** (plan 6, claude). 개요 15.3초(턴별 1.2·3.0·10.9초, 마지막 save_plan 출력 1729토큰) · 스크립트 42.3초(15분, 4698자, 출력 5589토큰, thinking 0자) → TTS 11.2초 ∥ 퀴즈 17.4초(출력 2599토큰)
- 109.6초 → 61~69초. 30초 미충족: 남은 시간의 대부분은 첫 구간 전체 글 생성(출력 약 130토큰/초, 글자당 약 1.2토큰)이다. 첫 구간 길이(13~15분 = 3.8~4.7천 자)에 비례하므로 30초 안에 들려면 개요 15초 + 스크립트·TTS 15초 → 첫 구간 약 4분(1200자) 이하가 필요하다(사용자 결정 필요)
- 단계 이벤트: 1(1.2초) → 2(4.4초, 누적 갱신) → 3·4(15.3초, 개요 저장 직후) → 5(68.8초, TTS 뒤) → plan_id

verifier 판정(2026-12-09 21:33 KST, loop 3/3): 미완료 → blocked. FR-002 "새 계획 30초 이내"가 실측 119.6초라 충족하지 못했고, 사람 확인(실제 70분·보통 계획 시간 측정, 출처 쪽 PDF 대조)도 아직 안 했다.

- verification 커맨드 재실행(verifier, 21:3x KST)
  - `cd backend && uv run pytest tests/test_plans.py -q` → 38 passed, 5 warnings(SWIG DeprecationWarning)
  - `cd frontend && npm run lint` → oxlint 경고·오류 없음
  - `npm run build` → 성공, dist/sw.js 생성
- evaluator 최종(회차 3): static_reviewer PASS(minor 1: tts._chunks가 문장 사이 공백·줄바꿈을 지움) / unit_tester PASS(전체 62 passed, 같은 minor) / e2e_tester PASS(minor 2: 생성 119.6초, 1-5 '처음부터 다시 보기' 링크 없음)
- e2e 스크린샷(.playwright-mcp/, 회차 3, cleaner가 지울 수 있어 내용을 적어 둠)
  - e2e-t4r3-01-making-start.png · 02-making-step2.png · 03-making-step4.png: 단계 5줄이 실제 결과로 채워짐(1 "다시 볼 오답이 없어요", 2 "교재에서 관련 페이지 41쪽을 찾았어요 / cnn.pdf 2, 3, 4쪽 외", 3 "퀴즈 7문제를 넣었어요", 4 "듣기 구간 6개를 배치했어요"), 진행률 40→80%
  - e2e-t4r3-04-making-ready.png: 5 "첫 구간 음성을 준비했어요 / 따뜻한 안내형 목소리", 100%, "오늘 계획이 준비됐어요"
  - e2e-t4r3-05-plan-review.png: "1시간 50분", 막대 듣기 76·퀴즈 22·정리 12분, 이유 한 줄, 구간 10줄(제목·칩·출처·분), "계획 생성 120초", '듣기' 칩 한 줄
  - e2e-t4r3-06-cancel-home.png: 2단계 뒤 취소 → 즉시 홈, 2분 넘게 plans 최대 id 3 유지·새 mp3 없음
  - e2e-t4r3-07-trip.png: 이대로 시작 → 듣기 화면(task5 전 더미)
- 측정값: 실제 키 110분·보통 생성 119.6초(LLM save_plan까지 약 110초, TTS 약 2초). 회차 1 263.7초, 회차 2 105초(TTS 실패 포함). plan 3: llm_provider claude, 합계 110분, segment 10개 모두 source_pages, 첫 구간 10분·2372자, audio_id 있음·mp3 5,064,576바이트
- PRD 7.2 FR-002 체크박스(이 task 범위)
  - 체크박스 1 충족: 63~77분(test_70_minutes_boundaries 62/63/77/78, test_70_minutes_total_must_be_63_to_77), 오답 첫 구간(test_wrong_concept_must_be_first_segment), 모든 구간 출처(test_plan_json_follows_spec_and_is_readable, test_source_pages_must_come_from_search, e2e plan 3). 단 실제 70분 입력은 사람 확인으로만 가능(홈 이동 분 110분 고정)
  - 체크박스 2 미충족: 진행 문구가 실제 결과로 한 줄씩(test_sse_five_steps_in_order_then_plan_id, e2e 시나리오 3)은 충족. "새 계획 30초 이내"는 119.6초로 미충족. "사전 계획 3초"는 task8 범위
  - 체크박스 3 부분: 생성 중 취소 → 중단·홈(test_disconnect_stops_and_saves_nothing, test_cancel_after_first_audio_deletes_plan_and_mp3, e2e 시나리오 7) 충족. 조건 변경·30분 재생성은 task8 범위
- 사람 확인: 없음(실제 70분·보통 계획 시간, 진행 문구·출처 쪽 PDF 대조 모두 미실시)
