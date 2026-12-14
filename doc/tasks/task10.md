# task10 · 잠금화면 퀴즈판·이어폰 한 번 톡 (실기기)

## id

F10 · 근거: FR-004, FR-003 · SPEC 5.4, 6.2(잠금화면·이어폰), 6.3, PRD 9.4 Q2 · DESIGN 6

## behavior

- 귀 모드 문제 동안 Media Session 제목 "O면 ⏭ / X면 ⏮", 부제에 문제. `nexttrack` = O/1번, `previoustrack` = X/2번 → `answers {input: "lock_screen"}`. 채점 뒤 제목을 듣기용으로 되돌림.
- 이어폰 한 번 톡: "O면 지금 톡"(3초) → "X면 지금 톡"(3초), `play`/`pause` 핸들러가 눌린 구간으로 답 → `input: "earbud"`.
- 답 대기 중에는 Media Session이 끊기지 않게 아주 작은 배경음.
- 안 되면 잠금화면 → 화면 반쪽 터치 순으로 안내(PRD 9.3).
- 잠금 상태에서도 듣기 재생이 이어진다(FR-003 첫 번째 체크박스).
- 통화·알림 끊김(PRD 9.4 G17·G18): 통화가 끝나면 이어 듣기가 되고, 퀴즈 중이었으면 건너뜀으로 기록되지 않으며, 전화를 받으려고 누른 이어폰 입력이 답으로 기록되지 않는다.

하지 않는 것: 두세 번 누름·말로 답하기(FR-014 보류), 액션 버튼(FR-019).

## verification

```bash
cd frontend && npm run lint && npm run build
```

- e2e_tester: 데스크톱 Chromium에서 `navigator.mediaSession` 핸들러 등록과 metadata 값만 확인한다. 실제 동작은 판정하지 않고 "실기기 확인 필요"로 분리.
- 사람 확인(실기기 필수, task9 배포 주소의 홈 화면 앱): 폰을 잠그고 ① 재생이 이어지는지 ② 잠금화면 제목이 문제마다 바뀌는지 ③ ⏭/⏮로 5문제를 답해 기록이 맞는지 ④ 이어폰 한 번 톡이 해당 구간 답으로 잡히는지 ⑤ 듣기·퀴즈 중 다른 폰으로 전화를 걸어 받고 끊은 뒤 이어 듣기가 되는지, 그 문제가 건너뜀·오답으로 잘못 기록되지 않는지 ⑥ 문자·앱 알림이 와도 재생이 이어지는지.

- 함께 확인(2026-12-10 결정, task5에서 넘어옴): PRD 7.2 FR-003 ② "교재에 없는 내용이 없다(샘플 5개 대조)" — 실제 키로 만든 계획의 구간 글 샘플 5개를 출처 쪽 cnn.pdf와 대조한 표를 남긴다.

## state

passing

## evidence

verifier 판정 (2026-12-10 14:03 KST, verify_only, loop 3 뒤): 완료 — state `passing`.

- evaluator 최종 Verdict(loop 3): static_reviewer PASS / unit_tester PASS / e2e_tester PASS (자세한 내용은 아래 12:54 판정)
- verifier 재실행(14:03, 작업 트리 clean, b52e48a): `cd frontend && npm run lint` → oxlint 경고·오류 없음 / `npm run build` → 성공, dist/sw.js(precache 5개, 291.14 KiB) / `npx vitest run` → 83/83 passed / `cd backend && uv run pytest -q` → 173 passed
- 스크린샷(.playwright-mcp/, 14:03에 9개 존재 확인, cleaner가 지울 예정): task10-l3-quiz-ear.png(귀 모드 퀴즈, 시안 04-quiz-ear.png 배치), task10-l3-trip.png, task10-l3-summary.png(정답률 3/3), task10-l2-*.png 3개, task10-e2e-*.png 3개
- 실기기 확인(2026-12-10 14:00경, 프로젝트 담당 아이폰 홈 화면 앱, 버전 12/10 12:56 배포본 = loop 3 코드 + 커밋하지 않은 임시 '[진단] 퀴즈로' 버튼, AirPods Pro): (가) 귀 모드 퀴즈 중 잠그면 Now Playing 위젯, 제목 'O면 ⏭ / X면 ⏮'·부제 문제 (나) ⏭/⏮·이어폰 톡 섞어 5문제 답함 (다) 안내 사이 이어폰 눌러도 팟캐스트 앱 안 켜짐 (라) 배경음 안 들리고 문제·해설 들림 (마) 회귀: 듣기 화면 잠금 재생 유지 (바) 알림 와도 재생 유지 → 프로젝트 담당 "정상 작동해". 서버 answers의 input 값 대조는 하지 않음(구두 보고 기준) — 기록 값은 e2e(nexttrack → `{answer:"O",input:"lock_screen"}` DB correct=1, pause → input earbud)와 remote.test.js로 확인
- 사람 확인 ⑤ 통화 뒤 이어 듣기: 프로젝트 담당 결정으로 생략. PRD 7.2 체크박스가 아니고(G17·G18 해석), 로직은 remote.test.js '통화·알림 끊김'·bedCut 테스트와 e2e(통화 흉내 중 POST 0건, 문제 처음부터 다시)로 확인. 완료 판정에 넣을지는 담당 확인 중이라 남은 확인으로 적어 둠
- static minor(눈 모드·답한 뒤 잠금화면에서 해설 멈춤 불가)는 결정 없이 그대로 둠
- PRD 7.2 인수 기준 — 4/4 충족:
  - [x] FR-003 ① 화면을 꺼도 재생이 이어진다(실제 아이폰) — 12:14 확인, 14:00 회귀 (마) 유지
  - [x] FR-003 ② 교재에 없는 내용이 없다(샘플 5개 대조) — 5/5 PASS(샘플 4는 담당이 원문에서 따라 나오는 설명으로 판정), 대조표 /tmp/claude-1000/s/226872416365/scratchpad/fr003-2-sample5.md(임시 경로)
  - [x] FR-004 ① 화면을 보지 않고 5문제를 끝낸다 — 14:00 실기기 (가)(나)(다)(라)
  - [x] FR-004 ② 잠금화면 ⏭/⏮로 O/X가 정확히 기록된다 — 14:00 실기기 (가)(나) + e2e DB 기록(input lock_screen, correct=1) + remote.test.js '잠금화면 ⏭/⏮ 답'

verifier 판정 (2026-12-10 12:54 KST, loop 3/3): 미완료 — state `active`(사용자 확인 대기). 마지막 loop라 REPORT.md에 중단 사유를 적음. generator가 고칠 것은 없고, loop 2·3에서 고친 코드(DEC-079)를 배포해 아이폰에서 다시 확인하는 일만 남음.

- evaluator 최종 Verdict(loop 3): static_reviewer PASS(minor 1: src 검사가 media.js:31·remote.js:91 두 곳에 중복) / unit_tester PASS(83/83, minor 1: Quiz.jsx 연결 코드(open()의 bedCut, onPlay의 ownPause 해제) 테스트 없음) / e2e_tester PASS(22개 시나리오, minor 2: 구간 마지막 문제 해설 중 통화 시 해설을 다시 틀지 않고 듣기로 넘어감(오기록 없음), 실제 계획은 구간당 1문제라 같은 구간 다음 문제 held 시작은 응답을 바꿔서만 확인)
- 회차별: loop 1 PASS/PASS/PASS → 사람 확인(12:25 버전)에서 퀴즈 중 잠금화면 위젯 없음 → loop 2 DEC-079(배경음 끊김 없이 반복 + 두 번째 audio) static FAIL(major: 해설 중 통화 시 건너뜀 거짓 기록) → loop 3 `bedCut`·`quizStart(held)`로 고침, 3개 모두 PASS
- verifier 재실행(12:54): `cd frontend && npm run lint` → oxlint 경고·오류 없음 / `npm run build` → 성공, dist/sw.js(precache 5개, 291.14 KiB) / `npx vitest run` → 83/83 passed / `cd backend && uv run pytest -q` → 173 passed
- 자동 테스트 근거: remote.test.js '잠금화면 ⏭/⏮ 답'(input lock_screen), '이어폰 한 번 톡'(3000ms 구간 O→X, input earbud), '통화·알림 끊김', '잠금화면 정보', tryPlay/untilStopped/unlockMedia, bedCut 4가지 / quiz.test.js quietWav(44.1kHz mono 16-bit 30s ±4), held 시작(타이머·답 무시, resume 뒤 처음부터) / backend tests/test_answers.py input lock_screen·earbud 허용
- e2e 근거(데스크톱 Chromium, loop 3): 퀴즈 화면에서 공유 audio loop=true로 계속 재생, 문제 clip은 두 번째 audio. 제목 "O면 ⏭ / X면 ⏮"·2지선다 "1번이면 ⏭ / 2번이면 ⏮", 부제 문제. nexttrack → `{quiz_id:1,answer:"O",input:"lock_screen"}` DB correct=1, 제목 복귀. "O면 지금 톡" 중 pause → `{answer:"O",input:"earbud"}`. 해설 중 통화 흉내 → 다음 문제 "소리가 끊겼어요…" 상태로 시작, 20초간 POST 0건, ⏭ 무시, 재생 복귀 뒤 문제 처음부터. 무응답 2회 → answer:null 1건
- 스크린샷(.playwright-mcp/, 12:54에 존재 확인, cleaner가 지울 예정): task10-l3-quiz-ear.png — 귀 모드 퀴즈, 위 메타·진행 막대·큰 문제 글·안내 3줄·O/X 반반, 시안 04-quiz-ear.png와 같은 배치. task10-l3-trip.png — 출발 화면. task10-l3-summary.png — 정리 카드 정답률 3/3, 배운 3가지(cnn.pdf 쪽). loop 2: task10-l2-listen.png, task10-l2-quiz-ear.png, task10-l2-quiz-eye-answered.png
- 사람 확인(2026-12-10, 프로젝트 담당 아이폰 홈 화면 앱, **12:25 버전** = loop 2·3 수정 전 번들): ① 잠금 재생 유지, 위젯 제목·부제·재생 막대 1:37/−1:10 → 충족(듣기 중 위젯 ↺10·멈춤·↻10이 흐리게 보임) ② 계획 16·17 듣기 대본 5개 cnn.pdf 문장 대조 5/5 PASS, 교재 밖 0건(샘플 4 1건은 18·19쪽 원문 이미지로 담당이 "원문에서 따라 나옴" 판정), 대조표 /tmp/claude-1000/s/226872416365/scratchpad/fr003-2-sample5.md(임시 경로) ③ 이어폰 한 번 톡 — AirPods Pro, 잠금 상태에서 안내 타이밍에 누르면 답 제출 → 정상(PRD Q2 이어폰 모델: AirPods Pro) ④ 퀴즈 중 잠그면 위젯이 안 나옴 → 미충족(loop 2·3에서 고침, 새 번들로 재확인 안 됨) ⑤ 통화 뒤 이어 듣기 — 프로젝트 담당 결정으로 생략 ⑥ 알림 — 미확인
- PRD 7.2 인수 기준 — 2/4 충족:
  - [x] FR-003 ① 화면을 꺼도 재생이 이어진다(실제 아이폰) — 사람 확인 ①(12:14)
  - [x] FR-003 ② 교재에 없는 내용이 없다(샘플 5개 대조) — 사람 확인 ②, 5/5 PASS
  - [ ] FR-004 ① 화면을 보지 않고 5문제를 끝낸다 — 이어폰 톡은 정상이나 12:25 버전에서 위젯 없음·구간 밖 톡이 팟캐스트를 켬. 새 번들로 5문제 완주 기록 없음
  - [ ] FR-004 ② 잠금화면 ⏭/⏮로 O/X가 정확히 기록된다 — 12:25 버전에서 위젯이 안 나와 미충족, 고친 번들로 실기기 재확인 필요(로직은 테스트·e2e로 확인)
- 남은 확인(배포 뒤, 설정의 버전 표시가 12:25보다 새로운지 먼저 확인): 퀴즈 중 잠금 → 위젯이 뜨고 제목이 문제마다 바뀌고 채점 뒤 복귀, ⏭/⏮로 5문제 답해 서버 input=lock_screen 대조, 구간 밖 톡에 팟캐스트 앱이 켜지지 않음, 배경음이 안 들림, 문제 mp3가 배경음 위로 들림, 듣기 화면 잠금 재생 유지(회귀), ⑥ 알림 중 재생 유지. ⑤ 통화는 담당 결정으로 생략됨(완료 판정에 넣을지 사용자 결정)

verifier 판정 (2026-12-10 12:15 KST, loop 1/3): 미완료 — state `active`(사용자 확인 대기). generator가 고칠 것은 없고, 아이폰·사람 확인 결과만 남음.

- evaluator 최종 Verdict(loop 1): static_reviewer PASS(minor 2: 눈 모드·답한 뒤에도 play/pause 핸들러가 남아 잠금화면에서 해설을 멈출 수 없음 — DEC-078에 미기재, 새 테스트 수는 15개가 아니라 14개) / unit_tester PASS(minor 2: 연결 코드 테스트 없음, 답 대기 배경음은 DEC-066 무음 WAV) / e2e_tester PASS(19개 시나리오, minor 2: 건너뜀 기록 input='tap'은 task6부터 있던 동작, 헤드리스 speechSynthesis 즉시 종료)
- verifier 재실행: `cd frontend && npm run lint` → oxlint 0 경고 / `npm run build` → 빌드 성공, dist/sw.js 생성(precache 5개, 289.82 KiB) / `npm test` → 5 files 70/70 passed / `cd backend && uv run pytest -q` → 173 passed
- 자동 테스트 근거: frontend/src/remote.test.js 14개 — 'lock-screen ⏭/⏮ answers'(⏭=O, ⏮=X, input lock_screen), 'single earbud tap'(3000ms 구간, "O면 지금 톡"→"X면 지금 톡" 순서, 도중 멈춤), 'call/notification cut-off'(끊김 중 ⏭/⏮ 무시, 톡은 이어 재생), 'lock-screen info'(퀴즈판 제목·부제, 채점·건너뜀·눈 모드 뒤 듣기 제목 복귀), handler 등록·해제. backend tests/test_answers.py:110 parametrize가 input lock_screen/earbud 허용
- e2e 근거(데스크톱 Chromium, 핸들러·metadata만): 퀴즈 화면 들고 날 때 nexttrack/previoustrack/play/pause 등록·해제 확인. O/X 제목 "O면 ⏭ / X면 ⏮", 부제에 문제. nexttrack → `{"quiz_id":0,"mode":"ear","answer":"O","input":"lock_screen"}` 뒤 제목 "퀴즈 1: 합성곱 연산 3/10"으로 복귀. 2지선다 "1번이면 ⏭ / 2번이면 ⏮", 안내 392ms "1번이면 지금 톡" → 3394ms "2번이면 지금 톡", 두 번째 구간 pause → answer X, input earbud. 끊김 흉내 중 ⏭/⏮ POST 0건, play 뒤 문제를 처음부터 다시 읽음, 건너뜀 기록 없음. 눈 모드에서는 퀴즈판 제목 없음·원격 입력 무시. 답 대기 중 공유 audio paused=false, loop=true(무음 WAV)
- 스크린샷(.playwright-mcp/, cleaner가 지울 예정): task10-e2e-quiz-ear.png — 귀 모드 퀴즈 화면, 위 메타·진행 막대·큰 문제 글·안내 3줄(이어폰 → 잠금화면 → "안 되면 왼쪽 반 O…")·반반 O/X, 시안 04-quiz-ear.png와 배치 같음. task10-e2e-home.png — 홈 화면. task10-e2e-summary.png — 정리 카드 "정답률 5 / 6", 오늘 배운 3가지, 내일 첫 구간
- PRD 7.2 인수 기준(이 task에 걸린 3개) — 0/3 충족:
  - [ ] FR-003 ① 화면을 꺼도 재생이 이어진다(실제 아이폰) — 근거 없음, 아이폰 확인 필요
  - [ ] FR-003 ② 교재에 없는 내용이 없다(샘플 5개 대조) — 대조 표 없음(cnn.pdf가 저장소에 없어 e2e에서 못 함), 사람 확인 필요
  - [ ] FR-004 ① 화면을 보지 않고 5문제를 끝낸다 — 로직·핸들러는 테스트·e2e로 확인했지만 실기기 결과 없음
- 남은 사람·아이폰 확인(배포 주소의 홈 화면 앱, 먼저 새 번들이 불러와졌는지 버전 표시로 확인): ① 잠금 재생 ② 잠금화면 제목이 문제마다 바뀌고 채점 뒤 복귀 ③ ⏭/⏮로 5문제 답하고 서버 input=lock_screen 대조 ④ 이어폰 한 번 톡 → 해당 구간 답(input=earbud), 이어폰 모델 기록(PRD 9.4 Q2) ⑤ 통화 뒤 이어 듣기, 건너뜀·오답 잘못 기록 없음 ⑥ 알림에도 재생 유지. 잠금 상태에서 "O면 지금 톡" 기기 음성이 들리는지, 무음 WAV로 Media Session이 유지되는지도 함께. FR-003 ② 샘플 5개 cnn.pdf 대조 표

- 2026-12-10 14:10 프로젝트 담당 결정: 통화 뒤 이어 듣기(⑤, G17·G18 해석 항목)는 실기기 확인을 생략하고 완료 판정에서 뺀다(PRD 7.2 체크박스 아님, 로직은 테스트·e2e로 확인).

### FR-003 ② 설명 5개 교재 대조표

#### FR-003 ② "교재에 없는 내용이 없다(샘플 5개 대조)" — 2026-12-10 12:07 KST

- 대상: 운영 서버(Railway)에서 실제 키(Claude)로 만든 계획 16·17의 듣기 대본 5개(전체 글), 출처 쪽 원문은 운영 Chroma의 cnn.pdf 쪽 텍스트(PyMuPDF 추출, 그림 제외)
- 판정: 독립 에이전트가 대본 문장마다 출처 쪽 원문과 대조(의심 기본값). (a) 원문에 있음 (b) 원문에서 바로 따라 나옴 (c) 교재 밖 (d) 텍스트로 확인 불가(그림일 수 있음). † = 출처 쪽 밖이지만 교재 다른 쪽에 근거

| # | 계획 | 구간 제목 | 출처 | 주장 | (a) | (b) | (c) | (d) | 판정 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 17 | nn.Conv2d의 out_channels와 Feature Map 개수 | 20쪽 | 15 | 11 | 4 | 0 | 0 | PASS |
| 2 | 17 | 합성곱 연산과 Feature Map·채널 | 9, 18–19쪽 | 24 | 14 | 10 (†1) | 0 | 0 | PASS |
| 3 | 16 | nn.Conv2d의 out_channels와 Feature Map 개수 | 20쪽 | 15 | 8 | 7 (†1) | 0 | 0 | PASS |
| 4 | 16 | Feature Map과 채널 | 18–19쪽 | 18 | 9 | 8 | 0 | 1 | PASS |
| 5 | 16 | Pooling과 MaxPool2d | 33–34, 36쪽 | 21 | 7 | 14 (†5) | 0 | 0 | PASS |

- **(c) 교재 밖 내용: 0건** → FR-003 ② 충족
- (d) 1건: 샘플 4 "한 줄 끝나면 아래로 내려가면서 훑는다"(슬라이딩 순서) — 18쪽 텍스트엔 "이미지 전체에 슬라이딩"만, 도식에 있을 수 있음
- † 7건(출처 표기가 좁음, 지어낸 내용 아님): 샘플 5에 5건(39·35·37·44쪽 근거), 샘플 2·3 각 1건. 샘플 3 "파이토치에서 CNN을 만들 때 가장 먼저 만나는 층"은 가장 근거가 약함(41·54쪽 "첫 층"으로 읽으면 근거 있음)
- 한계: 원문은 텍스트만(그림 제외), 판정은 에이전트 대조 — 사람 확인 필요(특히 (d) 1건)

## 사람 확인(2026-12-10 12:15 KST, 프로젝트 담당)
- cnn.pdf 18·19쪽 원문 이미지 제공 → 18쪽(입력 → 커널 4개 → Feature Map 4장), 19쪽(채널별 곱 → 합치기 → "반복 적용" → Feature Map 격자) 어디에도 "한 줄 끝나면 아래로" 순서는 없음. 가장 가까운 근거: 9쪽 "필터를 옆으로 한 칸씩 이동하면서 반복", 18쪽 "커널 하나를 이미지 전체에 슬라이딩".
- 판정: 샘플 4의 (d) 1건은 **(b) 원문에서 바로 따라 나오는 설명**으로 본다(프로젝트 담당 결정). "옆으로 한 칸씩"으로 "이미지 전체"를 훑으려면 줄 끝에서 아래로 내려갈 수밖에 없고, 새 사실이 아니라 교재 두 문장을 이어 동작 순서를 풀어 쓴 것.
- **최종: 5/5 PASS, (c) 0건 → FR-003 ② 충족.**
