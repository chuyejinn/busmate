# task6 · 화면 퀴즈: 귀 반쪽 터치·눈 4칸·건너뜀

## id

F06 · 근거: FR-004 · SPEC 4.3(quiz), 6.1, 6.2(화면 반쪽·4칸), 6.3, 9 (`POST /plans/{id}/answers`), PRD 9.4 G9 · DESIGN 4, 5

## behavior

- 듣기 구간 사이 퀴즈: "또롱" → 문제 mp3 → 답 대기 → 채점 + "띵"/"뚱"(Web Audio) → 해설 한 줄 + 출처 쪽 → 다음 문제.
- 귀 모드(4): O/X·2지선다, 화면 반쪽 터치(왼쪽 = O/1번, 오른쪽 = X/2번, 길게 = 다시 듣기, Pointer Events). 눈 모드(5): 4지선다, 위 1/4 문제, 아래 3/4 2×2 칸 전체가 터치 영역.
- 듣기 화면 귀/눈 토글 → 다음 문제부터 적용. 개념마다 귀·눈 버전이 이미 있으므로 다시 만들지 않는다.
- 답 안내는 처음 퀴즈 3번까지만.
- 무응답: 한 번 더 묻고, 또 없으면 `answer: null` → 건너뜀(오답 아님, 오답 노트 미추가).
- `POST /plans/{id}/answers {quiz_id, mode, answer, input: "tap"}` → 채점·기록(정오·개념·입력 방법), 오답 저장.
- 외부 끊김(PRD 9.4 G17): 답 대기 중 재생이 사용자 조작 없이 끊기면 타이머를 멈추고 건너뜀으로 치지 않는다. 끊긴 동안 입력은 무시하고, 끊김이 끝나면 그 문제를 처음부터 다시 읽는다.
- 답 뒤 화면: 누른 칸 코랄(정답)/회색 점선(오답), 정답 칸 "정답".

하지 않는 것: 잠금화면 ⏭/⏮·이어폰 톡(task10), 오답 노트 화면(task7).

## verification

```bash
cd backend && uv run pytest tests/test_answers.py -q
cd frontend && npm run lint && npm run build
```

- 테스트: 정답/오답 채점, 2지선다 1번 = O 매핑, `answer: null` → 건너뜀이고 오답 목록에 없음, 입력 방법 저장, 인증 필요.
- e2e_tester: 귀 모드에서 왼쪽·오른쪽 터치로 5문제, 길게 누름 → 다시 듣기, 토글로 눈 모드 → 다음 문제부터 4칸, 답하지 않고 두 번 기다림 → 건너뜀 표시, 답 대기 중 외부 끊김 흉내 → 건너뜀 아님·끊긴 동안 터치 무시·재개 시 문제 다시 읽기. 귀 문장 30자·눈 보기 15자 안팎인지 글자 수 측정.
- 사람 확인: 폰 화면 크기에서 보지 않고 대충 눌러도 반쪽·4칸이 잘 잡히는지 해 본다.

## state

passing

## evidence

verifier 2026-12-10 11:10 KST, verify_only(loop 3/3 뒤 사용자 확인 반영) — 판정: 완료.

- evaluator 최종(회차 3): static_reviewer PASS / unit_tester PASS / e2e_tester PASS(남은 minor는 아래 10:25 기록 그대로, 고치지 않음).
- 다시 돌린 verification 커맨드(verifier, 11:10 KST 판정 직전):
  - `cd backend && uv run pytest tests/test_answers.py -q` → 26 passed
  - `cd frontend && npm run lint` → oxlint exit 0, 경고 없음 / `npm test` → 3 files, 37 passed / `npm run build` → 통과, dist/sw.js 생성, dist/index.html에 registerSW 0건, sw.js에 skipWaiting·clientsClaim 있음(DEC-068).
- 사람 확인(프로젝트 담당, 2026-12-10):
  - ① 귀 모드 반쪽 터치: 10:20~10:30 아이폰 Safari와 새로 설치한 홈 화면 앱에서 O/X·2지선다 모두 정상(down → up → answer → answered, pointercancel·paused 없음, 채점·정답 표시·해설·출처 정상). 어젯밤 실패는 옛 버전 캐시(DEC-068).
  - ② 눈 모드 4칸 "대충 눌러도 잡히는지": 프로젝트 담당 결정으로 e2e로 대신함. 11:05 e2e_tester 집중 시나리오 PASS — 402×874 아이폰 에뮬레이션, 4칸 각각 네 구석·빈 곳·경계 5px 안쪽 등 12곳 터치 → 누른 칸만 pick-ok/pick-no, 답 POST 1건씩(mode eye, input tap, answer=칸 번호-1), 정답 칸 "정답", 답한 뒤 다른 칸 터치 무시, gap 가운데는 아무 칸도 선택 안 됨(두 칸 동시 선택 0건), 적중 판정 28/28 자기 칸, 콘솔 error 0, 네트워크 실패 0. 한계: 진짜 손가락이 아니라 elementFromPoint + touch PointerEvent.
  - ③ DEC-068 새 버전 자동 반영의 아이폰 확인은 프로젝트 담당 결정으로 task7 배포 때 함께 확인(task6 완료 조건에서 뺌). 이번 loop 코드는 10:45 Vercel 운영 배포됨(새 번들·sw.js, registerSW.js 없음, skipWaiting·clientsClaim).
  - ④ DEC-067·DEC-068·DEC-069 그대로 진행(프로젝트 담당 승인, 의뢰인 확인 Pending). ⑤ minor: 퀴즈 화면 모드 토글 글자 버튼 99×15px — 이번 판정 대상 아님.
- 스크린샷(`.playwright-mcp/`, verifier가 존재 확인, cleaner가 지움): e6-eye-q2-before.png, e6-eye-q3-c1-corner.png, e6-eye-p2q1-c2-corner.png, e6-eye-q5-c4-empty.png, e6r3-home.png, e6r3-quiz-ear.png, e6r3-quiz-two-right.png. 직접 열어 봄 — e6-eye-q3-c1-corner.png: "퀴즈 4 / 5 · 눈 모드", 문제 위 1/4·아래 2×2 칸, 누른 1번 칸만 코랄·"정답", 위에 "띵, 정답!"·해설·"cnn.pdf 2쪽". e6-eye-q5-c4-empty.png: "퀴즈 5 / 5", 누른 4번 칸만 회색 점선, 1번 칸 "정답", "뚱, 정답은 1번이에요", 다른 칸 선택 표시 없음.
- PRD 7.2 FR-004 체크박스(②는 task10 범위):
  - ① 화면을 보지 않고 5문제: e2e 귀 모드 5문제 터치 채점(회차 2·3) + 아이폰 사람 확인 ① → 충족.
  - ③ 귀 문장 30자 안팎: DEC-067(중앙값 27자·74/99가 30자 이하, 프로젝트 담당 승인) → 충족.
  - ④ 보기 15자 안팎·눈 모드 4칸 터치: 15자는 DEC-067(중앙값 12자·310/396), 4칸 터치는 e2e 회차 2 #10·#11 + 11:05 집중 시나리오(사람 확인 대체, 프로젝트 담당 결정) → 충족.
  - ⑤ 모드를 바꾸면 다음 문제부터: e2e 회차 2 #8·#10 → 충족.
- 테스트: test_ox_correct_is_recorded_and_not_wrong·test_ox_wrong_saves_wrong_concept·test_eye_four_choices_by_index·test_two_choice_first_is_o_second_is_x·test_null_answer_is_skip_not_wrong·test_input_method_is_stored·test_answers_need_login, vitest quiz.test.js·update.test.js.

### 이전 기록 (loop 3, 10:25)

verifier 2026-12-10 10:25 KST, loop 3/3 — 판정: 미완료(사용자 확인 대기, generator가 고칠 것 없음).

- evaluator 최종(회차 3): static_reviewer PASS / unit_tester PASS / e2e_tester PASS. 남은 minor(고치지 않음): 로그인 화면 입력 중 새로고침 가능(DEC-069 확인 때 판단), 홈 자동 새로고침 때 quizMode 'ear'로 초기화(회귀 아님), pwa.js 연결 코드 저장소 테스트 없음(unit 임시 테스트 8개 통과), 이어 풀기 때 진행 막대가 건너뛴 칸에 코랄 표시(Quiz.jsx results, 이번 loop 변경 아님).
- 다시 돌린 verification 커맨드(verifier, 10:2x KST):
  - `cd backend && uv run pytest tests/test_answers.py -q` → 26 passed
  - `cd frontend && npm run lint` → oxlint exit 0, 경고 없음 / `npm test` → 3 files, 37 passed / `npm run build` → 통과, dist/sw.js 생성. dist/index.html에 registerSW 0건, sw.js에 skipWaiting·clientsClaim 있음(DEC-068).
- e2e(회차 3, 격리 DB·가짜 키·402×874, vite preview로 서비스 워커 포함): 퀴즈 화면에서 새 버전이 와도 새로고침 안 함 → 홈으로 가면 새 번들로 새로고침, 홈·로그인 화면에서는 바로 적용, 듣기·설정 화면은 대기, 로그아웃 → 로그인 화면에서 적용. 귀 반쪽 터치 채점·저장(DB answer 'O', correct 1, input tap), 무응답 건너뜀(answer NULL, 오답 노트 없음), 이어 풀기, task1~5·9 회귀 PASS.
- 스크린샷(`.playwright-mcp/`, verifier가 존재 확인, cleaner가 지움): e6r3-home.png, e6r3-quiz-ear.png, e6r3-quiz-two-right.png. 직접 열어 봄 — e6r3-quiz-ear.png: "퀴즈 1 / 5 · 귀 모드", 문장 "풀링층에는 학습하는 가중치가 있다", 안내 "왼쪽 반을 누르면 O, 오른쪽 반을 누르면 X예요 / 길게 누르면 문제를 다시 들어요", 아래 절반이 O(왼쪽 반)·X(오른쪽 반) 두 칸. e6r3-quiz-two-right.png: "퀴즈 3 / 5", 진행 막대 1번 칸 코랄·3번 칸 흰색(건너뛴 1번 칸이 코랄인 e2e minor 1), 안내 문구 없음(3번까지만).
- 사람 확인(2026-12-10 10:20~10:30 KST, 프로젝트 담당, 아이폰, 커밋하지 않은 진단 버전 — 지금은 되돌림): Safari에서 귀 모드 O/X·2지선다 모두 down → up → answer → answered, pointercancel·끊김 없음, 띵/뚱·정답 칸·해설·출처 정상. 홈 화면 앱을 지우고 새로 설치한 뒤에도 정상. 어젯밤(00:45) 실패는 옛 버전 캐시 때문(DEC-068).
- 테스트(task verification 항목): 채점 test_ox_correct_is_recorded_and_not_wrong·test_ox_wrong_saves_wrong_concept·test_eye_four_choices_by_index, 2지선다 1번 = O test_two_choice_first_is_o_second_is_x, null 건너뜀 test_null_answer_is_skip_not_wrong, 입력 방법 test_input_method_is_stored, 인증 test_answers_need_login. vitest quiz.test.js(흐름·안내 3번·"정답"), update.test.js(DEC-068 안전한 화면 판정 6개).
- PRD 7.2 FR-004 체크박스(②는 task10 범위):
  - ① 화면을 보지 않고 5문제: e2e 귀 모드 5문제 터치 채점 + 아이폰 사람 확인(위, 귀 모드 정상) → 충족.
  - ③ 귀 문장 30자 안팎: DEC-067(프로젝트 담당 결정, 측정값 중앙값 27자·74/99가 30자 이하) → 충족.
  - ④ 보기 15자 안팎·눈 모드 4칸 터치: 15자는 DEC-067(중앙값 12자·310/396), 4칸 터치는 e2e 회차 2 #10·#11 → 충족. 단 task verification의 사람 확인 중 "4칸을 아이폰에서 대충 눌러 보기"는 보고에 없음.
  - ⑤ 모드를 바꾸면 다음 문제부터: e2e 회차 2 #8·#10 → 충족.
- 완료로 하지 않은 이유: 이번 loop 코드(DEC-068 자동 반영, pwa.js·update.js·App.jsx·main.jsx)는 커밋·배포되지 않았고, 사용자가 남은 사람 확인으로 지정한 "배포 후 아이폰 홈 화면 앱에서 자동 반영 확인"이 아직 없다. 아이폰 사람 확인은 진단 버전으로 한 것이라 지금 코드로 한 확인이 아니다.

### 이전 기록 (loop 2)

- 사람 확인(2026-12-10 00:45, 프로젝트 담당, 배포 주소 아이폰 홈 화면 앱): **귀 모드 화면 반쪽 터치가 안 되는 것 같음** — FR-004 ① 미충족. 원인 미확인(퀴즈 화면 진입 여부, iOS Pointer Events·touch-action·길게 누르기 기본 동작 등). 다음 세션에서 원인부터 확인한 뒤 남은 loop 1개(loops_done 2)로 고친다. 퀴즈 문장 길이(FR-004 ③④) 결정은 아직 받지 않음.

verifier 2026-12-10 00:40 KST, loop 2/3.

- evaluator 최종(회차 2): static_reviewer PASS / unit_tester PASS / e2e_tester PASS. 회차 1 major(귀 모드 오답 뒤 정답 반쪽 "정답" 없음)는 회차 2에 `markedRight` + `Half mark`로 고쳐졌다.
- 다시 돌린 verification 커맨드(verifier):
  - `cd backend && uv run pytest tests/test_answers.py -q` → 26 passed
  - `cd frontend && npm run lint` → oxlint 경고 없음 / `npm run build` → 통과, dist/sw.js 생성 / `npm test` → 31 passed
- 테스트(task verification 항목): 채점 test_ox_correct_is_recorded_and_not_wrong·test_ox_wrong_saves_wrong_concept·test_eye_four_choices_by_index, 2지선다 1번 = O test_two_choice_first_is_o_second_is_x, null 건너뜀 test_null_answer_is_skip_not_wrong, 입력 방법 test_input_method_is_stored, 인증 test_answers_need_login. vitest quiz.test.js(문제 흐름·안내 3번·"정답" 표시 4개).
- e2e(회차 2, 격리 DB·가짜 키·402×874): 귀 O/X·2지선다 오답 때 정답 반쪽 "정답", 길게 누름 → 다시 읽기(답 기록 없음), 토글 → 이번 문제 귀 유지·다음 문제부터 4칸, 무응답 두 번 → "답이 없어 건너뛰었어요"·DB answer NULL·오답 노트 없음, 외부 끊김 20초 → 건너뜀 아님·탭 무시·복구 뒤 다시 읽기, 귀 모드 왼쪽·오른쪽으로 5문제 채점·저장(input tap), 토큰 없는 POST 401, task1~5 회귀 PASS.
- 스크린샷(`.playwright-mcp/`, verifier가 존재 확인. cleaner가 지움): e6r2-ear-ox-wrong.png, e6r2-ear-two-wrong.png, e6r2-ear-ox-right.png, e6r2-ear-two-right.png, e6r2-eye-wrong.png, e6r2-eye-right.png, g6r2-ear-ox-wrong.png, g6r2-ear-two-wrong.png. e6r2-ear-two-wrong.png를 직접 열어 봤다: "퀴즈 2 / 3 · 귀 모드", 위에 "뚱, 정답은 1번이에요"·해설·"cnn.pdf 2쪽", 1번 반쪽 오른쪽 위에 "정답", 누른 2번 반쪽은 회색 점선, 아래 "다음 문제".
- 글자 수 측정(verifier, 로컬 data/busmate.db의 실제 Claude 계획 24개·퀴즈 99개, 읽기 전용):
  | 항목 | 개수 | 최소 | 중앙값 | 최대 | 기준 이하 | 기준+20% 이하 |
  |---|---|---|---|---|---|---|
  | 귀 문장(question) | 99 (ox 57, two 42) | 14 | 27 | 50 | 30자 이하 74/99 | 36자 이하 85/99 |
  | 눈 보기(choices) | 396 | 1 | 12 | 26 | 15자 이하 310/396 | 18자 이하 363/396 |
  중앙값은 기준 안이지만 최댓값이 귀 50자·보기 26자다. "안팎"의 범위가 문서에 없어 충족 여부는 사용자가 정해야 한다. 퀴즈 문장은 task4 QUIZ_SYSTEM이 만들므로 고치려면 task4 범위 변경이 필요하다.
- PRD 7.2 FR-004 체크박스:
  - ① 화면을 보지 않고 5문제: e2e로 귀 모드 5문제 터치 채점은 확인. 폰 화면에서 보지 않고 대충 눌러도 잡히는지 사람 확인이 없어 미충족(대기).
  - ② 잠금화면 ⏭/⏮: task10 범위(이 task에서 하지 않음).
  - ③ 귀 문장 30자 안팎: 측정값 위 표. "안팎" 판정 사용자 결정 대기.
  - ④ 보기 15자 안팎·눈 모드 4칸 터치: 4칸 터치는 e2e #10·#11로 충족. 15자 안팎은 측정값 위 표, 사용자 결정 대기.
  - ⑤ 모드를 바꾸면 다음 문제부터: e2e 회차 2 #8·#10 → 충족.
