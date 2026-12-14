# QUALITY.md

세션의 최종 보고서다. 사람이 지금까지 만든 기능의 품질을 확인하는 기록이고, cleaner 에이전트가 task-pipeline 마지막에 갱신한다.

## Session Exit Checklist

확인 시각: 2026-12-10 15:39~15:42 KST(시스템 시계) (task18 · F18, workflow passing loop 1, verifier passing 15:40. cleaner가 브랜치 `claude/task18-voices`에서 직접 실행)

- [x] build pass — `cd frontend && npm run build` 통과(make check 안에서 실행). 45 modules, generateSW, precache 5 entries(294.04 KiB), dist/sw.js·workbox 생성
- [x] 모든 test pass — `make check`: OK(exit 0, AGENTS.md 93줄 검사, pytest 220 passed, oxlint, build). make 있음. pytest를 따로 두 번 더 돌려 두 번 모두 220 passed. `npx vitest run` 8 files 106 passed
- [x] Feature list 업데이트 완료 — `doc/tasks/README.md` 표의 state가 각 `taskN.md`의 `## state`와 같음(task1~10·18·20 passing, task13 blocked, 나머지 not_started). task18.md `## state` passing, REPORT.md task18 판정(완료, 15:40, 6/6, loop 1 + verify_only, 표 F18 passing)과 일치. 이 세 파일의 갱신은 작업 트리에 있고 아직 커밋 전
- [x] 버그 흔적 없음 — `git diff origin/main...HEAD`(17개 파일)와 작업 트리 diff의 backend·frontend 추가 줄에 `console.log`·`debugger`·`TODO`·`breakpoint(` 0건(grep)
- [x] start up path 준비 — `bash -n init.sh` 통과, `cd backend && uv run python -c "import app.main"` 성공, `cd frontend && timeout 15 npm run dev`가 `Local: http://localhost:5173/` 출력(15초 뒤 종료)

세션 종료 가능

참고(체크리스트 밖):
- 커밋 안 된 수정 3개(REPORT.md, doc/tasks/README.md, doc/tasks/task18.md — verifier의 passing 반영)와 이 QUALITY.md 갱신은 아직 커밋되지 않았다. 커밋·push·PR 머지는 메인 세션이 한다.
- ARCHITECTURE.md는 이번 브랜치에서 `voices.js`·`/voices`·`/settings`·tts.py 설명을 반영했다. 다만 `app/db.py` 줄(ARCHITECTURE.md:64)에 새 `settings` 테이블 언급이 없다(작은 문서 공백, 아래 구조 이슈 1).
- 남은 결정: DEC-086(확인 대기). minor 3건(COMPOUND Task18) 미해결.

## Quality Document

등급: 5개 항목 모두 좋음 = A, 하나 부족 = B, 둘 = C, 셋 이상 또는 Verification No = D.

### F18 · 음성 선택·미리 듣기 (Quality: A)
평가 2026-12-10 15:42 KST(시스템 시계).
- Verification passing: Yes
  - verifier state passing(15:40, loop 1 + verify_only). evaluator loop 1 static/unit/e2e 모두 PASS. 인수 기준 6/6(PRD 7.2에 FR-017 체크박스 없음 — PRD 7.1 FR-017 행과 task behavior·verification 기준). 사람 확인(실기기): 15:38경 아이폰 홈 화면 앱(15:32 배포본)에서 세 목소리 미리 듣기 정상, 목소리를 바꾼 뒤 새 계획 mp3 목소리 변경(사용자 보고).
- Agent understandable: Yes
  - 목소리 결정은 `backend/app/tts.py`의 `voice_of`(고른 목소리, 없으면 DEFAULT_VOICE)·`samples`(목소리별 미리 듣기 mp3 1회 생성)에 모였고 docstring이 G7·재시도를 적었다. `plans.py`의 세 mp3 경로(first_audio·_fill_segment·_fill_quiz)가 모두 `tts.voice_of(user_id)`로 바뀌어 grep 한 번으로 보인다. 경로 이름 `/voices`·`/settings`·`voice_id`·`sample_url`은 SPEC 9 그대로, main.py 주석이 DEC-086(voice_id만)을 적었다. 프론트 판단은 `frontend/src/voices.js` 한 함수(`chosenVoice`). ARCHITECTURE.md에 voices.js·경로·tts.py 설명이 반영됐다.
- Test stability: Stable
  - pytest 2회 모두 220 passed(`test_voices.py` 8개: 목록·sample_url, 401, 기본·저장 voice, 모르는 ID 거부, 새 계획 목소리, 남은 구간 목소리, 미리 듣기 1회·재사용, 실패 null·재시도). vitest 106 passed(`voices.test.js` 3개). 인수 기준별 테스트가 있다(속도 4단계는 기존 player.test.js).
- Architecture boundaries: Compliant
  - 새 경로는 SPEC 9 표에 있는 `GET /voices`·`GET·PUT /settings`이고 인증 미들웨어 뒤(test_voices_requires_login). 프론트는 `api()`로만 부른다(Settings.jsx에 직접 `fetch(` 없음, 미리 듣기 mp3도 `api(item.sample_url)`로 받음). DB 접근은 db.connect로, TTS 호출은 tts.py 한 곳.
- Code conventions: Followed
  - 목소리 목록은 `VOICES`, 기본은 `DEFAULT_VOICE`, 미리 듣기 문장은 `VOICE_SAMPLE_TEXT`(constants.py), 모델은 `TTS_MODEL` — 하드코딩 없음. 새 `settings` 테이블에 `user_id`(PRIMARY KEY, db.py). 화면 문구는 `VOICE_COPY`(해요체). 새 CSS는 `.pill:disabled { color: var(--text-disabled) }` 한 줄, hex·rgb·gradient 0건. mock의 `mockVoices`·`voice_id`를 지웠다(바뀐 것으로 안 쓰이게 된 것만).
- 메모:
  - 떨어진 항목 없음.
  - minor(COMPOUND Task18, 미해결): (1) `_fill_quiz` 목소리, PUT /settings 잘못된 모양·덮어쓰기, 일부 미리 듣기 실패를 저장소 테스트가 고정하지 않는다(unit_tester 임시 `test_t18_extra.py` 12개는 scratchpad, 저장소 밖). (2) `Settings.jsx:26~49` effect의 await 루프에 취소 플래그가 없어 언마운트 뒤 setSamples·URL 누수 가능, 저장 실패 때 안내 없이 되돌림. (3) `tts.py:78~98` `samples()`에 잠금·임시 파일 + os.replace·실패 재시도 간격 없음.
  - (cleaner 관찰) 미리 듣기는 `media.js`의 공유 audio가 아니라 `Settings.jsx`의 `new Audio`를 쓴다. 설정 화면에서는 듣기·퀴즈가 돌지 않아 충돌은 없지만 "듣기·퀴즈가 함께 쓰는 audio 하나"(ARCHITECTURE media.js 줄) 밖에 재생기가 하나 더 생겼다.
  - (문서) ARCHITECTURE.md:64 `app/db.py` 설명에 `settings` 테이블이 없다(다른 테이블도 나열하지 않는 줄이라 어긋남은 작음).

### F20 · 교재 올리기 진행률 표시 (task3 보완) (Quality: A)
평가 2026-12-10 15:14 KST(시스템 시계).
- Verification passing: Yes
  - verifier state passing(15:10, loop 1). evaluator loop 1 static/unit/e2e 모두 PASS. 인수 기준 7/7. 사람 확인(실기기): 15:05 배포본 아이폰 홈 화면 앱에서 79쪽 PDF, 진행 막대 표시, 약 10초(담당 보고). 완료 문구·목록 갱신은 e2e `task20-after-big.png`·400쪽 DOM 기록 근거. PRD 7.2 FR-001은 task3 근거 유지.
- Agent understandable: Yes
  - 진행 상태는 `backend/app/materials.py`의 `_progress`·`progress`·`start`·`finish` 한 곳에 있고, 주석이 task20·DEC-085와 상태 모양 `{state, file_name, pages_done, pages_total}`을 적었다(materials.py:16~18). `main.py` 업로드 라우트에 start/finish 위치가 보이고, 새 경로 주석이 응답 모양을 적었다. 프론트 순수 로직은 `frontend/src/materials.js`(31줄)로 분리했고 문구는 `VOICE_COPY.materials.progressReading`·`progressSaving`. 다만 ARCHITECTURE.md 지도에 이 둘이 빠졌다(메모).
- Test stability: Stable
  - pytest 2회 모두 212 passed(test_materials 20개, 진행 증가·idle·401·failed·기존 응답 필드·409·400·덮어쓰기). vitest 103 passed(`materials.test.js`: 문구·%·0쪽 total·`watchUploadProgress` 재조회·멈춤). 인수 기준별 테스트가 있다.
- Architecture boundaries: Compliant
  - `POST /materials` 경로·쿼리·응답 필드·409·400을 바꾸지 않았다(SPEC 9). 새 경로 `GET /materials/progress`는 SPEC 9 표에 없는 추가지만 DEC-085(확인 대기)에 이유가 있고 인증 미들웨어 뒤에 있다(F08의 `GET /plans/prefetch`와 같은 판단). 프론트는 `api()`로만 부른다(materials.js에 직접 `fetch(` 없음). Chroma 접근은 materials.py 한 곳.
- Code conventions: Followed
  - 진행은 `user_id` 키(materials.py `_progress[user_id]`), 문구는 `VOICE_COPY`(해요체), 새 CSS는 `var(--text-secondary)`·`var(--line-divider)`와 기존 `mk-prog`/`mk-bar`(코랄·`--dur-progress`) 재사용, hex·rgb·gradient 0건. 13px는 index.css에 이미 19번 쓰인 크기다. `BATCH`·`UPLOAD_POLL_MS`는 모듈 상수(AGENTS 상수 목록 밖).
- 메모:
  - 떨어진 항목 없음.
  - (문서) ARCHITECTURE.md:47~54 `src/` 목록에 `materials.js`(+ materials.test.js)가 없고, ARCHITECTURE.md:60 `app/main.py` 설명에 `/materials/progress`가 없다. 폴더 구조·경계는 실제와 어긋나지 않아 Compliant로 두지만 커밋 전에 보완해야 한다.
  - minor(static_reviewer): `materials.add`의 except에서 정리용 `remove(material_id)`가 실패하면 원래 예외가 가려진다(materials.py:95~97).
  - minor(unit_tester, COMPOUND Task20): 409가 진행을 바꾸지 않는 것, 덮어쓰기 중 저장 실패(failed + 옛 교재 남음)를 저장소 테스트가 고정하지 않는다. Materials.jsx의 조회 멈춤·진행 블록 숨김 연결은 e2e로만 확인했다.
  - minor(cleaner 관찰): `_progress`는 프로세스 메모리라 서버를 다시 시작하면 idle, 워커가 여러 개면 서로 못 본다(DEC-085 Impact, 지금 Railway 단일 프로세스). `done` 상태가 다음 업로드까지 남아 다음 업로드 첫 조회가 이전 done을 받을 수 있지만 화면은 saving이 아니면 0%·읽는 중 문구라 보이는 문제는 없다(materials.js:7~12).

### F08 · 계획 미리 만들기·재사용 (Quality: A)
평가 2026-12-10 14:45 KST(시스템 시계).
- Verification passing: Yes
  - verifier state passing(14:45, loop 2). evaluator loop 2 static/unit/e2e 모두 PASS. PRD 7.2 FR-002 이 task 범위 2/2 충족. "미리 만든 계획은 3초 안에 보인다"는 14:20 아이폰 사람 확인, e2e 23 ms(t8l2-04), pytest로 충족. "만드는 동안 진행 단계가 한 줄씩 보인다"는 14:45 아이폰 확인(loop 2 빌드: 홈 한 줄 전환, 진입 직후 출발해도 1-5 단계 이어 보기), 14:25 컨디션 변경 1-5 진행, e2e t8l2-02·05, `test_departure_joining_midway_replays_done_steps`로 충족.
- Agent understandable: Yes
  - `backend/app/prefetch.py`(167줄)가 미리 만들기만 맡는다. 모듈 docstring이 SPEC 4.1·DEC-020을 달고, 상태 흐름(building → ready → used | deleted, failed)을 주석(prefetch.py:22)과 테이블 정의(db.py 주석)에 같은 말로 적었다. `start`·`status`·`claim`·`plan_events` docstring이 각각 언제 불리고 무엇을 돌려주는지 적는다. 프론트 순수 로직은 `frontend/src/prefetch.js`(48줄)로 분리했다. ARCHITECTURE.md에 두 모듈과 main.py 경로가 들어갔다. COMPOUND.md에 Task8 기록 3건이 있다.
- Test stability: Stable
  - pytest 4회(make check 2 + 따로 2) 모두 193 passed. vitest 96 passed. test_prefetch.py 20개(재사용, 30분 경계, 하루 4번, 다른 조건이면 새로, 만드는 중 출발 1-5 이어 보기, 중간 합류 시 끝난 단계 재전송, 인증 401 등). prefetch.test.js가 `watchPrefetch`의 POST→GET 재조회·멈춤, `prefetchNote`, `reusedPlanPath`를 검사한다. 인수 기준 두 개 모두 테스트가 있다.
- Architecture boundaries: Compliant
  - `POST /plans/prefetch`는 SPEC 9장(336행) 경로·필드 `{route_id, condition}` → `{plan_id, ready}` 그대로다. `POST /plans`는 `prefetch.plan_events`를 거쳐도 SPEC 4.1 SSE 형식이 같다. 같은 경로의 `GET /plans/prefetch`(`{plan_id, ready, building}`)는 SPEC 9 표에 없는 추가다. 다만 프로젝트 담당 요청과 DEC-083(확인 대기)에 이유가 있고, 인증 뒤에 있으며 SPEC 경로·필드 이름은 바꾸지 않았다. 그래서 위반으로 보지 않았다. 프론트는 `api` 함수만 쓴다(Home.jsx·PlanMaking.jsx·prefetch.js에 직접 `fetch(` 없음).
- Code conventions: Followed
  - 새 테이블 `prefetches`에 `user_id`가 있고(db.py), 모든 조회에 `user_id = ?` 조건이 있다(prefetch.py MATCH·_cleanup·start·status). 화면 문구는 `VOICE_COPY.home.prefetchBuilding`·`prefetchReady`(해요체, constants.js)에서 읽는다. 새 CSS `.home-prefetch`는 `var(--text-tertiary)`를 쓰고 12px는 기존 `.desc-12`와 같은 크기다. hex·rgb·gradient 0건. 모델 이름은 `plans.build_plan`을 거쳐 하드코딩이 없다.
- 메모:
  - 떨어진 항목 없음.
  - minor(evaluator, 고치지 않음, 담당 결정): 출발했지만 끝내지 않은(used) 계획이 있으면 홈에 '다음 계획이 준비됐어요'가 뜬다. `prefetch.status()`가 `_match`의 used 포함 규칙을 그대로 쓰기 때문이다(prefetch.py:116~126, COMPOUND Task8 세 번째 기록). 다음 버그 수정(DEC-064 보완)에서 고친다. 미리 만들기가 도중에 실패하면 새로 만든 단계가 같은 자리를 덮어쓴다(DEC-083 Impact).
  - minor(cleaner 관찰): `_building`·`_progress`가 프로세스 메모리라 서버가 다시 시작되면 만드는 중이던 기록을 버리고(의도, 주석 prefetch.py:18), 워커가 여러 개면 서로 보지 못한다(지금 Railway 단일 프로세스). `KEEP_MINUTES`·`DAILY_LIMIT`·`PREFETCH_POLL_MS`는 모듈 상수다(AGENTS 상수 목록 밖). ARCHITECTURE.md의 prefetch.js 줄은 DEC-081만 달고 홈 한 줄·재조회(DEC-083)는 적지 않았다.

### F10 · 잠금화면 퀴즈판·이어폰 한 번 톡 (실기기) (Quality: A)
평가 2026-12-10 14:06 KST(시스템 시계).
- Verification passing: Yes
  - verifier state passing(14:03, loop 3 + verify_only). evaluator loop 3 static/unit/e2e 모두 PASS. PRD 7.2 FR-003 ①②, FR-004 ①② 4/4 충족. FR-004 ①②는 14:00경 아이폰 홈 화면 앱(12:56 배포본, AirPods Pro)에서 담당이 확인했다: 잠금 위젯, ⏭/⏮와 이어폰 톡을 섞어 5문제, 팟캐스트 앱 안 켜짐, 배경음 안 들림, 듣기 잠금 재생 회귀 없음, 알림 중 재생 유지. 한계: 서버 answers의 input 값은 대조하지 않았다(e2e DB 기록과 remote.test.js로 대신). 통화 ⑤는 생략했고, 판정에서 뺄지는 담당이 결정한다.
- Agent understandable: Yes
  - `frontend/src/remote.js`(87줄)가 Media Session 동작 → 답·입력 방법, 잠금화면 제목, 재생 거부 기록·끊김 감지만 맡는다. 주석이 SPEC 6.3·DEC-079를 단다(remote.js:6·50). 화면 문구 `VOICE_COPY.quiz.earHelp`·`lockTitle`·`tapNow`·`interrupted`는 ox/two로 나뉘었고 주석이 PRD 9.2를 단다(constants.js:79~99). ARCHITECTURE.md가 remote.js와 media.js의 두 번째 `<audio>`를 같은 커밋에서 적었다. COMPOUND.md Task10 기록 3건이 위젯 소실, 통화 중 거짓 건너뜀, 연결 코드 테스트 공백의 원인을 남겼다.
- Test stability: Stable
  - pytest 2회 모두 173 passed, vitest 2회 모두 83 passed. 인수 기준별 테스트: FR-004 ②는 remote.test.js '잠금화면 ⏭/⏮ 답'(input lock_screen)과 test_answers.py의 input lock_screen·earbud parametrize. FR-004 ①은 '이어폰 한 번 톡'(3000ms 구간 O→X, input earbud), '통화·알림 끊김', bedCut 4가지, quiz.test.js held 시작. FR-003 ①②는 실기기·사람 대조 항목이라 자동 테스트 대상이 아니다.
- Architecture boundaries: Compliant
  - 새 API 경로 없음. 답 기록은 기존 `POST /plans/{plan_id}/answers`(SPEC 9장)의 `input` 값만 넓혔다(test_answers.py). 바뀐 frontend 파일에 직접 `fetch(` 0건이고, mp3는 `media.js`의 `fetchAudio`를 거친다. 백엔드 변경은 없다(diff에 backend 파일 없음).
- Code conventions: Followed
  - 화면·음성 문구는 `VOICE_COPY.quiz`에서 읽는다(해요체, constants.js:79~99). 바뀐 파일 4개(remote.js·media.js·quiz.js·Quiz.jsx)에 hex·rgb·gradient 0건(grep). 모델·목소리 이름 하드코딩 없음. 새 테이블 없음(user_id 해당 없음).
- 메모:
  - 떨어진 항목 없음.
  - minor(evaluator, 고치지 않음): 재생 중 src 검사 중복(media.js:30·remote.js:79). Quiz.jsx 연결 코드(open()의 bedCut, onPlay의 ownPause 해제)에 단위 테스트 없음(COMPOUND Task10 세 번째 기록). 구간 마지막 문제 해설 중 통화가 오면 해설을 다시 틀지 않고 듣기로 넘어감(오기록 없음). 눈 모드와 답한 뒤에는 잠금화면에서 해설을 멈출 수 없음(DEC-078에 없음).
  - minor(cleaner 관찰): `Quiz.jsx`가 411 → 475줄로 늘었다. `TAP_WINDOW_MS = 3000`(remote.js:6)은 `constants.js`가 아니라 모듈 상수다. AGENTS 상수 목록에 들지 않아 위반으로 보지 않았다. 아이폰에서 시험한 번들에는 커밋하지 않은 임시 '[진단] 퀴즈로' 버튼이 있었다. 저장소에는 없다(작업 트리 diff에 없음).

### F07 · 정리 카드·오답 노트·다음 계획 첫 구간 (Quality: A)
평가 2026-12-10 12:02 KST(시스템 시계).
- Verification passing: Yes
  - verifier state passing(11:57, loop 2 + verify_only). evaluator loop 2 static/unit/e2e 모두 PASS(blocker·major 0, minor 7). PRD 7.2 FR-005 ①②③ 3/3 충족. ①은 test_wrong_answer_goes_to_next_plan_first_segment와 아이폰 사람 확인(11:15~11:19). ②는 테스트 4개와 e2e(연속 1/2, 빈 목록). ③은 테스트와 e2e, 그리고 아이폰 사람 확인(11:54, 1분 넘게 듣고 끝냄 → "오늘 1분", 배운 3가지 모두 cnn.pdf 20쪽, 원문 이미지와 일치). 60초 기준은 프로젝트 담당이 그대로 두기로 함.
- Agent understandable: Yes
  - `backend/app/summary.py`(114줄)가 정리 카드만 맡는다. docstring이 SPEC 4.3·7, DEC-017·076 근거와 `segment_index`·`played_sec` 뜻을 적는다(summary.py:60·66). 프론트 순수 로직은 `frontend/src/summary.js`로 분리했고 주석이 SPEC 7·DEC-076을 단다. `FinishIn` 필드 주석(main.py:218~221), 연속 맞힘 규칙 주석(quiz.py:55). ARCHITECTURE.md에 새 모듈 2개와 새 경로 2개가 들어갔다.
- Test stability: Stable
  - pytest 3회 모두 173 passed, vitest 51 passed. test_finish.py·test_wrong_concepts.py에 테스트 32개. 인수 기준마다 테스트가 있다(위 ①②③ 이름). 0/1/29/59/60/89/90/150초 경계, LLM 실패·잘못된 구간 번호의 대체 경로, 재finish 같은 카드, 401·404·422도 검사한다. summary.test.js가 경로 `?at=N&sec=S`와 요청 본문을 검사한다.
- Architecture boundaries: Compliant
  - 새 경로 `POST /plans/{id}/finish`, `GET /wrong-concepts`는 SPEC 9장(345·346행) 그대로다. 응답 필드는 DEC-073의 카드 형식을 따른다. 둘 다 인증 미들웨어 뒤에 있다(무인증 401 테스트). 프론트는 `api` 함수만 쓴다(Summary.jsx·WrongNotes.jsx·summary.js에 직접 `fetch` 없음). 다음 계획 연결은 에이전트 도구 `tools.get_wrong_concepts`를 그대로 쓴다(summary.py:90).
- Code conventions: Followed
  - 조회 SQL에 `user_id` 조건이 있다(summary.py:77·98, main.py /wrong-concepts). 카드 저장 UPDATE(summary.py:109)는 `id`만 보지만 바로 앞 조회가 user_id로 걸렀다. 화면 문구는 `VOICE_COPY.summary`·`VOICE_COPY.wrong`에서 읽는다(해요체). Summary.jsx·WrongNotes.jsx·summary.js에 hex·rgb·gradient 0건(grep). 모델 이름은 `llm.generate`를 거친다(하드코딩 없음).
- 메모:
  - 떨어진 항목 없음.
  - minor(evaluator, 고치지 않음): `played_sec` 상한이 없다(main.py:221, 36000초를 보내면 600분). Summary.jsx:49~57 `<ol>` 안쪽 들여쓰기가 한 단계 더 깊다. 빈 목록 렌더 단위 테스트가 없다. 30~59초면 "1분"과 "아직 끝까지 들은 구간이 없어요"가 같이 나온다(DEC-076, 담당 승인). "다시 출발" 브라우저 흐름은 검증하지 않았다.
  - minor(cleaner 관찰): 60초 기준이 `summary.py:62·73`에 숫자로 두 번 있다(상수 아님). `VOICE_COPY.summary.tomorrowTitle`이 "내일 출근길은 이것부터"로 고정이다(constants.js:112). 원래는 방향을 인자로 받았고, 퇴근 방향은 FR-007·009 task에서 볼 일이다. 응답 JSON 검사 helper가 `summary.js:18`와 `WrongNotes.jsx:16`에 같은 모양으로 두 번 있다.

### F06 · 화면 퀴즈: 귀 반쪽 터치·눈 4칸·건너뜀 (Quality: A)
평가 2026-12-10 10:48 KST(시스템 시계).
- Verification passing: Yes
  - verifier state passing(11:10 기록, loop 3 + verify_only). evaluator 회차 3 static/unit/e2e 모두 PASS. PRD 7.2 FR-004 ①③④⑤ 충족(②는 task10). ③④ 길이는 DEC-067, 눈 모드 4칸 사람 확인은 프로젝트 담당 결정으로 e2e 집중 시나리오(28/28)로 대신함. 귀 모드 반쪽 터치는 아이폰 Safari·새로 설치한 홈 화면 앱에서 사람 확인.
- Agent understandable: Yes
  - 순수 로직이 `frontend/src/quiz.js`(채점·흐름·`markedRight`·`HINT_LIMIT`)와 `update.js`(DEC-068·069)로 나뉘고, 상수 주석이 SPEC 6.1·6.3·DEC-066 근거를 단다(Quiz.jsx:25~28, quiz.js:4~5). `backend/app/quiz.py` 69줄이 채점·답 기록·오답 저장만 맡는다. `answers` 테이블 주석이 SPEC 6.3·9와 건너뜀 규칙을 적는다(db.py). ARCHITECTURE.md가 새 모듈 5개(quiz.py, quiz.js, update.js, pwa.js, media.js)를 모두 적는다.
- Test stability: Stable
  - pytest 2회 모두 135 passed, vitest 37 passed. task verification의 테스트 항목마다 테스트가 있다: 채점(test_ox_correct_is_recorded_and_not_wrong·test_ox_wrong_saves_wrong_concept·test_eye_four_choices_by_index), 2지선다 1번 = O, null 건너뜀, 입력 방법 저장, 인증(backend/tests/test_answers.py 26개), quiz.test.js(흐름·안내 3번·"정답" 표시), update.test.js(안전한 화면 6개).
- Architecture boundaries: Compliant
  - 프론트 `fetch`는 `api.js`에만(api.js:12·27). 새 경로 `POST /plans/{plan_id}/answers`(main.py:205)는 SPEC 9장 344행 그대로이고 필드 `{quiz_id, mode, answer, input}`도 같다. 인증 미들웨어 뒤에 있다(test_answers_need_login).
- Code conventions: Followed
  - 새 테이블 `answers`에 `user_id`가 있다(db.py). Quiz.jsx·quiz.js·media.js·pwa.js·update.js에 hex·rgb·gradient 0건(grep), 화면 문구는 `VOICE_COPY`에서 읽는다(주석 밖 한글 하드코딩은 아래 메모 1곳뿐). 모델·목소리 이름 하드코딩 없음. 단계 밖 글꼴 크기 `.half-n` 64px은 DEC-066에 근거가 있다.
- 메모:
  - 떨어진 항목 없음.
  - minor: `frontend/src/quiz.js:21`이 눈 모드 보기 읽기 글에 `${i + 1}번, ${c}.`를 직접 쓴다. 화면 문구가 아니라 기기 음성(speechSynthesis 대체)용 글이라 규칙 위반으로 치지 않았지만, `VOICE_COPY`로 옮길지 다음 task에서 볼 만하다.
  - 고치지 않은 evaluator minor(task6.md 10:25 기록): pwa.js 연결 코드 저장소 테스트 없음(COMPOUND Task6), 로그인 화면 입력 중 새로고침 가능(DEC-069), 홈 자동 새로고침 때 quizMode 'ear'로 초기화, 이어 풀기 때 진행 막대가 건너뛴 칸에 코랄 표시(Quiz.jsx results), 모드 토글 글자 버튼 99×15px.

### F05 · 듣기: 구간 mp3 재생·조작·잠금화면 정보 (Quality: A)
평가 2026-12-10 00:08 KST.
- Verification passing: Yes
  - verifier state passing(2026-12-10 00:04 KST, loop 1 + verify_only). evaluator static/unit/e2e 모두 PASS(minor 2·4·4). 사람 확인: 아이폰 홈 화면 앱(배포 주소)과 맥에서 재생·멈춤·다시·속도·다음 구간 이어짐·미디어 위젯 제목 정상(사용자 확인 00:03).
  - PRD 7.2 FR-003 ③ 충족. ② 샘플 5개 대조는 사용자 결정으로 task10에서, ① 화면을 꺼도 재생 유지는 task 문서대로 task10에서 판정한다(task10.md:27에 옮겨 적힘).
- Agent understandable: Yes
  - `frontend/src/player.js`가 순수 로직(속도 순환·다시 10초·위치 저장·mediaInfo)을 SPEC 5.2·5.4 용어와 주석으로 분리했다. `backend/app/plans.py:448~550` 나머지 구간 생성 절이 SPEC 4.1·DEC-059 근거를 주석으로 단다. `/audio` 경로 주석이 Blob URL 재생 이유를 적는다(main.py:188).
- Test stability: Stable
  - pytest 2회 모두 109 passed, vitest 11 passed. `backend/tests/test_audio.py` 12개가 /audio 인증·404·경로 조작·뒤에서 생성·실패 시 유지·끝난/지운 계획을 검사하고, `frontend/src/player.test.js`가 속도 4단계·다시·위치 복원·mediaInfo를 검사한다.
- Architecture boundaries: Compliant
  - 프론트 `fetch`는 `api.js`에만(Listen.jsx는 `api`를 import). 새 경로 `GET /audio/{audio_id}`는 SPEC 9장(339행)·5.4에 있는 경로다. frontend/backend 경계 위반 없음.
- Code conventions: Followed
  - 속도 값은 `PLAYBACK_RATES`, 화면 문구는 `VOICE_COPY.listen`(constants.js), 목소리는 `DEFAULT_VOICE`(constants.py). Listen.jsx에 hex·rgb·gradient·하드코딩 한글 0건(grep). 새 테이블 없음(구간은 기존 plans 행 JSON 안). `/audio`도 인증 미들웨어 뒤에 있다(test_audio_needs_login).
- 메모:
  - 떨어진 항목 없음.
  - 문서 minor: ARCHITECTURE.md:47이 `frontend/src/`의 새 모듈 `player.js`·`player.test.js`를, :32가 Makefile의 vitest를 적지 않는다. 경계 위반은 아니지만 지도가 실제와 다르다(구조 이슈 1).
  - 고치지 않은 evaluator minor(task5.md:101): /audio Cache-Control 없음, `plans._failed`가 계획마다 계속 늘어남(plans.py:453), 기기 음성 속도 반영 시점, 다 들은 뒤 새로고침하면 마지막 구간을 다시 읽음, 10초 폴링이 멈추지 않음, 경계값 테스트.
  - `PLAYABLE`이 backend/app/plans.py:450과 frontend/src/player.js:5에 같은 값으로 두 번 있다(런타임이 달라 공유 불가, 퀴즈 음성 task6에서 같이 바꿔야 함).

### F09 · HTTPS 배포·홈 화면 앱 (Quality: A)
평가 2026-12-09 23:35 KST. 23:05의 D(Verification No)에서 다시 평가했다.
- Verification passing: Yes
  - verifier state passing(2026-12-09 23:33 KST, loop 3). 배포 서버 `GET /materials` 401, 사전 요청 허용 출처 https://busmate-phi.vercel.app 하나, 프론트 `/`·`/sw.js` 200, manifest standalone·#18181D, 사람 확인(맥·아이폰 홈 화면 앱에서 로그인·교재 올리기·계획 만들기, 서버 로그 POST /plans 200 두 번).
  - evaluator 3회차는 셋 다 FAIL이었으나 blocker가 '실제 배포 없음' 하나였고, 배포·curl·사람 확인으로 대신했다(task4와 같은 방식, doc/tasks/task9.md 23:33 기록). 안드로이드 Chrome은 DEC-055로 제외.
- Agent understandable: Yes
  - CORS 미들웨어 주석이 순서와 쿠키 미사용 이유를 적는다(backend/app/main.py:54). `api.js` 주석이 배포·로컬 주소 차이를 적는다.
  - ARCHITECTURE.md:61·65에 railpack.json·.railwayignore·.vercelignore가 들어갔다(railway.json 삭제 반영). task9.md에 배포 주소·시작 명령·HF_HOME(DEC-057)이 있다.
- Test stability: Stable
  - `uv run pytest`를 2회 돌려 둘 다 97 passed. `backend/tests/test_deploy.py`가 CORS·401·모든 GET 경로 로그인 필요를 검사한다. 배포·실기기 기준은 성격상 사람·curl 확인이다.
- Architecture boundaries: Compliant
  - 백엔드 주소는 `api.js`의 `BASE` 한 곳에서만 정한다. 새 API 경로 없음(SPEC 9장 그대로). `backend/app/`·`frontend/src/`에 새 폴더·모듈 없음.
- Code conventions: Followed
  - 비밀값은 Railway 대시보드에만, `CORS_ORIGINS`·`VITE_API_BASE`는 환경 변수. `.railwayignore`·`.vercelignore`가 `.env`·`data/`·PDF를 올리지 않는다. 모든 API가 비밀번호 뒤에 있다(`PUBLIC_PATHS = {"/auth/login"}`, main.py:29).
- 메모:
  - 떨어진 항목 없음.
  - minor: `backend/tests/test_deploy.py:97`의 `open_paths`가 `/docs`·`/openapi.json`·`/redoc`을 검사에서 뺀다. 지금은 미들웨어가 막지만 문서 경로가 열리는 회귀는 이 테스트가 잡지 못한다.
  - minor(evaluator): manifest icons 없음(사용자 결정으로 넣지 않음), lang en.

### F04 · 계획 만들기(SSE 진행)·계획 확인 (Quality: A)
재평가 2026-12-09 22:50 KST. 21:50 평가는 D(Verification No)였다. 이번에 verifier가 passing을 냈고, 지난 메모의 blocker·minor가 고쳐진 것을 코드와 테스트로 직접 확인했다.
- Verification passing: Yes
  - verifier state passing(2026-12-09 22:49 KST), loop 3. 인수 기준 5/5(REPORT.md task4).
  - 최종 evaluator: static PASS, unit PASS, e2e FAIL. e2e FAIL은 환경 문제라 코드 결함이 아니다(`.env` 비밀번호 읽기 거부). UI 흐름은 사용자 결정에 따라 사람 확인으로 대신했다. API 시나리오는 모두 PASS였다.
  - 30초 기준은 8회 중 7회 통과, 최대 30.7초다. 사용자가 이 결과를 받아들였다(DECISION '확인 대기').
- Agent understandable: Yes
  - SPEC 4.3·9장 용어를 그대로 쓴다.
  - 고친 이유가 코드 주석에 있다: `run.jobs = []`(plans.py:426), 퀴즈 최상위 모양 검사(plans.py:270-271), `_chunks` docstring "이어 붙이면 원문과 같다"(tts.py:23).
  - task4.md behavior ①이 '요지 짧은 한 문장'으로 맞춰졌다(task4.md:18).
  - COMPOUND.md task4 기록 13건이 오류·원인·수정을 적어 둔다.
- Test stability: Stable
  - `uv run pytest`를 2회 돌렸고 둘 다 88 passed였다(test_plans.py 56개 함수).
  - 지난 메모의 테스트 공백(가짜 TTS가 바로 끝나 `Run.wait` 폴링 경로를 타지 않음)을 회귀 테스트로 메웠다: `test_card_path_survives_slow_tts_after_detail_failure`(test_plans.py:1008, POLL_SEC×2.4), `test_quiz_output_list_top_level_goes_to_summary_card`(test_plans.py:1029).
  - `_chunks` 공백 테스트는 이제 원문과 그대로 비교한다(test_plans.py:656-666).
  - 인수 기준마다 테스트가 있다(63~77분, 오답 첫 구간, 출처 쪽, SSE 단계). 30초 기준만 실제 키 실측(사람·e2e)으로 확인한다.
- Architecture boundaries: Compliant
  - ARCHITECTURE.md 지도(55~59행)와 `backend/app/` 실제 파일이 같다.
  - 백엔드 경로는 SPEC 9장의 `/auth/*`·`/materials*`·`/plans*`만 쓴다(main.py 경로 8개).
  - 프론트의 `fetch`는 `api.js` 안에만 있다.
- Code conventions: Followed
  - constants.py 밖에 `claude-`·`gpt-`·목소리 이름이 0건이다.
  - 데이터 테이블 4개(sessions·materials·plans·wrong_concepts) 모두에 `user_id`가 있다.
  - 프론트 src에 hex 색·gradient가 0건이다.
  - 진행 문구는 `VOICE_COPY`에서 읽는다.
- 메모(등급에 영향 없는 관찰):
  - 문서 minor: `doc/PRD-impl.md:313` G24 ⑩에 '요지 2~3문장'과 'TTS 450자 이하 조각'이 남아 있다. 뒤의 ⑪(4분·200자)과 DECISION이 이 값을 대신하지만, 읽는 사람이 헷갈릴 수 있다(COMPOUND의 'PRD 고치지 않음' 지시와 관련).
  - `backend/app/plans.py`가 472줄로 가장 크다(구조 이슈 4).
  - 홈 이동 분이 `mockHome.studyMinutes`(110분)에 묶여 있다(Home.jsx:26·70, PlanMaking.jsx:12). 노선 선택 시트(task13) 범위다.

### F03 · 교재 PDF 올리기·목록·삭제·검색 (Quality: A)
재평가 2026-12-09 17:40 KST (직전 17:36 평가 B → A). 직전에 지적한 시트 라운드 하드코딩·ARCHITECTURE.md 누락·가정 미기록의 수정분을 git diff·grep으로 직접 확인했다.
- Verification passing: Yes (verifier state passing, 2026-12-09 17:35 KST, loop 2, evaluator 3개 PASS, 사람 확인 17:20 실제 cnn.pdf 원문 대조·사용자 승인)
- Agent understandable: Yes (SPEC 2.2·9 용어 그대로: `/materials`, `/materials/search`, 응답 필드 `material_id`·`file_name`·`pages_total`·`pages_saved`·`pages_skipped`, 검색 `{file_name, page, unit, text}`. `backend/app/materials.py:1,14,48,50` 주석이 FR-001·PRD 9.4 G4 근거를 적고, `main.py:78` 주석이 덮어쓰기 순서를 설명. 화면 `frontend/src/screens/Materials.jsx:8`에 SPEC 절 표기)
- Test stability: Stable (`uv run pytest` 2회 모두 24 passed. task verification 기준 6개(전 쪽 저장, 빈 쪽 번호, 409, overwrite, 삭제 후 검색, 401)와 G4 보완이 `backend/tests/test_materials.py`에 각각 있음. 임베딩은 `fake_embed`(test_materials.py:15,31)로 바꿔 결정적)
- Architecture boundaries: Compliant (프론트는 `api.js`의 `api()`로만 백엔드 호출, 경로는 SPEC 9장 그대로. Chroma·PyMuPDF·bge-m3는 `backend/app/materials.py` 한 곳, HTTP·SQLite는 `main.py`·`db.py`. 화면 1개 = 파일 1개 규칙 준수)
- Code conventions: Followed (`frontend/src/index.css:263` `.sheet`가 `border-radius: var(--radius-sheet) var(--radius-sheet) 0 0`. `design/tokens.css:16` `--radius-sheet:24px`(DESIGN 2장 "시트 위쪽 24" 값), `tokens.figma-variables.json`의 `radius.sheet` 24, `doc/DESIGN.md:64`에 `--radius-sheet` 표기, PRD 9.4 G21(PRD.md:311)에 기록. grep: index.css에 `var(--` 없는 `border-radius` 0건, Materials.jsx·Settings.jsx·index.css에 hex·rgb·gradient 0건. 그 밖: `materials.user_id`(db.py), 문구 `VOICE_COPY.materials`, 해요체)
- 메모:
  - 떨어진 항목 없음.
  - ARCHITECTURE.md:45·52에 `screens/`의 `Materials`와 `backend/app/materials.py`가 들어갔다. 다만 ARCHITECTURE.md:50의 `app/main.py` 설명은 여전히 "로그인·로그아웃, /auth/login 외 모든 경로 토큰 검사"만 적혀 있어 `/materials` 4경로가 빠졌다. 폴더·모듈은 실제와 일치하므로 Architecture boundaries는 Compliant로 두고 문서 보완 minor로만 남긴다(아래 구조 이슈 1).
  - 가정 기록: PRD 9.4 G23(PRD.md:310)에 ① 목차 앞 쪽은 파일명 단원 ② 자동·실제 제목이 섞인 목차는 그대로 사용(모두 자동일 때만 무시) ③ `GET /materials` 응답 형태 ④ 삭제 확인 없음 ⑤ PDF 아님 400 ⑥ 덮어쓰기 순서·중간 실패 시 옛 교재 남음이 들어갔다. PRD 9.5 변경 이력(PRD.md:359, v0.6)에는 G23 언급이 없다(minor).
  - 이번 수정분(토큰 1개 추가와 같은 값 변수 치환, 문서)은 evaluator 3개를 다시 돌리지 않았다. 화면 값은 24px 그대로라 변화가 없다고 보지만, 확인은 make check(build 포함) 통과까지다.
  - 남은 minor(verifier 기록, 완료를 막지 않음): `AUTO_TITLE` 범위(`materials.py:15`)를 직접 검사하는 저장소 테스트 없음, 실제 bge-m3 검색 품질 테스트는 저장소에 없음(unit_tester 임시 테스트와 사람 확인만), 덮어쓰기 중 `materials.remove` 실패 시 Chroma 고아 청크 가능(`main.py:86~88`).
  - 실행 중인 백엔드가 옛 코드였던 문제는 COMPOUND.md에 기록됨. 사용자가 cnn.pdf를 다시 올리기 전까지 data/의 예전 기록은 66단원.

### F02 · 비밀번호 로그인·로그아웃 (Quality: A)
평가 2026-12-09 17:10 KST.
- Verification passing: Yes (verifier state passing, 2026-12-09 17:05 KST, loop 1, evaluator 3개 PASS, 사람 확인 17:04 완료)
- Agent understandable: Yes (SPEC 2.1·9 용어 그대로: `/auth/login`, `/auth/logout`, `sessions` 테이블, Bearer 토큰. `backend/app/main.py:31` 미들웨어 주석이 SPEC 근거를 적고, `frontend/src/api.js:1`·`db.py:6` 주석이 토큰 보관·DB 경로를 설명. ARCHITECTURE.md:45~52에 api.js·Login·db.py가 들어가 있음)
- Test stability: Stable (`uv run pytest` 2회 모두 11 passed. task verification의 4개 테스트 기준과 `/health` 삭제가 `backend/tests/test_auth.py`에 각각 있음)
- Architecture boundaries: Compliant (프론트는 `frontend/src/api.js` 한 곳에서만 백엔드를 부르고, 경로는 SPEC 9장의 `/auth/login`·`/auth/logout`. `/api` 접두어는 `frontend/vite.config.js:23~24` dev 프록시가 떼어 냄)
- Code conventions: Followed (`sessions.user_id` 있음(db.py:12), 화면 문구는 `VOICE_COPY.login`, 로고는 `APP_NAME`, 새 CSS(index.css:250~254, 글자 크기 16px·13px는 기존 index.css와 같은 방식)는 색·라운드·모션 모두 `var(--…)` 토큰, hex·gradient 0건, 문구 해요체, 비밀번호는 `APP_PASSWORD` 환경 변수)
- 메모:
  - 떨어진 항목 없음.
  - 남은 minor(verifier 기록, 완료를 막지 않음): 토큰이 없을 때 `Authorization: Bearer null`을 보냄(`frontend/src/api.js:11`), logout 204를 데코레이터와 Response에서 두 번 지정(`backend/app/main.py:56,60`), 가짜 토큰이 localStorage에 있으면 첫 보호 API 호출 전까지 홈이 보임(task3에서 실제 API 호출이 생기면 해소), 예전 서비스 워커 캐시가 지난 글꼴 파일을 요청함(e2e 콘솔 로그, 4173 preview).
  - 앱이 401을 받으면 로그인 화면으로 가는 동작(api.js:13~17)은 저장소 안 테스트가 없다. unit_tester의 저장소 밖 임시 테스트와 e2e로만 확인했다(프론트 테스트 러너는 task5 전 vitest 추가 결정).
  - 배포 시 `/api` 접두어 처리(Vercel → Railway)는 dev 프록시에만 있다. task9 범위.

### F01 · 앱 뼈대 UI (Quality: B)
재평가 2026-12-09 16:52 KST (직전 16:33 평가 D → B). 직전에 지적한 3항목의 수정분을 git diff·grep으로 직접 확인했다.
- Verification passing: Yes (verifier state passing, 2026-12-09 16:31 KST, evaluator 3개 PASS, 사람 확인 완료)
- Agent understandable: Yes (화면 파일 이름이 DESIGN 화면 이름과 맞음: Home·PlanMaking·PlanReview·Listen·Quiz·Summary·WrongNotes·Settings·Missions, 더미 값은 task 파일대로 `frontend/src/mock.js` 한 곳. 새 토큰 3개는 tokens.css 주석·doc/DESIGN.md·DECISION.md에 근거가 적혀 있음)
- Test stability: None
- Architecture boundaries: Compliant
- Code conventions: Followed
- 메모:
  - Test stability(떨어진 항목): `uv run pytest` 2회 모두 1 passed로 같지만 유일한 테스트는 `backend/tests/test_health.py`(health)다. task1 behavior 6항목을 검사하는 테스트가 저장소에 없다(unit_tester는 저장소 밖 임시 테스트로만 확인). 프론트 테스트 러너가 없고, 사용자가 vitest를 task5 전에 추가하기로 결정했다(DECISION.md "프론트 테스트 도구 vitest를 task5 전에 추가"). 결정은 있지만 지금 상태는 None이다.
  - Architecture boundaries: ARCHITECTURE.md:45~48에 `screens/`, `components/`, `mock.js`가 들어갔고(커밋 5ac0f00) 실제 `frontend/src/`(App.jsx, components/{Icon,TabBar}, constants.js, index.css, main.jsx, mock.js, screens/ 9개)와 일치한다. frontend의 백엔드 호출 0건으로 경계 문제 없음.
  - Code conventions: `frontend/src/index.css`에서 숫자 `ms`·숫자 `border-radius`·`var(--` 없는 transition/animation/radius 0건(grep). 8곳이 `var(--radius-bar)`·`var(--dur-progress)`·`var(--dur-spin)`으로 바뀌었고 값은 이전과 같다(2px·400ms·800ms, 시안 `design/prototype.html:138, 158, 161`과 동일). `sp` 클래스는 PlanReview.jsx에서 빠졌고, JSX의 정적 className 전부가 index.css에 정의돼 있다. `.nav-head`는 index.css:122에서 이미 `space-between`이라 화면은 그대로다. hex·rgb·gradient 0건, `APP_NAME`·`VOICE_COPY` 상수 사용, 해요체 유지.
  - Code conventions 판단 근거와 남은 점: 세 값은 여전히 SPEC 11장 표(라운드: 카드·버튼·타일·칩, 모션: 누름·토글·시트)에 없는 값이다. SPEC 11장이 막대 라운드·진행 막대·도는 표시(SPEC 105줄이 요구)의 값을 정하지 않은 빈칸이고, 그 빈칸을 시안 값으로 채워 토큰으로 기록했으므로 "토큰 변수만 쓴다"를 지킨 것으로 본다. 다만 AGENTS.md Project Overview는 문서로 정해지지 않은 점을 PRD 9.4에 기록하라고 하는데, 이번 해석은 DECISION.md·doc/DESIGN.md에만 있고 PRD 9.4에는 없다. 사용자가 이 기록 위치를 받아들이지 않으면 Code conventions는 Not followed(등급 C)로 바뀐다.
  - 이번 수정분(index.css 8곳, PlanReview.jsx 1곳)은 evaluator 3개를 다시 돌리지 않았다. 값이 같은 변수 치환과 정의 없는 클래스 제거라 화면 변화는 없다고 보지만, 확인은 build 통과와 빌드 CSS 안의 변수 값까지만 했다. `design/tokens.figma-variables.json`에는 `radius.bar`만 추가됐고 `dur-progress`·`dur-spin`은 없다. 이 파일에는 원래 모션 토큰(dur-press 등)이 하나도 없으므로 빠뜨린 것은 아니다.
  - 수정분 6개 파일은 아직 커밋되지 않았다.
  - 완료를 막지 않는 minor(verifier 기록): 귀 퀴즈 오답 때 정답 칸 표시 없음, 1-5 '처음부터 다시 보기' 없음, 눈 퀴즈 '다음 문제' 버튼이 3·4번 칸을 가림, 재생 버튼·O/X 칸 접근성 이름 없음, 새로고침하면 귀 모드로 돌아감.
  - 글꼴을 가변판으로 바꾼 뒤에는 evaluator 3개를 다시 돌리지 않았다(빌드와 사용자 확인만 했다).

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-09 16:33 KST · task1)

실행 이유: task1이 `frontend/src/components/`, `frontend/src/screens/` 폴더와 `mock.js`를 새로 만들었다. 2026-12-09 16:33 KST. 코드는 고치지 않았고 목록만 남긴다(다음 task나 사용자 결정으로 처리).

### 구조 이슈
1. ARCHITECTURE.md 2장과 실제 폴더가 다르다. `frontend/src/components/`(Icon, TabBar), `frontend/src/screens/`(9개 화면), `frontend/src/mock.js`가 지도에 없다.
2. 토큰 밖 라운드·모션 값이 `frontend/src/index.css`에 8곳 있다(위 F01 메모). 토큰을 추가할지, 가까운 토큰으로 바꿀지는 SPEC 11장 범위의 결정이 필요하다.
3. 안 쓰이는 클래스: `sp`(`frontend/src/screens/PlanReview.jsx:24`). CSS 정의가 없다.
4. 프론트 테스트가 저장소에 없다. 회귀를 막을 장치가 make check의 lint·build뿐이다(vitest는 task5 전에 추가하기로 결정됨).
5. 중복 코드·경계 위반은 찾지 못했다(백엔드는 `app/main.py` 하나, 프론트는 fetch·axios·`/api` 0건).

Quality Document 전체 재평가: 기능은 F01 하나뿐이라 위 결과가 전체 평가와 같다(F01: D).

후속(2026-12-09 16:52 KST, periodic 재실행 아님): 이슈 1·2·3은 수정을 확인했다(위 F01 절). 이슈 4는 그대로 있다. F01은 B로 다시 평가했다.

### harness 벤치마크 (표본: task1 1건, loop 2)

| harness | 잡은 Finding | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | minor 여러 건(`sp` 클래스, 토큰 밖 값, 라벨 위치 숫자) | 0 | 0 | 유지(위 Code conventions 근거를 제공함) |
| unit_tester | blocker·major 0, 저장소 밖 임시 테스트 11개로 behavior 근거 | 0 | 0 | 유지(인수 기준 근거 제공) |
| e2e_tester | minor(다음 문제 버튼이 칸을 가림, 접근성 이름 등) | 0 | 0 | 유지(유일한 화면 근거) |
| compound | COMPOUND.md 기록 0건(문제가 없어 생략) | 0 | 0 | **삭제 후보** |
| verifier | 사람 확인 누락을 잡아 2회 미완료 판정, 글꼴 17MB 문제 제기 | 1(가변 글꼴 변경, DECISION.md) | 사람 확인 없이 완료 선언 | 유지 |
| Makefile `agents-lines` | 실패 0회 | 0 | 0 | **삭제 후보** |
| Makefile test·lint·build | 실패 0회 | 0 | 0 | 유지(세션 시작·끝 회귀 확인 경로) |
| workflow loop 2 | generator 변경 0건에 evaluator 3개 재실행 | 0 | 0 | 이미 커밋 b54ffee(awaiting_user)로 고쳐짐 |

삭제 후보 근거와 주의: 표본이 task1 하나뿐이고 task1은 더미 화면이라 문제가 적었다. compound와 `agents-lines`의 기여 0은 이 표본에서만의 결과다. **실제 삭제는 사용자가 승인한 뒤에 한다.** 2~3개 task가 더 끝난 뒤 다시 측정하기를 권한다.

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-09 17:10 KST · task2)

실행 이유: task2가 새 모듈 `backend/app/db.py`, `frontend/src/api.js`, `frontend/src/screens/Login.jsx`를 추가했다. 코드는 고치지 않았고 목록만 남긴다.

### 구조 이슈 (누적)
1. ARCHITECTURE.md와 실제 폴더: 일치. `api.js`·`Login`·`db.py`가 ARCHITECTURE.md:45~51에 있고, task1의 `components/`·`screens/`·`mock.js`도 있다.
2. `/health` 삭제 뒤 `backend/tests/`는 `test_auth.py` 하나. 세션 테이블 스키마가 `db.py`의 `SCHEMA` 문자열 하나에 있어, task3부터 테이블이 늘면 이 문자열이 커진다. 지금은 문제 아님(관찰만).
3. `frontend/src/api.js`의 `login()`은 `api()`를 쓰지 않고 fetch를 따로 부른다(헤더 구성 중복 2곳). 로그인 401을 로그아웃 이벤트로 보내지 않으려는 의도로 보이며 작은 중복이다. 수정 여부는 다음 task·사용자 결정.
4. 프론트 테스트가 저장소에 없다(task1부터 이어짐, vitest는 task5 전에 추가하기로 결정됨). 401 → 로그인 화면 동작이 회귀 테스트 없이 남아 있다.
5. 경계 위반 없음: 프론트의 fetch는 `api.js` 2곳뿐, 백엔드 경로는 SPEC 9장의 `/auth/login`·`/auth/logout`만.

Quality Document 전체 재평가: F01 B(Test stability None, task1 이후 변화 없음 — 로그인 게이트가 앞에 붙었지만 e2e에서 task1 흐름 회귀 없음 확인), F02 A.

### harness 벤치마크 (표본: task1 loop 2 + task2 loop 1)

| harness | 잡은 Finding (task1 / task2) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | minor 여러 건 / minor(204 두 번, `Bearer null`) | task1 품질 보완 1회(토큰화) / 0 | 0 | 유지 |
| unit_tester | blocker·major 0 / 0, 임시 테스트로 401 → 로그인 화면 근거 | 0 | 0 | 유지(저장소 밖 근거가 유일한 프론트 단위 근거) |
| e2e_tester | minor / sessions·localStorage 측정, task1 회귀 확인 | 0 | 0 | 유지(인수 기준 근거 다수 제공) |
| compound | COMPOUND.md 기록 0건 / 0건 | 0 | 0 | **삭제 후보**(2개 task 연속 기여 0) |
| verifier | 사람 확인 누락 2회 잡음 / 사람 확인 대기 후 verify_only 재판정 | 1(가변 글꼴) / 0 | 사람 확인 없이 완료 선언 | 유지 |
| Makefile `agents-lines` | 실패 0회 / 0회 | 0 | 0 | **삭제 후보**(2개 task 연속 기여 0, 다만 AGENTS.md가 커질 때만 의미가 있는 경보라 조건부) |
| Makefile test·lint·build | 실패 0회 / 0회 | 0 | 0 | 유지(세션 시작·끝 회귀 경로, 비용 작음) |

삭제 후보 근거: compound와 `agents-lines`는 표본 2개 task에서 Finding·수정 기여가 0이다. 두 task 모두 evaluator가 blocker·major를 내지 않아 compound가 기록할 것이 없었던 탓도 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.**

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-09 17:36 KST · task3)

실행 이유: task3가 새 모듈 `backend/app/materials.py`와 `frontend/src/screens/Materials.jsx`를 추가했다. 코드는 고치지 않았고 목록만 남긴다.

### 구조 이슈 (누적)
1. (17:40 재확인: 대부분 해소) ARCHITECTURE.md:45·52에 `screens/`의 `Materials`와 `backend/app/materials.py`가 들어가 폴더·모듈은 실제와 일치한다. 남은 점: ARCHITECTURE.md:50 `main.py` 설명이 "로그인·로그아웃"만 적혀 있어 `/materials` 경로가 빠졌다(문서 minor).
2. (17:40 재확인: 해소) `frontend/src/index.css:263` 시트 라운드가 `var(--radius-sheet)`를 쓴다(`design/tokens.css:16`, PRD 9.4 G21). task7·13·19의 시트도 이 토큰을 쓰면 된다.
3. `backend/app/main.py`가 커지는 중이다(인증 + 교재 4경로, SQL을 직접 실행). task4부터 경로가 늘면 경로별 모듈로 나눌지 결정이 필요하다. 지금은 문제 아님(관찰만).
4. Settings.jsx와 Materials.jsx가 각각 `api('/materials')`를 부른다(목록 요약·전체 목록). 작은 중복, 지금은 문제 아님.
5. 프론트 테스트가 저장소에 없다(task1부터, vitest는 task5 전에 추가하기로 결정됨). 업로드 409 → 시트 → overwrite 흐름은 e2e로만 확인.
6. 경계 위반 없음: 프론트의 fetch는 `api.js` 안에만 있고, 백엔드 경로는 SPEC 9장의 `/auth/*`·`/materials*`만.
7. 안 쓰이는 파일 없음. `mock.js`의 `rows.materials`는 이번에 제거돼 실제 API 값으로 바뀜.

Quality Document 전체 재평가: F01 B(변화 없음, Test stability None), F02 A(변화 없음 — task3가 `api.js`에 FormData 분기를 넣었지만 24 passed·e2e 재로그인 확인), F03 B → 17:40 재평가 A(구조 이슈 1·2 수정 확인, 위 F03 절).

### harness 벤치마크 (표본: task1 loop 2 + task2 loop 1 + task3 loop 2)

| harness | 잡은 Finding (task3) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | minor 5건(r24 토큰, 가정 PRD 9.4 미기록, 고아 청크, bge-m3 회귀 테스트 없음, 삭제 확인 없음) | 0 | 0 | 유지(위 Code conventions 근거) |
| unit_tester | 임시 실제 bge-m3 테스트, 회차 2 G4 가정 임시 테스트 9건 | 0 | 0 | 유지(검색 품질의 유일한 자동 근거) |
| e2e_tester | :8000 백엔드가 옛 코드임을 발견(환경 minor), 시나리오 7·8로 G4 수정 확인 | COMPOUND 기록 1건, :8001 별도 검증 | 옛 서버로 사람 확인을 다시 했다면 66단원이 그대로 보였을 것 | 유지 |
| compound | 처음으로 기록 2건(자동 목차, 옛 백엔드) | 다음 task 안내(재시작 단계, 실제 도구 형태 테스트 데이터) | 해당 없음 | **삭제 후보에서 제외**(task3에서 기여 생김) |
| verifier | 회차 1에서 사람 확인 없이 완료하지 않고 `active` 유지 | 사람 확인 → 66단원 문제 발견 → G4 보완 수정·테스트 | 66쪽 강의가 66단원인 채로 passing | 유지(이번 task 최대 기여) |
| Makefile `agents-lines` | 실패 0회(3개 task 연속, AGENTS.md 93줄) | 0 | 0 | **삭제 후보**(조건부: AGENTS.md가 100줄에 가까워지는 중이라 곧 의미가 생길 수 있음) |
| Makefile test·lint·build | 실패 0회 | 0 | 0 | 유지(세션 시작·끝 회귀 경로) |

삭제 후보 근거: `agents-lines`만 3개 task에서 Finding·수정 기여 0이다. 다만 AGENTS.md가 93줄로 한도(100)에 7줄 남아, 다음 규칙 추가 때 처음으로 작동할 가능성이 높다. compound는 task3에서 기록 2건을 남겨 후보에서 뺐다. **실제 삭제는 사용자가 승인한 뒤에 한다.**

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-09 21:34 KST · task4)

실행 이유: task4가 새 모듈 `backend/app/constants.py`·`llm.py`·`plans.py`·`tools.py`·`tts.py`를 추가했다. 코드는 고치지 않았고 목록만 남긴다(다음 task나 사용자 결정으로).

### 구조 이슈 (누적)
1. ARCHITECTURE.md와 실제 폴더: 일치. `backend/app/` 9개 파일(`__init__` 포함)이 모두 지도에 있고, `main.py` 설명에 `/materials`·`/plans`가 들어가 task3 구조 이슈 1(문서 minor)도 해소됐다.
2. `backend/app/tts.py:20` `_chunks`가 문장 사이 공백·줄바꿈을 지운다. 이를 검사하는 테스트(`backend/tests/test_plans.py:652`)가 공백을 지우고 비교해 놓친다. task4 안의 minor로, task4를 다시 돌릴 때 같이 고친다.
3. 생성 시간 119.6초 중 약 110초가 `plans.py`·`llm.py`의 LLM 도구 루프(오답 → 검색 → save_plan 왕복)다. 구조 결정(계획 JSON과 첫 구간 스크립트 분리 등)이 필요할 수 있다. 사용자 결정 대기(REPORT.md task4).
4. `backend/app/plans.py`가 339줄로 가장 크다(SSE·검사·저장·대체 카드·TTS·취소). 지금은 `Run` 클래스 안에서 절로 나뉘어 읽을 수 있다. 관찰만. `main.py`(157줄, 인증·교재·계획 경로)도 task3에서 적은 대로 계속 커진다.
5. 홈 이동 분이 아직 `mockHome.studyMinutes`(110분)에 묶여 있다(`frontend/src/screens/Home.jsx:26`, `PlanMaking.jsx:12`). 그래서 70분 계획은 e2e로 만들 수 없고 사람 확인으로만 가능하다. 시간 입력은 노선·자동 모드 task 범위라 지금은 의도된 상태다.
6. e2e·사람 확인에서 실제 키로 만든 계획 mp3 2개(약 9.8MB, `data/audio/`)와 plans 행이 `data/`에 쌓였다. `data/`는 실사용 기록이라 cleaner가 지우지 않는다. 필요하면 사용자가 정리한다.
7. 프론트 테스트가 저장소에 없다(task1부터, vitest는 task5 전에 추가하기로 결정됨. `frontend/package.json`에 아직 없음). SSE 단계 화면·취소 흐름은 e2e로만 확인.
8. 경계 위반 없음: 프론트의 fetch는 `api.js` 안에만 있고, 백엔드 경로는 SPEC 9장의 `/auth/*`·`/materials*`·`/plans*`만. 모델 이름·목소리는 `constants.py` 밖에 0건.
9. 안 쓰이는 파일 없음.

Quality Document 전체 재평가: F01 B(변화 없음, Test stability None — 이번 task가 Home·PlanMaking·PlanReview를 실제 값으로 바꿨지만 e2e에서 task1 흐름 회귀 없음), F02 A(변화 없음, `api.js`에 SSE용 `signal` 분기 추가, test_auth 통과), F03 A(변화 없음, `search_materials` 도구가 같은 Chroma 검색을 쓰고 test_materials 통과), F04 D(Verification No).

### harness 벤치마크 (표본: task1 loop 2 + task2 loop 1 + task3 loop 2 + task4 loop 3)

근거: COMPOUND.md task4 기록 5건, REPORT.md task4 중단 사유, task4.md evidence.

| harness | 잡은 Finding (task4) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | major 1(회차 1: 모든 구간 길이 검사 → SPEC 4.1과 충돌), minor 1(회차 3: `_chunks` 공백) | G24 ⑧ 기록·`check_plan` 첫 구간만 검사·테스트 추가 | PRD 9.4에 기록되지 않은 해석이 그대로 남음 | 유지 |
| unit_tester | major 1(회차 1: `list_units` 형식 불일치 → 다음 단원이 늘 첫 단원), minor 1(`_chunks` 공백) | `tools.py` 비교 수정·`test_next_unit_follows_units_saved_by_save_plan` | 오답 없을 때 늘 첫 단원 계획 | 유지 |
| e2e_tester | major 3(회차 1: 263.7초, 계획 확인 마지막 행 가림 / 회차 2: TTS 2000토큰 400), minor 2(119.6초, 링크 없음) | `PlanReview.jsx` .scroll, `tts.py` MAX_INPUT 1500·테스트, 30초 미충족을 판정에 반영 | 첫 구간 mp3 늘 실패, 화면 가림, 시간 기준 미측정 | 유지(이번 task 최대 기여 — 실제 키 측정이 가짜 LLM 테스트로는 안 잡히는 문제를 잡음) |
| compound | 기록 5건(위 Finding 모두) | 각 기록에 다음 task 규칙(외부 API 글자·토큰 상한 확인, 저장 함수로 테스트 데이터 만들기 등) | 해당 없음 | 유지 |
| verifier | 3 evaluator PASS인데 인수 기준(30초)·사람 확인 미충족을 잡아 passing 대신 blocked | 사용자 결정 목록(awaiting) 작성 | evaluator PASS만으로 완료 선언 | 유지 |
| workflow 3 loop 제한 | loop 3에서 멈추고 사용자 결정으로 넘김 | 0(LLM 루프 시간은 loop로 줄지 않음) | 4회차 이상 같은 방향 반복 | 유지 |
| Makefile `agents-lines` | 실패 0회(4개 task 연속, AGENTS.md 93줄 그대로) | 0 | 0 | **삭제 후보**(조건부, 아래) |
| Makefile test·lint·build | 실패 0회 | 0 | 0 | 유지(세션 시작·끝 회귀 경로, 비용 작음. task4는 62 tests로 커져 회귀 가치가 늘었다) |
| AGENTS 규칙 "문서로 정해지지 않는 점은 PRD 9.4에 기록" | 회차 1에서 지켜지지 않아 static_reviewer가 major로 잡음 | G24 기록 | — | 유지(규칙이 있어 Finding 근거가 됨) |

삭제 후보 근거: `agents-lines`만 4개 task(loop 합 8)에서 Finding·수정 기여 0이다. AGENTS.md는 task3 이후 93줄에서 늘지 않았다. 다만 한도 근처의 경보라 규칙이 추가될 때 처음 작동한다. 비용(wc 한 번)도 거의 없다. 지우지 않고 두는 쪽도 근거가 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.** 나머지 harness는 task4에서 모두 Finding이나 수정에 기여했다.

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-09 22:50 KST · task4 passing)

실행 이유: task4 전체 변경(`origin/main...HEAD`)이 새 모듈 `backend/app/constants.py`·`llm.py`·`plans.py`·`tools.py`·`tts.py`를 추가했다. 21:34 평가 뒤 loop가 더 돌아 task4가 passing이 되어서 다시 평가한다. Must는 아직 모두 passing이 아니다(task1~4만 passing). 코드는 고치지 않고 목록만 남긴다.

### 구조 이슈 (누적, 21:34 목록 갱신)
1. ARCHITECTURE.md와 실제 폴더: 일치한다. `backend/app/` 10개 파일이 모두 지도(ARCHITECTURE.md 55~59행 등)에 있다. `frontend/src/screens/` 11개도 48행 목록과 같다.
2. (해소) `tts.py` `_chunks` 공백 문제: 이제 문장 뒤 공백을 그대로 두고, 테스트도 원문과 그대로 비교한다(test_plans.py:656-666).
3. (해소, 사용자 수용) 생성 시간 병목: 30초 구조(개요 → 첫 구간 글·퀴즈 동시, TTS 조각 동시)로 8회 중 7회 30초 이내. 여유는 1~2초뿐이라 API 속도가 느리면 넘을 수 있다(관찰).
4. `backend/app/plans.py`가 472줄로 계속 커지고 있다(339 → 469 → 472). 실패 경로(정리 카드)와 공유 상태(`run.jobs`)가 섞여 task4 blocker가 생겼던 자리다. 지금은 회귀 테스트가 막고 있다. task5(나머지 구간 스크립트·mp3를 듣는 동안 만들기)가 이 파일을 더 키울 가능성이 높다. 나눌지는 사용자·다음 task가 결정한다.
5. 홈 이동 분이 `mockHome.studyMinutes`(110분)에 묶여 있다(Home.jsx:26·70, PlanMaking.jsx:12). 노선 선택 시트(task13, 지금 blocked) 범위다.
6. `data/`에 실측으로 만든 계획 행과 mp3가 쌓여 있다. 실사용 기록이라 cleaner는 지우지 않는다.
7. 프론트 테스트가 저장소에 없다(vitest는 task5 전에 추가하기로 결정. `frontend/package.json`에 아직 없음).
8. 문서 중복·불일치(minor): `doc/PRD-impl.md:313` G24 ⑩의 옛 값('요지 2~3문장', 'TTS 450자 조각')이 ⑪·DECISION과 다르다. 작업 트리에서 `PRD.md`가 `doc/PRD-impl.md`로 옮겨졌고 새 `PRD.md`는 git이 추적하지 않는다. ARCHITECTURE.md도 같이 바뀌어 있는데, 이 이동이 의도된 것인지 커밋 전에 메인 세션이 확인해야 한다.
9. 경계 위반 없음: 프론트 `fetch`는 `api.js`에만, 백엔드 경로는 SPEC 9장 것만, 모델·목소리 이름은 `constants.py`에만 있다.
10. 안 쓰이는 파일: 없음.
11. e2e 로그인 수단이 없다(harness 구조 이슈). 비밀 파일 읽기가 막혀 있어 e2e_tester가 UI 시나리오를 돌리지 못한다. 이 상태로는 task9 이후 e2e 게이트가 계속 사람 확인에 의존하게 된다. 사용자 결정이 필요하다(COMPOUND.md task4 첫 항목).

Quality Document 전체 재평가: F01 B(변화 없음, Test stability None — 프론트 테스트 없음), F02 A(변화 없음, test_auth 통과), F03 A(변화 없음, test_materials 통과), F04 D → A(verifier passing, 지난 blocker·minor 수정과 회귀 테스트 확인).

### harness 벤치마크 (표본: task1 loop 2 + task2 loop 1 + task3 loop 2 + task4 loop 3 + 추가 loop)

근거: COMPOUND.md task4 기록 13건, REPORT.md task4 절, task4.md evidence, 21:34 표.

| harness | 잡은 Finding (task4 추가 loop) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | blocker 1(`run.jobs` 카드 경로, 임시 테스트로 재현), minor 2(task 문구 불일치, 요지 테스트가 문구만 봄) | `plans.py:426`, 회귀 테스트, task4.md:18 문구 | 실서비스에서 정리 카드 경로가 매번 `generation_failed` | 유지(이번 loop 최대 기여) |
| unit_tester | minor 1(최상위 list 퀴즈), 고친 코드를 HEAD와 비교해 실패 → 통과 확인, 변형 8가지 임시 확인 | `plans.py:270-271`, 회귀 테스트 | 퀴즈 형식 오류가 정리 카드 대신 실패로 빠짐 | 유지 |
| e2e_tester | 30초 실측(3회), API 시나리오 PASS. UI 시나리오는 환경 문제로 못 돌림 | 30초 결과를 판정 근거로 씀 | 실제 키 시간 기준 미측정 | 유지(단, 로그인 수단 문제 — 구조 이슈 11) |
| compound | 기록 13건(재발 표시 1건 포함) | 각 기록에 다음 규칙(옛 값 grep, 폴링보다 느린 가짜 호출 등) | 해당 없음 | 유지 |
| verifier | 사용자 결정 4가지를 받기 전까지 passing을 미룸, 받은 뒤 passing | awaiting 목록 | evaluator 결과만으로 완료 선언 | 유지 |
| workflow 3 loop 제한 | loop 3에서 멈춰 사용자 결정(30초 수용, 추가 loop)으로 넘김 | 추가 loop로 blocker 해결 | 같은 방향 반복 | 유지 |
| Makefile `agents-lines` | 실패 0회(task1~4, AGENTS.md 93줄 그대로) | 0 | 0 | **삭제 후보**(조건부) |
| Makefile test·lint·build | 실패 0회 | 0 | 0 | 유지(88 tests 회귀 경로, 세션 시작·끝 일관성) |
| AGENTS 규칙 "PRD 9.4에 기록" | 추가 loop의 해석(요지 한 문장, 4분 상한)이 9.4·DECISION에 기록됨 | G24 ⑪ | — | 유지 |

삭제 후보 근거: `agents-lines`만 task1~4(loop 합 8 이상)에서 Finding·수정 기여가 0이다. AGENTS.md는 작업 트리에서도 93줄이다. 다만 한도 근처의 경보라 규칙이 추가될 때 처음 작동한다. 비용(wc 한 번)도 거의 없어 그대로 두는 쪽도 근거가 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.** 나머지 harness는 task4에서 모두 Finding이나 수정에 기여했다.

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-10 00:08 KST · task5 passing)

실행 이유: task5가 `frontend/src/`에 새 모듈 `player.js`(+ `player.test.js`)를 추가했다. Must는 아직 모두 passing이 아니다(task1~5·9 passing, task6·7·10 not_started, task8 blocked). 코드는 고치지 않고 목록만 남긴다.

### 구조 이슈 (누적, 2026-12-09 22:50 목록 갱신)
1. (새) ARCHITECTURE.md와 실제 폴더 불일치: ARCHITECTURE.md:47 `frontend/src/` 설명에 `player.js`·`player.test.js`가 없고, :32 Makefile 설명이 "AGENTS 100줄 + pytest + lint + build"로 vitest(`npm test`)가 빠져 있다. :60 `tests/ pytest`만 있고 프론트 테스트 위치가 없다. `backend/app/` 10개 파일과 `screens/` 11개는 지도와 같다.
2. `backend/app/plans.py`가 577줄로 계속 커진다(339 → 472 → 577). 계획 만들기(SSE)와 나머지 구간 채우기(스레드·`_filling`·`_failed` 모듈 전역 상태)가 한 파일에 있다. task6(퀴즈 음성)이 `PLAYABLE`·채우기 절을 다시 건드릴 가능성이 높다. 나눌지는 사용자·다음 task가 결정한다.
3. (새) 중복: `PLAYABLE = listen·summary`가 backend/app/plans.py:450과 frontend/src/player.js:5에 같은 값으로 있다. 퀴즈 음성을 넣을 때 둘을 함께 바꿔야 한다.
4. (새) `plans._failed`(plans.py:453)가 서버 프로세스 동안 계획마다 쌓이고 지워지지 않는다(evaluator minor). 사용자 1명이라 영향은 작다.
5. `frontend/src/screens/Listen.jsx` 361줄. 순수 로직은 player.js로 뺐고 나머지는 오디오·Media Session·폴링 효과다. 관찰만.
6. 홈 이동 분이 `mockHome.studyMinutes`에 묶여 있다(task13 blocked 범위, 변화 없음).
7. `data/`에 실측 계획 행·mp3가 쌓여 있다. 실사용 기록이라 cleaner는 지우지 않는다.
8. (해소) 프론트 테스트 없음: vitest가 들어왔고 Makefile test에 `npm test`가 추가됐다. 다만 화면 컴포넌트 테스트는 없고 순수 함수만이다(DEC-052).
9. (해소) e2e 로그인 수단 없음: DEC-062 임시 서버 방식으로 task5 e2e가 로그인 뒤 시나리오와 task1~4·9 회귀를 돌렸다(COMPOUND.md Task5 항목).
10. 경계 위반 없음: 프론트 `fetch`는 `api.js`에만, 백엔드 경로는 SPEC 9장 것만(`/audio/{audio_id}`는 9장 339행), 모델·목소리 이름은 `constants.py`에만.
11. 안 쓰이는 파일: 없음.

Quality Document 전체 재평가: F01 B(변화 없음 — vitest가 생겼지만 task1 behavior를 검사하는 테스트는 여전히 없어 Test stability None), F02 A(test_auth 통과, /audio도 인증 뒤), F03 A(test_materials 통과, `_source_texts`가 같은 Chroma 컬렉션을 user_id로 읽음), F04 A(test_plans 통과, GET /plans/{id}에 채우기 시작 한 줄 추가), F09 A(test_deploy 통과, 4054a6c 재배포 401/200 확인), F05 A(새로 평가).

### harness 벤치마크 (표본: task1 loop 2 + task2 loop 1 + task3 loop 2 + task4 loop 3+ + task9 loop 3 + task5 loop 1)

근거: REPORT.md task5 절, task5.md evidence(evaluator Verdict·minor 목록), COMPOUND.md Task5 기록 1건.

| harness | 잡은 Finding (task5) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | minor 2 | 0(고치지 않음) | 없음 | 유지(task4에서 blocker 기여, 이번은 minor만) |
| unit_tester | minor 4(_failed 증가, 경계값 테스트 등) | 0 | 없음 | 유지 |
| e2e_tester | minor 4, 시나리오 21개 + 회귀 측정값(currentTime·playbackRate·Blob src·끊김 복원·speechSynthesis 대체) | 0(판정 근거) | 실제 재생·속도·끊김 동작 미측정 | 유지(DEC-062로 로그인 문제가 풀려 처음으로 UI 시나리오를 다 돌림) |
| compound | 기록 1건(e2e 로그인 해결) | 다음 task e2e 절차 | 해당 없음 | 유지 |
| verifier | evaluator 3 PASS인데 FR-003 ② 대조표 없음·사람 확인 2건을 잡아 passing을 미룸 | 사용자 결정(② task10 이관)·사람 확인 수행 | evaluator PASS만으로 완료 선언 | 유지 |
| workflow 3 loop 제한 | 작동 안 함(loop 1) | 0 | 0 | 유지(task4·9에서 기여) |
| Makefile `agents-lines` | 실패 0회(task1~5·9, AGENTS.md 93줄) | 0 | 0 | **삭제 후보**(조건부, 아래) |
| Makefile test(pytest + 새 vitest)·lint·build | 실패 0회 | 0 | 0 | 유지(109 + 11 tests 회귀 경로, 비용 작음) |
| AGENTS 규칙 "폴더·문서 추가 시 ARCHITECTURE.md 같은 커밋에서 고침" | 이번 task에서 player.js가 지도에 안 들어감(구조 이슈 1). 어떤 harness도 잡지 못함 | 0 | — | 유지하되 검사 수단 없음(static_reviewer가 ARCHITECTURE 대조를 하지 않음 — 관찰) |

삭제 후보 근거: `agents-lines`는 task1~5·9(loop 합 12 이상) 동안 Finding·수정 기여가 0이다. AGENTS.md는 93줄에서 늘지 않았다. 다만 한도 근처 경보라 규칙이 늘 때 처음 작동하고 비용(wc 한 번)이 거의 없어 두는 쪽도 근거가 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.** 나머지 harness는 최근 task들에서 Finding·수정·판정 근거에 기여했다.

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-10 10:48 KST · task6 passing)

실행 이유: task6가 `backend/app/quiz.py`, `frontend/src/quiz.js`·`media.js`·`pwa.js`·`update.js`(+ 테스트 2개)를 새로 추가했고 `mock.js`에서 퀴즈 더미를 뺐다. Must는 아직 모두 passing이 아니다(task1~6·9 passing, task7·8·10 not_started). 코드는 고치지 않고 목록만 남긴다.

### 구조 이슈 (누적, 2026-12-10 00:08 목록 갱신)
1. (해소) ARCHITECTURE.md와 실제 폴더 불일치: 지금은 `backend/app/` 11개 파일, `frontend/src/` 모듈 9개(테스트 3개 포함), `screens/` 11개, Makefile 설명(vitest 포함)이 지도와 같다. task6 새 모듈 5개도 같은 작업 트리 안에서 지도에 들어갔다.
2. `backend/app/plans.py`가 계속 커진다(339 → 472 → 577 → 620줄). 이번에는 퀴즈 음성 채우기(`QUIZ_PARTS`, plans.py:534)가 같은 채우기 절에 들어왔다. 채점·답 기록은 `quiz.py`로 따로 뺐다. 나눌지는 사용자·다음 task가 결정한다.
3. (부분 해소) `PLAYABLE` 중복: 프론트는 `player.js:5` 한 곳에서 export하고 quiz.js·Listen.jsx가 import한다. 백엔드 `plans.py:450`과 값이 둘인 상태는 그대로다(런타임이 달라 공유 불가). 퀴즈 구간은 둘 다 PLAYABLE에 넣지 않고 따로 다룬다(일치).
4. `plans._failed`(plans.py:454)가 서버 프로세스 동안 계획마다 쌓인다. 이번에 퀴즈 음성 키도 같은 dict에 쌓인다. 사용자 1명이라 영향은 작다.
5. (새) 화면 파일 크기: `screens/Quiz.jsx` 411줄, `Listen.jsx` 361줄. 순수 로직은 quiz.js·player.js로 뺐고 남은 것은 오디오·타이머·Pointer Events 효과다. 공통 `<audio>`·효과음은 `media.js`로 묶였다(중복 제거). 관찰만.
6. (새) 연결 코드 테스트 공백: `pwa.js`(등록·onNeedReload·visibilitychange)와 Quiz.jsx의 `mark=` 연결은 저장소 테스트가 없다. 순수 함수만 테스트한다(COMPOUND Task6 두 항목이 같은 패턴으로 재발 기록).
7. (새) 기기 음성용 글 `${i + 1}번, ${c}.`가 `frontend/src/quiz.js:21`에 직접 있다(상수 밖 한글). 위 F06 메모.
8. 홈 이동 분·연속 기록이 `mockHome`에, 오답 노트가 `mockWrong`·`MOCK_PLAN_ID`에 묶여 있다(Home.jsx:3, WrongNotes.jsx:2). task7(오답 노트)·task13(blocked)·task15 범위.
9. `data/`에 실측 계획 행·mp3·answers 기록이 쌓여 있다. 실사용 기록이라 cleaner는 지우지 않는다.
10. 경계 위반 없음: 프론트 `fetch`는 `api.js`에만, 백엔드 경로는 SPEC 9장 것만(`/plans/{id}/answers`는 9장 344행), 모델·목소리 이름은 `constants.py`에만.
11. 안 쓰이는 파일: 없음(`mock.js`는 Home·WrongNotes가 아직 씀).

Quality Document 전체 재평가: F01 B(변화 없음 — task1 behavior를 검사하는 테스트 없음, Test stability None. App.jsx·main.jsx가 바뀌었지만 e2e 회차 3에서 task1~5·9 회귀 PASS), F02 A(test_auth 통과, answers도 인증 뒤. 로그인 화면이 DEC-069 "안전한 화면"이 됐다), F03 A(변화 없음, test_materials 통과), F04 A(test_plans 통과, 퀴즈 음성 채우기가 plans.py에 추가됐지만 회귀 없음), F09 A(test_deploy 통과, 10:45 Vercel 운영 배포에 sw.js skipWaiting·clientsClaim), F05 A(test_audio·player.test 통과, Listen.jsx가 media.js 공통 audio로 바뀌었고 e2e 회귀 PASS), F06 A(새로 평가).

### harness 벤치마크 (표본: task1 loop 2 + task2 loop 1 + task3 loop 2 + task4 loop 3+ + task9 loop 3 + task5 loop 1 + task6 loop 3)

근거: REPORT.md task6 절, task6.md evidence(회차 1~3 evaluator·verifier 기록), COMPOUND.md Task6 기록 4건.

| harness | 잡은 Finding (task6) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | 회차 1 major 1(귀 모드 오답 뒤 정답 반쪽 "정답" 없음), minor 1(.half-n 64px DEC 없음) | 2(markedRight 공통 함수, DEC-066 근거 기록) | 귀 모드 "정답" 표시 누락 | 유지 |
| unit_tester | minor 2(Quiz.jsx `mark=` 연결 미검사, pwa.js 연결 미검사), 임시 테스트 8개로 연결 확인 | 0(고치지 않음, COMPOUND 기록) | 없음 | 유지 |
| e2e_tester | 회차 1 major 1(위와 같은 항목, 스크린샷 근거), 회차 3 새 버전 반영 흐름, 11:05 눈 모드 4칸 집중 시나리오(사람 확인 대체) | 1 + 판정 근거 | 귀 모드 "정답" 누락, FR-004 ④ 4칸 근거 없음 | 유지 |
| compound | 기록 4건(옛 버전 캐시, 연결 코드 테스트 공백 재발, 정답 표시 누락, 단계 밖 크기) | 다음 task 절차(사람 확인 전 번들 버전 확인, 연결 코드 vitest) | 해당 없음 | 유지 |
| verifier | 00:40·10:25 두 번 passing을 미룸(글자 수 측정표로 "안팎" 결정 요청, 아이폰 사람 확인 실패·미배포 코드) | DEC-067·068 결정, 원인 진단, loop 3 수정 | 옛 캐시로 터치 실패인 채 완료 선언, 길이 기준 미판정 | 유지 |
| workflow 3 loop 제한 | loop 3까지 사용, 3회차에 사용자 확인으로 마무리 | 판정 시점 통제 | 0 | 유지 |
| Makefile `agents-lines` | 실패 0회(task1~6·9, AGENTS.md 93줄) | 0 | 0 | **삭제 후보**(조건부, 아래) |
| Makefile test(pytest + vitest)·lint·build | 실패 0회 | 0 | 0 | 유지(135 + 37 tests 회귀 경로, 비용 작음) |
| AGENTS 규칙 "폴더·문서 추가 시 ARCHITECTURE.md 같은 커밋에서 고침" | 이번 task는 새 모듈 5개가 모두 지도에 들어감(00:08 관찰과 달리 지켜짐) | 지도 일치 | — | 유지 |

삭제 후보 근거: `agents-lines`는 task1~6·9(loop 합 15 이상) 동안 Finding·수정 기여가 0이다. AGENTS.md는 93줄에서 늘지 않았다. 다만 한도 근처 경보라 규칙이 늘 때 처음 작동하고 비용(wc 한 번)이 거의 없어 두는 쪽도 근거가 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.** 나머지 harness는 task6에서 Finding·수정·판정 근거에 기여했다.

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-10 12:02 KST · task7 passing)

실행 이유: task7이 `backend/app/summary.py`와 `frontend/src/summary.js`(+ 테스트 3개)를 새로 추가했고, `mock.js`에서 정리 카드·오답 노트 더미(`MOCK_PLAN_ID`·`mockSummary`·`mockWrong`)를 뺐다. Must는 아직 모두 passing이 아니다(task8·10 not_started). 코드는 고치지 않고 목록만 남긴다.

### 구조 이슈 (누적, 2026-12-10 10:48 목록 갱신)
1. (유지 해소) ARCHITECTURE.md와 실제 폴더: `backend/app/` 11개 파일, `frontend/src/` 순수 로직 모듈(player·quiz·summary·update·pwa·media·mock)과 테스트 4개가 지도와 같다. 새 경로 `/plans/{id}/finish`·`/wrong-concepts`도 main.py 설명에 들어갔다.
2. `backend/app/plans.py` 620줄(변화 없음). 이번 task는 정리 카드를 `summary.py`로 따로 뺐다. 나눌지는 사용자·다음 task가 결정한다.
3. `PLAYABLE` 백엔드·프론트 두 값(변화 없음, 런타임이 달라 공유 불가).
4. `plans._failed` 누적(변화 없음).
5. 화면 파일 크기: `Quiz.jsx` 411줄, `Listen.jsx` 373줄(361 → 373, `finish(at, sec)` 추가). 관찰만.
6. 연결 코드 테스트 공백: `pwa.js`, Quiz.jsx `mark=` 연결(task6)에 더해 이번에는 Summary.jsx 빈 목록 렌더(`learnedNone`)도 단위 테스트가 없다. e2e 스크린샷으로만 확인했다.
7. `frontend/src/quiz.js:21` 기기 음성 글 직접 작성(변화 없음).
8. (부분 해소) mock 의존: 오답 노트·정리 카드는 실제 API로 바뀌었다. 남은 것은 `mockHome`(Home.jsx:3, PlanMaking.jsx:4), `mockSettings`·`mockVoices`(Settings.jsx:4). task13·15·18 범위.
9. (새) 안 쓰이는 export: `frontend/src/mock.js`의 `mockTrip`을 어느 파일도 import하지 않는다(main 브랜치에서도 같음, task7 이전부터). 삭제 여부는 사용자 결정.
10. (새) 작은 중복: 응답 JSON 검사 helper(`summary.js:18`, `WrongNotes.jsx:16`). 60초 기준 숫자 두 번(`summary.py:62·73`). `/wrong-concepts` SQL은 main.py 경로 함수 안에 있다. 다른 경로는 모듈 함수(quiz·summary·materials)를 부르는데 이것만 예외다. 경계 위반은 아니고 관찰만.
11. `data/` 실사용 기록 누적(cleaner는 지우지 않음).
12. 경계 위반 없음: 프론트 `fetch`는 `api.js`에만, 백엔드 새 경로 2개는 SPEC 9장 345·346행, 모델 이름은 `constants.py`·`llm.py`에만.

Quality Document 전체 재평가: F01 B(변화 없음, Test stability None). F02 A(finish·wrong-concepts도 인증 뒤, test_auth 통과). F03 A(변화 없음). F04 A(test_plans 통과, 다음 계획 첫 구간 연결은 기존 도구 `get_wrong_concepts`를 그대로 씀). F09 A(test_deploy 통과, 11:30 배포 버전이 아이폰에 자동 반영됨, DEC-068 실기기 확인). F05 A(Listen.jsx가 stop → finish(at, sec)로 바뀌었고 e2e 회귀 PASS, player.test 통과). F06 A(quiz.py에 연속 맞힘 +1이 추가됐지만 test_answers 통과). F07 A(새로 평가).

### harness 벤치마크 (표본: task1~6·9 + task7 loop 2)

근거: REPORT.md task7 절, task7.md evidence(loop 1·2 evaluator·verifier 기록), COMPOUND.md Task7 기록 1건.

| harness | 잡은 Finding (task7) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | loop 1 minor 2, loop 2 minor 3(들여쓰기, played_sec 상한, learnedNone 문구) | 0(모두 minor, 고치지 않음) | 없음 | 유지(task6까지 major 기여, 이번 기여는 0) |
| unit_tester | loop 1 minor 3, loop 2 minor 2(상한 없음 36000초 → 600분, 빈 목록 렌더 테스트 없음) | 0 | 없음 | 유지 |
| e2e_tester | loop 1 시나리오 12개(연속 1/2·빈 목록·다시 열기 근거), loop 2 66초·32초 재현 스크린샷 | 판정 근거(FR-005 ② 충족 근거) | ② 브라우저 근거 없음 | 유지 |
| 사람 확인(실기기, AGENTS 검증 규칙) | loop 1 세 evaluator가 모두 PASS였는데 11:19 아이폰에서 "0분·배운 3가지 칸 없음" 발견 | loop 2 전체(DEC-076, played_sec) | FR-005 ③ 중간 종료 경로 실패 | 유지(이번 task의 유일한 결함 발견 경로) |
| compound | 기록 1건(진행 중 단위를 요청·규칙에 처음부터 넣기, 빈 목록에도 제목 유지) | 다음 task 절차 | 해당 없음 | 유지 |
| verifier | 10:50·11:22 두 번 passing을 미룸(사람 확인 대기) | 사람 확인 실패를 loop 2로 연결 | 0분 카드인 채 완료 선언 | 유지 |
| workflow 3 loop 제한 | loop 2에 끝남 | 0 | 0 | 유지 |
| Makefile `agents-lines` | 실패 0회(task1~7, AGENTS.md 93줄) | 0 | 0 | **삭제 후보**(조건부, 10:48 근거와 같음) |
| Makefile test·lint·build | 실패 0회(173 + 51 tests) | 0 | 0 | 유지(회귀 경로, 비용 작음) |
| AGENTS 규칙 "ARCHITECTURE.md 같은 커밋에서 고침" | 새 모듈 2개·경로 2개 모두 지도에 들어감 | 지도 일치 | — | 유지 |

삭제 후보 근거: `agents-lines`는 task1~7(loop 합 17 이상) 동안 Finding·수정 기여가 0이다. 비용은 거의 없고 규칙이 늘 때 처음 작동하는 경보라 두는 쪽도 근거가 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.** 관찰: task7에서는 evaluator 3개의 Finding이 모두 minor였고 고친 것이 없다. 결함은 사람 확인이 잡았다. 한 task 표본이라 삭제 후보로 올리지 않는다. 다만 e2e 시나리오에 "도중 멈춤·경계값"이 없었던 점은 COMPOUND Task7에 절차로 남아 있다.

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-10 14:06 KST · task10 passing)

실행 이유: task10이 `frontend/src/remote.js`·`remote.test.js`를 새로 추가했다. `media.js`에는 두 번째 `<audio>`가 생겼다. Must는 아직 모두 passing이 아니다(task8은 별도 브랜치에서 active). 코드는 고치지 않고 목록만 남긴다.

### 구조 이슈 (누적, 2026-12-10 12:02 목록 갱신)
1. (유지 해소) ARCHITECTURE.md와 실제 폴더가 같다. `backend/app/` 11개 파일, `frontend/src/` 순수 로직 모듈(player·quiz·remote·summary·update·pwa·media·mock)과 테스트 5개. remote.js 줄과 media.js 설명이 같은 커밋에 들어갔다.
2. `backend/app/plans.py` 620줄(변화 없음).
3. `PLAYABLE` 백엔드·프론트 두 값(변화 없음).
4. `plans._failed` 누적(변화 없음).
5. 화면 파일 크기: `Quiz.jsx` 411 → 475줄(잠금화면·이어폰·끊김 처리 연결), `Listen.jsx` 373줄. 순수 로직은 remote.js로 뺐지만 연결 코드가 화면에 남았다. 나눌지는 사용자·다음 task가 결정한다.
6. 연결 코드 테스트 공백이 커졌다. `pwa.js`, Quiz.jsx `mark=`(task6), Summary.jsx 빈 목록(task7)에 더해 Quiz.jsx `open()`의 bedCut·`onPlay`의 ownPause 해제(task10)도 단위 테스트가 없고 e2e로만 확인했다. COMPOUND Task10에 기록돼 있다.
7. `frontend/src/quiz.js:21` 기기 음성 글 직접 작성(변화 없음).
8. mock 의존(변화 없음): `mockHome`, `mockSettings`·`mockVoices`. task13·15·18 범위.
9. 안 쓰이는 export `mockTrip`(mock.js:19, 변화 없음). 삭제 여부는 사용자 결정.
10. 작은 중복: 기존 2건(응답 JSON 검사 helper, 60초 기준 숫자)에 1건이 더해졌다. 재생 중인지 보는 src 검사가 `media.js:30`과 `remote.js:79`에 같은 모양으로 있다(static minor).
11. (새) task10이 `VOICE_COPY.quiz.touchHelp`를 지우고 `earHelp`를 ox/two 객체로 바꿨다. 남은 참조는 0건이다(grep). 정리는 됐고 관찰만 한다.
12. `data/` 실사용 기록 누적(cleaner는 지우지 않음).
13. 경계 위반 없음: 프론트 `fetch`는 `api.js`·`media.js fetchAudio`에만, 새 API 경로 없음, 모델 이름은 `constants.py`·`llm.py`에만.
14. (새, 저장소 밖 관찰) 병행 브랜치가 있다. `claude/task8-prefetch`가 DEC-080(WIP=1 예외)으로 task10 확인을 기다리는 동안 진행됐다. `.playwright-mcp/`를 두 task가 같이 써서 cleaner가 파일 시각으로 나눠 지웠다.

Quality Document 전체 재평가: F01 B(변화 없음, Test stability None). F02 A(test_auth 통과). F03 A(변화 없음). F04 A(test_plans 통과). F09 A(test_deploy 통과, 12:56 배포본이 아이폰에 반영됨). F05 A(media.js가 퀴즈에서 공유 audio를 배경음으로 쓰도록 바뀌었다. 14:00 실기기에서 듣기 잠금 재생 회귀 없음, player.test 통과). F06 A(earHelp가 3줄 안내로 바뀌고 touchHelp가 빠졌다. quiz.test 통과, 반쪽 터치는 loop 3 e2e에 포함). F07 A(e2e에서 정리 카드 정답률 3/3 표시, summary.test 통과). F10 A(새로 평가).

### harness 벤치마크 (표본: task1~7·9 + task10 loop 3)

근거: REPORT.md task10 절, task10.md evidence(12:15·12:54·14:03 판정), COMPOUND.md Task10 기록 3건.

| harness | 잡은 Finding (task10) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | loop 2 major 1(해설 중 통화 → 다음 문제 거짓 건너뜀 기록), minor 3 | loop 3 전체(`bedCut`·`quizStart(held)`) | 통화 뒤 answer:null 오기록(FR-004 ② "정확히 기록") | 유지(이번 task의 유일한 자동 major) |
| unit_tester | minor 2(연결 코드 테스트 없음, 무음 WAV) | 0 | 없음 | 유지 |
| e2e_tester | loop 1·3 시나리오 19·22개, 통화 흉내 POST 0건 재현, minor 2 | 판정 근거(DB input lock_screen·correct=1) | ② 기록 값의 브라우저 근거 없음 | 유지 |
| 사람 확인(실기기, AGENTS 검증 규칙) | loop 1 세 evaluator가 모두 PASS였는데 12:25 아이폰에서 퀴즈 중 위젯 없음·팟캐스트 앱이 켜짐을 발견 | loop 2 전체(DEC-079) | FR-004 ①② 실기기 실패 | 유지(task7에 이어 두 번 연속 핵심 결함 발견) |
| compound | 기록 3건 | 다음 task 절차 | 해당 없음 | 유지 |
| verifier | 12:15·12:54 두 번 passing을 미룸(실기기 대기) | 위젯 결함을 loop 2로 연결 | 위젯 없이 완료 선언 | 유지 |
| workflow 3 loop 제한 | loop 3에서 멈추고 사용자 확인으로 넘김(12:54) | 중단 보고 1회 | 0 | 유지 |
| Makefile `agents-lines` | 실패 0회(task1~10, AGENTS.md 93줄) | 0 | 0 | **삭제 후보**(조건부, 12:02 근거와 같음) |
| Makefile test·lint·build | 실패 0회(173 + 83 tests) | 0 | 0 | 유지(회귀 경로, 비용 작음) |
| AGENTS 규칙 "ARCHITECTURE.md 같은 커밋에서 고침" | remote.js·media.js 설명이 지도에 들어감 | 지도 일치 | — | 유지 |

삭제 후보 근거: `agents-lines`는 task1~7·9·10(loop 합 20 이상) 동안 Finding·수정 기여가 0이다. 비용이 거의 없고 규칙이 늘 때 처음 작동하는 경보라 두는 쪽에도 근거가 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.**

관찰: task7·task10 모두 evaluator 3개가 PASS한 뒤 실기기 사람 확인이 핵심 결함을 잡았다. unit_tester는 task7·10 연속으로 수정 기여가 0이다. 다만 연결 코드 테스트 공백을 매번 지적하고 있어 삭제 후보로 올리지 않는다. 연결 코드 테스트를 요구할지는 사용자 결정이다.

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-10 14:45 KST · task8 passing, Must 전체 passing)

실행 이유: 두 가지다. task8이 새 모듈 `backend/app/prefetch.py`와 `frontend/src/prefetch.js`(+ test)를 추가했고, 이번 passing으로 Must(task1~10)가 모두 passing이 됐다. 코드는 고치지 않고 목록만 남긴다.

### 구조 이슈 (누적, 2026-12-10 14:06 목록 갱신)
1. (유지 해소) ARCHITECTURE.md와 실제 폴더가 같다. `backend/app/` 12개 파일(prefetch.py 추가), `frontend/src/` 순수 로직 모듈(player·quiz·remote·summary·prefetch·update·pwa·media·mock)과 테스트 6개. prefetch 두 모듈과 main.py 경로 설명이 같은 브랜치 커밋에 들어갔다. 작은 어긋남: prefetch.js 줄이 DEC-081만 달고 홈 한 줄·GET 재조회(DEC-083)는 적지 않았다.
2. `backend/app/plans.py` 620줄(변화 없음). 이제 `POST /plans`는 `prefetch.plan_events` → `plans.plan_events` 순서로 두 겹을 거친다.
3. `PLAYABLE` 백엔드·프론트 두 값(변화 없음).
4. `plans._failed` 누적(변화 없음). (새) 같은 종류의 프로세스 메모리 상태가 `prefetch._building`·`_progress`로 늘었다. 서버를 다시 시작하면 비워지고(의도된 동작), 워커가 여러 개면 서로 보지 못한다. 지금 Railway는 단일 프로세스다.
5. 화면 파일 크기: `Quiz.jsx` 475줄, `Listen.jsx` 373줄(변화 없음). Home.jsx는 94줄이다.
6. 연결 코드 테스트 공백: 기존 목록(pwa.js, Quiz.jsx `mark=`·bedCut·ownPause, Summary.jsx 빈 목록)에 Home.jsx의 `watchPrefetch` 연결과 PlanMaking.jsx의 `reusedPlanPath` → `location.replace`가 더해졌다. 둘 다 e2e로만 확인했다.
7. `frontend/src/quiz.js:21` 기기 음성 글 직접 작성(변화 없음).
8. mock 의존: `mockHome`(Home.jsx가 미리 만들기 기본 컨디션도 `mockHome.defaultCondition`에서 읽음), `mockSettings`·`mockVoices`. task13·15·18 범위.
9. 안 쓰이는 export `mockTrip`(mock.js:19, 변화 없음). 삭제 여부는 사용자 결정.
10. 작은 중복: 기존 3건(응답 JSON 검사 helper, 60초 기준 숫자, src 검사)에 1건이 더해졌다. `prefetch.js:11` `readJson`도 같은 응답 검사 모양이다. 컨디션 값 목록 `Literal["fresh", "normal", "tired"]`가 main.py의 PlanIn·PrefetchIn·GET 쿼리에 세 번 있다.
11. (새) `prefetch.status()`가 재사용 규칙(`_match`, used 포함)을 화면 문구에 그대로 써서 뜻이 섞였다(COMPOUND Task8 세 번째 기록). 담당 결정대로 다음 버그 수정에서 고친다.
12. (새) SPEC 9 표에 없는 경로 `GET /plans/prefetch`(DEC-083, 확인 대기)가 생겼다. SPEC·DESIGN.md 홈 구성에 반영할지는 DEC-083 확정 뒤 사용자가 결정한다.
13. `data/` 실사용 기록 누적(cleaner는 지우지 않음). (새) `prefetches` 테이블이 하루 횟수를 세려고 deleted·failed 기록을 계속 남긴다(의도, db.py 주석).
14. 경계 위반 없음: 프론트 `fetch`는 `api.js`·`media.js fetchAudio`에만, 모델 이름은 `constants.py`·`llm.py`에만, 새 경로는 모두 인증 미들웨어 뒤에 있다.
15. (해소) 14:06에 적은 병행 브랜치 문제는 끝났다. task10이 main에 머지됐고(PR #16), task8 브랜치가 main을 합쳤다(d929b27). `.playwright-mcp/`에는 이제 task8 산출물만 있었다.

Quality Document 전체 재평가(Must 전체 passing 시점): F01 B(변화 없음, Test stability None). F02 A(test_auth 통과, 새 경로도 401 검사). F03 A(변화 없음). F04 A(`POST /plans`가 prefetch 층을 거치도록 바뀌었다. test_plans 통과, 컨디션을 바꾸면 1-5 진행 e2e t8l2-05). F09 A(test_deploy 통과, 14:33 배포본이 아이폰에 반영됨). F05 A(변화 없음, player.test 통과). F06 A(변화 없음, quiz.test 통과. task8 loop 1 e2e가 task6 영역 퀴즈 구간 어긋남 major를 따로 분류했고, DEC-064 보완 버그 수정으로 넘어갔다. 등급은 그대로 두고 관찰만 적는다). F07 A(변화 없음). F10 A(변화 없음). F08 A(새로 평가).

### harness 벤치마크 (표본: task1~7·9·10 + task8 loop 2)

근거: REPORT.md task8 절, task8.md evidence(13:10·14:33·14:45 판정), COMPOUND.md Task8 기록 3건.

| harness | 잡은 Finding (task8) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | loop 1 minor로 "만드는 중 출발 시 단계 줄 없음"을 먼저 짚음(고치지 않고 넘어감). loop 2 used '준비됐어요' minor | loop 1에서는 0, loop 2에서는 간접 기여(사람 확인과 같은 결함) | — | 유지. 단, minor가 FR 인수 기준과 직접 닿으면 loop를 더 돌리게 할지는 사용자 결정 |
| unit_tester | loop 1 minor 2(경계값 일부, wait_filling assert 없음). loop 2 used minor | 0(loop 2 테스트 보강은 사람 확인이 계기) | 없음 | 유지(task7·10·8 세 번 연속 수정 기여 0, 연결 코드 공백 지적은 계속) |
| e2e_tester | loop 1 23개 시나리오·task6 영역 major 1(따로 분류), loop 2 t8l2 5장·GET 횟수 측정 | 판정 근거, 버그 수정 목록에 major 1 추가 | 3초 기준의 브라우저 근거 없음 | 유지 |
| 사람 확인(실기기, AGENTS 검증 규칙) | 14:20 loop 1 PASS 뒤 "만드는 중 출발하면 10초 넘게 빈 화면", 상태 표시 없음 | loop 2 전체(DEC-083) | FR-002 "진행 단계가 한 줄씩" 실패 | 유지(task7·10·8 세 번 연속 핵심 결함 발견) |
| compound | 기록 3건 | 다음 task 절차(진행 이벤트 공유, 읽기 전용 상태 조회 설계) | 해당 없음 | 유지 |
| verifier | 13:10·14:33 두 번 passing을 미룸(실기기 대기) | 빈 화면 결함을 loop 2로 연결 | 빈 화면 그대로 완료 선언 | 유지 |
| workflow 3 loop 제한 | loop 2에서 passing, 발동 없음 | 0 | 0 | 유지 |
| Makefile `agents-lines` | 실패 0회(task1~10 전체, AGENTS.md 93줄) | 0 | 0 | **삭제 후보**(조건부, 12:02·14:06 근거와 같음) |
| Makefile test·lint·build | 실패 0회(193 + 96 tests) | 0 | 0 | 유지(회귀 경로, 비용 작음) |
| AGENTS 규칙 "ARCHITECTURE.md 같은 커밋에서 고침" | prefetch 두 모듈이 지도에 들어감 | 지도 일치 | — | 유지 |
| AGENTS 규칙 WIP=1 | DEC-080 예외로 task8·10 병행. `.playwright-mcp/` 공유로 cleaner가 파일 시각으로 나눠 지움(14:06) | 0 | — | 유지(예외는 사용자 결정 기록이 있음) |

삭제 후보 근거: `agents-lines`는 Must 전체(task1~10, loop 합 22 이상) 동안 Finding·수정 기여가 0이다. 비용이 거의 없고 규칙이 늘 때 처음 작동하는 경보라 두는 쪽에도 근거가 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.**

관찰: task7·10·8 세 번 모두 evaluator 3개가 PASS한 뒤 실기기 사람 확인이 핵심 결함을 잡았다. task8에서는 static_reviewer가 같은 결함을 loop 1에서 minor로 먼저 짚었지만 PASS라서 고쳐지지 않았다. "FR 인수 기준 문구에 닿는 minor는 그 loop에서 고친다" 같은 규칙을 둘지는 사용자 결정이다.

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-10 15:14 KST · task20 passing)

실행 이유: task20이 `frontend/src/`에 새 모듈 `materials.js`(+ materials.test.js)를 추가했다. 코드는 고치지 않고 목록만 남긴다.

### 구조 이슈 (누적, 2026-12-10 14:45 목록 갱신)
1. (새, 커밋 전 보완 권장) ARCHITECTURE.md와 실제가 어긋난다. `frontend/src/materials.js`·`materials.test.js`가 ARCHITECTURE.md:47~54 목록에 없고, ARCHITECTURE.md:60 `app/main.py` 설명의 교재 경로에 `/materials/progress`가 없다. ARCHITECTURE.md는 이번 브랜치에서 바뀌지 않았다(`git diff origin/main...HEAD`에 없음). prefetch.js 줄의 DEC-083 누락(14:45)도 그대로다.
2. `backend/app/plans.py` 620줄(변화 없음).
3. `PLAYABLE` 백엔드·프론트 두 값(변화 없음).
4. 프로세스 메모리 상태가 한 종류 더 늘었다: `plans._failed`, `prefetch._building`·`_progress`에 이어 `materials._progress`. 셋 다 재시작 시 비워지고 다중 워커에서 공유되지 않는다(지금 Railway 단일 프로세스). 이름 `_progress`가 prefetch.py와 materials.py에 겹치지만 뜻이 다르다(계획 단계 / 업로드 쪽 수).
5. 화면 파일 크기: `Quiz.jsx` 475줄, `Listen.jsx` 373줄(변화 없음). Materials.jsx는 152줄.
6. 연결 코드 테스트 공백: 기존 목록에 Materials.jsx의 `watchUploadProgress` 연결(응답 뒤 멈춤·진행 블록 숨김)이 더해졌다. e2e로만 확인(COMPOUND Task20, 재발 3번째).
7. `frontend/src/quiz.js:21` 기기 음성 글 직접 작성(변화 없음).
8. mock 의존(변화 없음): `mockHome`·`mockSettings`·`mockVoices`. task13·15·18 범위.
9. 안 쓰이는 export `mockTrip`(mock.js:19, 변화 없음). 삭제 여부는 사용자 결정.
10. 작은 중복: 기존 4건에 1건 더해졌다. 1초 재조회 루프 `watchUploadProgress`(materials.js:15)가 `watchPrefetch`(prefetch.js)와 같은 setTimeout 재조회·멈춤 모양이다. 공통화 여부는 사용자 결정.
11. `prefetch.status()` used 포함 문제(14:45)는 DEC-084(9dd598e)로 해소됐다(main 머지 후 이번 브랜치 기반).
12. SPEC 9 표에 없는 경로가 두 개가 됐다: `GET /plans/prefetch`(DEC-083), `GET /materials/progress`(DEC-085). 둘 다 확인 대기. SPEC 반영은 확정 뒤 사용자가 결정한다.
13. `data/` 실사용 기록 누적(cleaner는 지우지 않음).
14. 경계 위반 없음: 프론트 `fetch`는 `api.js`·`media.js fetchAudio`에만, 모델 이름은 `constants.py`·`llm.py`에만, 새 경로는 인증 미들웨어 뒤에 있다(test_materials의 401 테스트).

Quality Document 전체 재평가: F01 B(변화 없음, Test stability None). F02 A(test_auth 통과, 새 경로도 401). F03 A(업로드 라우트가 start/finish·try로 감싸였지만 응답·409·400·덮어쓰기 기존 테스트 모두 통과, e2e 회귀 없음). F04 A(변화 없음). F09 A(15:05 배포본 아이폰 반영). F05 A·F06 A·F07 A·F10 A(변화 없음, vitest·pytest 통과). F08 A(DEC-084로 used minor 해소). F20 A(새로 평가).

### harness 벤치마크 (표본: task1~10 + task20 loop 1)

근거: REPORT.md task20 절, task20.md evidence(15:03·15:10 판정), COMPOUND.md Task20 기록 1건.

| harness | 잡은 Finding (task20) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | minor 1(정리용 remove 실패 시 원래 예외 가려짐) | 0 | 없음 | 유지 |
| unit_tester | minor 2(409·덮어쓰기 실패 테스트 없음, 화면 연결 테스트 없음), 임시 테스트 7개 통과 | 0(저장소로 옮기지 않음) | 없음 | 유지(task7·10·8·20 네 번 연속 수정 기여 0. 임시 테스트를 저장소로 옮기게 할지는 사용자 결정) |
| e2e_tester | 400쪽 진행·완료, 덮어쓰기·400·계획 만들기 회귀, 스크린샷 9장 | 판정 근거(완료 문구·목록 갱신은 e2e만이 근거) | 실기기 보고에 없는 완료 흐름 근거 공백 | 유지 |
| 사람 확인(실기기) | 79쪽 진행 막대·약 10초, 결함 없음 | 0 | — | 유지(이번엔 결함 없음, 실기기 반영 확인 역할) |
| compound | 기록 1건(연결 코드 테스트 공백 재발) | 다음 task 절차 제안 | 해당 없음 | 유지 |
| verifier | 15:03 passing 보류(실기기 대기) → 15:10 passing | 0 | 실기기 확인 없이 완료 선언 | 유지 |
| workflow 3 loop 제한 | loop 1 passing, 발동 없음 | 0 | 0 | 유지 |
| Makefile `agents-lines` | 실패 0회(task1~10·20, AGENTS.md 93줄) | 0 | 0 | **삭제 후보**(조건부, 12:02·14:06·14:45 근거와 같음) |
| Makefile test·lint·build | 실패 0회(212 + 103 tests) | 0 | 0 | 유지(회귀 경로, 비용 작음) |
| AGENTS 규칙 "ARCHITECTURE.md 같은 커밋에서 고침" | 이번엔 지켜지지 않음(구조 이슈 1). 어떤 harness도 잡지 못하고 cleaner가 발견 | 0 | 지도 누락 | 유지. static_reviewer 점검 항목에 넣을지는 사용자 결정 |

삭제 후보 근거: `agents-lines`는 task1~10·20 내내 Finding·수정 기여가 0이다. 비용이 거의 없고 규칙이 늘 때 처음 작동하는 경보라 두는 쪽에도 근거가 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.**

## 구조 이슈 · harness 삭제 후보 (periodic cleanup, 2026-12-10 15:42 KST · task18 passing)

실행 이유: task18이 `frontend/src/`에 새 모듈 `voices.js`(+ voices.test.js)를 추가했다(백엔드는 기존 모듈에 함수·테이블 추가). 코드는 고치지 않고 목록만 남긴다.

### 구조 이슈 (누적, 2026-12-10 15:14 목록 갱신)
1. ARCHITECTURE.md: 15:14의 materials.js·`/materials/progress` 누락은 해소됐다(현재 ARCHITECTURE.md:55, main.py 줄). 이번 voices.js·`/voices`·`/settings`·tts.py도 같은 브랜치에서 반영됐다. 남은 작은 공백: `app/db.py` 줄에 새 `settings` 테이블 언급 없음, prefetch.js 줄의 DEC-083 누락(14:45부터).
2. `backend/app/plans.py` 625줄(620 → 625, 목소리 인자 추가).
3. `PLAYABLE` 백엔드·프론트 두 값(변화 없음).
4. 프로세스 메모리 상태 `plans._failed`·`prefetch._building`·`_progress`·`materials._progress`(변화 없음). 새로 파일 기반 캐시 하나: `tts.samples()`가 파일 존재로 생성 여부를 판단하고 잠금이 없다(COMPOUND Task18 minor 3).
5. 화면 파일 크기: `Quiz.jsx` 475줄, `Listen.jsx` 373줄(변화 없음), `Settings.jsx` 131줄.
6. 연결 코드 테스트 공백: Settings.jsx의 미리 듣기 받기·저장 되돌리기 연결이 더해졌다(e2e로만, COMPOUND Task18 minor 2). "보고서·DEC에 적은 예외 동작을 저장소 테스트로 고정하지 않음"은 Task20에 이어 재발(COMPOUND Task18 minor 1).
7. `frontend/src/quiz.js:21` 기기 음성 글 직접 작성(변화 없음).
8. mock 의존: `mockVoices`·`mockSettings.voice_id`는 task18이 지웠다. 남은 것 `mockHome`(Home·PlanMaking)·`mockSettings`(quiz_mode_default·rows). task13·15·19 범위.
9. 안 쓰이는 export `mockTrip`(mock.js:19, 변화 없음 — import 0건). 삭제 여부는 사용자 결정.
10. 작은 중복(변화 없음): 기존 5건.
11. 재생기 갈래: `Settings.jsx`의 미리 듣기 `new Audio`가 `media.js` 공유 audio 밖에 있다. 화면이 겹치지 않아 지금은 문제없음. 통합 여부는 사용자 결정.
12. SPEC 9 표에 없는 경로 두 개(`GET /plans/prefetch` DEC-083, `GET /materials/progress` DEC-085, 변화 없음). task18의 `/voices`·`/settings`는 SPEC 9에 있다. `/settings`는 SPEC 필드 중 voice_id만 구현(DEC-086, 확인 대기).
13. `data/` 실사용 기록 누적(cleaner는 지우지 않음). 미리 듣기 mp3 3개가 `data/audio`에 고정 이름(md5)으로 남는다.
14. 경계 위반 없음: 프론트 `fetch`는 `api.js`에만(media.js·prefetch.js는 api 인자), 모델 이름은 `constants.py`·`llm.py`에만, 새 경로는 인증 미들웨어 뒤(test_voices_requires_login).

Quality Document 전체 재평가: F01 B(변화 없음, Test stability None). F02 A(test_auth 통과, 새 경로도 401). F03 A(변화 없음). F04 A(`first_audio`가 고른 목소리를 쓰고 진행 문구에 그 이름을 넣는다. test_plans 통과, 실기기 새 계획 확인). F09 A(15:32 배포본 아이폰 반영). F05 A(남은 구간 mp3 목소리만 바뀜, player.test 통과). F06 A(퀴즈 mp3 목소리 경로 `_fill_quiz`에 user_id 추가 — 직접 테스트는 없지만 test_answers·quiz.test 통과). F07 A·F10 A·F08 A·F20 A(변화 없음). F18 A(새로 평가).

### harness 벤치마크 (표본: task1~10·20 + task18 loop 1)

근거: REPORT.md task18 절, task18.md evidence(15:32·15:40 판정), COMPOUND.md Task18 기록 3건.

| harness | 잡은 Finding (task18) | 그로 인한 수정 | 없었다면 통과했을 실패 | 판단 |
|---|---|---|---|---|
| static_reviewer | minor 2(Settings effect 취소 없음, samples 잠금·원자적 쓰기 없음) | 0 | 없음 | 유지 |
| unit_tester | minor 3(퀴즈 목소리·입력 검사·덮어쓰기 테스트 없음 등), 임시 테스트 12개 통과 | 0(저장소로 옮기지 않음) | 없음 | 유지(task7·10·8·20·18 다섯 번 연속 수정 기여 0. 임시 테스트를 저장소로 옮기게 할지는 사용자 결정) |
| e2e_tester | 목소리 변경·새로고침 유지·미리 듣기 재생·저장 실패 되돌리기, minor F1·F2(안내 없음, 실패 TTS 반복 4회) | 판정 근거(새로고침 유지는 e2e만이 근거) | 화면 흐름 근거 공백 | 유지 |
| 사람 확인(실기기) | 세 목소리 재생·새 계획 목소리 변경, 결함 없음 | 0 | — | 유지(재생은 실기기만이 근거) |
| compound | 기록 3건(그중 1건 재발) | 다음 task 절차 제안 | 해당 없음 | 유지 |
| verifier | 15:32 passing 보류(실기기 대기) → 15:40 passing | 0 | 실기기 확인 없이 완료 선언 | 유지 |
| workflow 3 loop 제한 | loop 1 passing, 발동 없음 | 0 | 0 | 유지 |
| Makefile `agents-lines` | 실패 0회(task1~10·18·20, AGENTS.md 93줄) | 0 | 0 | **삭제 후보**(조건부, 12:02·14:06·14:45·15:14 근거와 같음) |
| Makefile test·lint·build | 실패 0회(220 + 106 tests) | 0 | 0 | 유지(회귀 경로, 비용 작음) |
| AGENTS 규칙 "ARCHITECTURE.md 같은 커밋에서 고침" | 이번엔 지켜짐(voices.js·경로·tts.py 반영) | 지도 갱신 | 지도 누락 | 유지 |

삭제 후보 근거: `agents-lines`는 task1~10·18·20 내내 Finding·수정 기여가 0이다. 비용이 거의 없고 규칙이 늘 때 처음 작동하는 경보라 두는 쪽에도 근거가 있다. **실제 삭제는 사용자가 승인한 뒤에 한다.**

## Cleanup log

### 2026-12-10 15:42 KST · task18 (workflow passing loop 1, verifier passing 15:40, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 task18 파일 31개 삭제(수정 시각 15:26~15:28): 스크린샷 1개(`task18-settings-initial.png`), 테스트용 PDF 1개(`e2e-sample.pdf`, MuPDF로 만든 2.4KB e2e 입력), console-*.log 3개, page-*.yml 26개(저장 실패 되돌리기 스냅샷 `page-2026-12-10T06-28-48-201Z.yml` 포함). 모두 git 추적 안 됨, e2e 산출물. task18.md evidence가 스크린샷 내용을 글로 남겼고 verifier가 15:40에 존재를 확인했다. 빈 `.playwright-mcp/` 폴더는 남겼다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 저장소 안의 git 추적 안 되는 임시·테스트 파일: 없음(`git status`의 `??` 0건). unit_tester 임시 테스트 `test_t18_extra.py`는 저장소 밖(scratchpad)이라 손대지 않았다.
- 손대지 않은 것: `.vercel/`(삭제 목록 밖), `data/`(미리 듣기 mp3 포함), `backend/.env`, `frontend/node_modules/`, `backend/.venv/`, `.claude/settings.local.json`, 커밋 안 된 수정 파일 3개(REPORT.md, doc/tasks/README.md, doc/tasks/task18.md)
- periodic cleanup을 돌렸다: 새 모듈 `frontend/src/voices.js` 추가(위 "periodic cleanup, 2026-12-10 15:42" 절).

### 2026-12-10 15:14 KST · task20 (workflow passing loop 1, verifier passing 15:10, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 task20 파일 40개 삭제(수정 시각 14:55~15:01): 스크린샷 9개(`task20-after-big.png`, `task20-bad-pdf.png`, `task20-done.png`, `task20-overwrite-sheet.png`, `task20-regress-plan-making.png`, `task20-saving-mid.png`, `task20-saving-mid2.png`, `task20-saving.png`, `task20-uploading-1.png`), console-*.log 2개, page-*.yml 29개. 모두 git 추적 안 됨, e2e 산출물. task20.md evidence가 "cleaner가 지움, 내용 기록"이라 적었고 verifier가 15:10에 존재를 확인했다. 빈 `.playwright-mcp/` 폴더는 남겼다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 저장소 안의 git 추적 안 되는 임시·테스트 파일: 없음(`git status`의 `??` 0건). unit_tester 임시 테스트 `test_t20_extra.py`는 저장소 밖(scratchpad)이라 손대지 않았다.
- 손대지 않은 것: `.vercel/`(삭제 목록 밖), `data/`, `backend/.env`, `frontend/node_modules/`, `backend/.venv/`, `.claude/settings.local.json`, 커밋 안 된 수정 파일 3개(REPORT.md, doc/tasks/README.md, doc/tasks/task20.md)
- periodic cleanup을 돌렸다: 새 모듈 `frontend/src/materials.js` 추가(위 "periodic cleanup, 2026-12-10 15:14" 절).

### 2026-12-10 14:45 KST · task8 (workflow passing loop 2, verifier passing 14:45, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 task8 파일 48개 삭제(수정 시각 13:04~14:30): 스크린샷 10개(`t8-01-home.png`, `t8-02-plan-review-reused.png`, `t8-03-making-tired.png`, `t8-04-listen.png`, `t8-05-quiz-answered.png`, `t8l2-01-home-building.png`, `t8l2-02-making-from-building.png`, `t8l2-03-home-ready.png`, `t8l2-04-plan-reused.png`, `t8l2-05-making-tired.png`), console-*.log 4개, page-*.yml 34개. 모두 git 추적 안 됨, e2e 산출물. task8.md evidence가 "cleaner가 지우므로 내용을 글로 남김"이라 적었고, verifier가 14:45에 존재를 확인했다. 빈 `.playwright-mcp/` 폴더는 남겼다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 저장소 안의 git 추적 안 되는 임시·테스트 파일: 없음(`git status`의 `??` 0건)
- 손대지 않은 것: `.vercel/`(삭제 목록 밖), `data/`, `backend/.env`, `frontend/node_modules/`, `backend/.venv/`, `.claude/settings.local.json`, 커밋 안 된 수정 파일 3개(REPORT.md, doc/tasks/README.md, doc/tasks/task8.md)
- periodic cleanup을 돌렸다: 새 모듈 prefetch.py·prefetch.js 추가, Must 전체 passing(위 "periodic cleanup, 2026-12-10 14:45" 절).

### 2026-12-10 14:06 KST · task10 (workflow passing loop 3, verifier passing 14:03, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 task10 파일 66개 삭제(수정 시각 12:08~12:52): 스크린샷 9개(`task10-e2e-home.png`, `task10-e2e-quiz-ear.png`, `task10-e2e-summary.png`, `task10-l2-listen.png`, `task10-l2-quiz-ear.png`, `task10-l2-quiz-eye-answered.png`, `task10-l3-quiz-ear.png`, `task10-l3-summary.png`, `task10-l3-trip.png`), console-*.log 4개, page-*.yml 53개. 모두 git 추적 안 됨, e2e 산출물. task10.md evidence가 "cleaner가 지울 예정"이라 적고 화면 내용을 글로 남겼다. verifier가 14:03에 존재를 확인했다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 손대지 않은 것: `.playwright-mcp/`의 task8 산출물 21개(13:04~13:08: `t8-01-home.png`~`t8-05-quiz-answered.png` 5개, console 2개, page yml 14개). 브랜치 `claude/task8-prefetch`의 task8.md evidence가 t8-01~03을 근거로 가리키고, task8은 active(아이폰 확인 대기)다. 그 밖에 `.vercel/`(삭제 목록 밖), `data/`, `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`, 커밋 안 된 수정 파일 3개(REPORT.md, doc/tasks/README.md, doc/tasks/task10.md)도 그대로 두었다.
- FR-003 ② 대조표 `/tmp/claude-1000/s/226872416365/scratchpad/fr003-2-sample5.md`는 저장소 밖(세션 scratchpad)이라 손대지 않았다.
- periodic cleanup을 돌렸다: 새 모듈 remote.js 추가(위 "periodic cleanup, 2026-12-10 14:06" 절).

### 2026-12-10 12:02 KST · task7 (workflow passing loop 2, verifier passing 11:57, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 파일 71개 삭제: 스크린샷 9개(`task7-loop2-summary-32s.png`, `task7-loop2-summary-66s.png`, `task7-loop2-summary-wrong.png`, `task7-loop2-wrong-list.png`, `task7-summary.png`, `task7-summary-plan2.png`, `task7-wrong-empty.png`, `task7-wrong-list.png`, `task7-wrong-streak1.png`), console-*.log 3개, page-*.yml 58개, `e2etest.pdf`(1.2KB, MuPDF로 만든 e2e 업로드용 테스트 PDF). 모두 git 추적 안 됨, e2e 산출물. task7.md evidence가 "cleaner가 지움"이라 적고 화면 내용을 글로 남겼다. verifier가 11:57에 파일 존재를 확인했다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 손대지 않은 것: 추적 안 되는 `backend/app/summary.py`, `backend/tests/test_finish.py`·`test_wrong_concepts.py`, `frontend/src/summary.js`·`summary.test.js`(task7 구현 코드, 커밋 대상), `.vercel/`(Vercel CLI 연결 정보, 삭제 목록 밖), `data/`, `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`, 커밋 안 된 수정 파일 16개
- periodic cleanup을 돌렸다: 새 모듈 2개 추가(위 "periodic cleanup, 2026-12-10 12:02" 절).

### 2026-12-10 10:48 KST · task6 (workflow passing loop 3, verifier passing, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 파일 29개 삭제: 스크린샷 7개(`e6-eye-q2-before.png`, `e6-eye-q3-c1-corner.png`, `e6-eye-p2q1-c2-corner.png`, `e6-eye-q5-c4-empty.png`, `e6r3-home.png`, `e6r3-quiz-ear.png`, `e6r3-quiz-two-right.png`), console-*.log 5개, page-*.yml 17개. 모두 git 추적 안 됨, e2e 산출물. task6.md evidence가 스크린샷을 가리키지만 "cleaner가 지움"이라 적혀 있고 내용을 글로 남겼다. passing 판정은 테스트·e2e 측정값·사람 확인에 기댄다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 손대지 않은 것: 추적 안 되는 `frontend/src/pwa.js`·`update.js`·`update.test.js`(task6 구현 코드, 커밋 대상), `.vercel/`(Vercel CLI 연결 정보, 삭제 목록 밖), `data/`, `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`, 커밋 안 된 수정 파일 10개
- periodic cleanup을 돌렸다: 새 모듈 5개 추가(위 "periodic cleanup, 2026-12-10 10:48" 절).

### 2026-12-10 00:08 KST · task5 (workflow passing loop 1, verifier passing 00:04, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 파일 33개 삭제: 스크린샷 3개(`e2e-task5-listen.png`, `e2e-task5-speech-offline.png`, `task5-listen.png`), console-*.log 5개, page-*.yml 25개. 모두 git 추적 안 됨, e2e·generator 산출물. task5.md evidence가 스크린샷 두 개를 가리키지만 화면 내용을 글로 적어 두었고("cleaner가 지울 예정"), passing 판정은 사람 확인·테스트에 기댄다.
- `frontend/dist/` 삭제(빌드 산출물, e2e 임시 서버용으로 덮어썼던 것 포함)
- `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 손대지 않은 것: `.vercel/`(Vercel CLI 연결 정보, 삭제 목록 밖), `data/`, `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`, 커밋 안 된 문서 변경 4개(REPORT.md, doc/tasks/README.md·task5.md·task10.md)
- periodic cleanup을 돌렸다: `frontend/src/player.js` 새 모듈 추가(위 "periodic cleanup, 2026-12-10 00:08" 절).

### 2026-12-09 23:35 KST · task9 (workflow passing loop 3, verifier passing, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 파일 12개 삭제: 스크린샷 3개(`task9-e2e-login.png`, `task9-r2-login-wrong.png`, `task9-r3-login-wrong.png`), console-*.log 3개, page-*.yml 6개. 모두 git 추적 안 됨, e2e 산출물. task9.md 22:53 기록이 `task9-r3-login-wrong.png`를 가리키지만 내용(틀린 비밀번호 안내 문구)을 글로 적어 두었고, passing 판정(23:33)은 이 파일에 기대지 않는다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 손대지 않은 것: `.vercel/`(Vercel CLI 프로젝트 연결 정보, 삭제 목록 밖·.gitignore 처리), `data/`, `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`, 커밋 안 된 문서 변경 4개
- periodic cleanup은 돌리지 않았다: `backend/app/`·`frontend/src/`에 새 폴더·모듈 추가·이동·삭제 없음, Must(task1~10) 중 task5~8·10이 passing 아님.

### 2026-12-09 23:05 KST · task9 (workflow stopped loop 3, verifier blocked → 지우지 않음)
- 지운 것: 없음.
- 남긴 이유: workflow가 `stopped`로 끝나 immediate cleanup 조건(passing이고 build·test 통과)에 맞지 않는다. build·test는 통과했지만 task9는 사용자 배포 결정 뒤 다시 돌려야 해서 디버깅 근거를 그대로 둔다.
  - `.playwright-mcp/` 파일 12개: 스크린샷 3개(`task9-e2e-login.png`, `task9-r2-login-wrong.png`, `task9-r3-login-wrong.png` — verifier가 3회차 근거로 가리키는 파일, e2e 로그인 실패 확인용), console-*.log 3개, page-*.yml 6개. 배포 뒤 e2e 로그인 문제를 다시 볼 때 비교 근거가 된다.
  - `frontend/dist/`, `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/`: make check와 pytest가 다시 만든 산출물이다. 규칙(stopped면 지우지 않음)에 따라 남겼고, 다음 passing 때 지운다.
- 손대지 않은 것:
  - task9 작업 트리 변경(수정 11개, 새 파일 4개: `.vercelignore`, `backend/.railwayignore`, `backend/railway.json`, `backend/tests/test_deploy.py`). 새 파일은 git이 추적하지 않지만 임시·테스트 산출물이 아니라 task9 결과물이다.
  - `data/`, `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`
- periodic cleanup은 이번에 돌리지 않았다.
  - 이유 1: `backend/app/`·`frontend/src/`에 새 폴더·모듈이 생기거나 옮겨지거나 지워지지 않았다(main.py·api.js만 고침, 새 파일은 배포 설정과 테스트).
  - 이유 2: Must(task1~10)가 모두 passing이 아니다(task5~10 중 passing 없음, task8·9 blocked).

### 2026-12-09 22:50 KST · task4 (workflow passing loop 3, verifier passing, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 파일 202개 삭제: png 37개(e2e-t4r2-*·e2e-t4r2b-*·e2e-t4r3-*·e2e-t4r3b-* 스크린샷, task4-*.png 9개), page-*.yml 148개(Playwright MCP 스냅샷, `page-2026-12-09T13-36-57-663Z.yml` 포함), console-*.log 17개.
  - 모두 git 추적 안 됨(.gitignore 7행), 하위 폴더 없음, e2e·사람 확인 산출물임을 확인했다.
  - task4.md evidence는 이 파일 이름을 가리키지만, 내용을 글로 적어 두었고 "cleaner가 지울 수 있어 내용을 적어 둠"이라고 써 있다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/` 삭제
- `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 테스트 임시 폴더: 저장소 안에 없음. pytest `tmp_path`와 unit_tester 임시 테스트는 저장소 밖(scratchpad)에 있다.
- 남긴 것:
  - 추적 안 되는 `PRD.md`: 임시·테스트 파일이 아니라 문서다(`doc/PRD-impl.md` 이동과 짝). 메인 세션이 확인한다.
  - 작업 트리 변경(수정 12개, 이름 바꿈 1개)
  - `data/`(busmate.db, chroma/, 교재, audio/ mp3)
  - `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`
- periodic cleanup: 실행함(위 22:50 절).

### 2026-12-09 21:50 KST · task4 30초 구조 loop (workflow stopped loop 3, verifier blocked → 지우지 않음)
- 지운 것: 없음.
- 남긴 이유: workflow가 `stopped`로 끝나 immediate cleanup 조건(passing이고 build·test 통과)에 맞지 않는다. task4는 static blocker와 30초 문제를 다시 고쳐야 해서, 디버깅 근거를 그대로 둔다.
  - `.playwright-mcp/` 파일 199개(21:34보다 68개 늘었다)
    - 회차 3 e2e 스크린샷 `e2e-t4r3b-01`~`07`: verifier와 task4.md evidence가 이 파일을 가리킨다.
    - 이전 회차 스크린샷, console-*.log, page-*.yml: 30초 측정과 취소 동작을 다시 비교할 때 근거가 된다.
  - `frontend/dist/`, `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/`: make check와 pytest가 다시 만든 산출물이다. 규칙(stopped면 지우지 않음)에 따라 남겼고, 다음 passing 때 지운다.
- 손대지 않은 것:
  - task4 작업 트리 변경(수정 11개 파일, 커밋 안 됨)
  - `data/`(실측 계획 mp3·plans 행 포함)
  - `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`
- periodic cleanup은 이번에 돌리지 않았다.
  - 이유 1: 이번 loop는 기존 파일만 고쳤다. 새 폴더·모듈을 더하거나 옮기거나 지우지 않았다.
  - 이유 2: Must가 모두 passing이 아니다.
  - task4 모듈 구조는 21:34 periodic에서 평가했다. 그 결과의 구조 이슈 3(병목)·4(plans.py 크기)는 위 F04 메모로 갱신했다.

### 2026-12-09 21:34 KST · task4 (workflow stopped loop 3, verifier blocked → 지우지 않음)
- 지운 것: 없음.
- 남긴 이유: workflow 결과가 `stopped`라 immediate cleanup 조건(passing + build·test 통과)에 해당하지 않는다. build·test는 통과했지만 task4는 사용자 결정 뒤 다시 돌려야 하므로 디버깅 근거를 남긴다.
  - `.playwright-mcp/` 131개 파일: 회차 2·3 e2e 스크린샷(e2e-t4r2-01~08, e2e-t4r3-01~07 등)과 console-*.log(백엔드·브라우저 오류, TTS 400 흔적 등), page-*.yml 스냅샷. task4.md evidence가 회차 3 스크린샷을 가리키고, 30초 문제를 다시 볼 때 비교 근거가 된다.
  - `frontend/dist/`, `backend/.pytest_cache/`, `backend/app/__pycache__/`, `backend/tests/__pycache__/`: make check·pytest가 다시 만든 산출물. 디버깅 대상은 아니지만 이번 규칙(stopped → 지우지 않음)대로 남겼다. 다음 passing 때 지운다.
- 손대지 않은 것: task4 작업 트리 변경(수정 16개, 새 파일 6개, 커밋 안 됨), `data/`(busmate.db, chroma/, cnn.pdf, audio/ mp3 2개), `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`.

### 2026-12-09 17:36 KST · task3 (workflow passing loop 2, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 파일 107개 삭제: png 12개(e2e-r2-01~04, e2e-t3-01~06, t3-overwrite.png, t3-uploaded.png), console-*.log 9개, page-*.yml 86개(Playwright MCP 스냅샷). 모두 git 추적 안 됨(.gitignore), 하위 폴더·PDF 없음, e2e 산출물임을 확인. task3.md evidence에 "cleaner가 삭제 예정"으로 적혀 있음.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/` 삭제
- `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 남긴 것: `backend/app/materials.py`, `backend/tests/test_materials.py`, `frontend/src/screens/Materials.jsx`(git 추적 안 됨이지만 이번 task 구현 코드), `data/busmate.db`·`data/chroma/`(실사용 교재·세션), `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`. 테스트 임시 폴더는 pytest `tmp_path`(저장소 밖)라 저장소 안에 없음.

### 2026-12-09 17:10 KST · task2 (workflow passing loop 1, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 파일 38개 삭제: e2e-t2-01~05 png 5개, task2-login-wrong.png, console-*.log 6개, page-*.yml 26개(Playwright MCP 스냅샷). 모두 git 추적 안 됨(.gitignore), e2e 산출물임을 확인. task2.md evidence가 이 스크린샷을 가리키지만 evidence에 "cleaner가 이 파일들을 지운다"고 적혀 있다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/` 삭제
- `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 남긴 것: `backend/app/db.py`, `backend/tests/test_auth.py`, `frontend/src/api.js`, `frontend/src/screens/Login.jsx`(git 추적 안 됨이지만 이번 task 구현 코드), `data/busmate.db`(실사용 세션 DB), `backend/.env`, `node_modules/`, `backend/.venv/`, `.claude/settings.local.json`. 5173의 실행 중인 dev 서버(PID 36540)는 건드리지 않았다.

### 2026-12-09 16:33 KST · task1 (workflow passing, make check OK → immediate cleanup)
- `.playwright-mcp/` 안의 파일 163개 삭제: e2e-t1-*·e2e-r2-*·e2e-r3-* 스크린샷과 e2e-r3-network.txt, t1-* png, page-*.yml 100개(Playwright MCP 스냅샷). 모두 git 추적 안 됨, e2e 산출물임을 확인. task1.md evidence가 이 파일들을 가리키지만 verifier가 "cleaner가 지울 수 있음"으로 적어 두었다.
- `frontend/dist/` 삭제(빌드 산출물)
- `backend/.pytest_cache/` 삭제
- `backend/app/__pycache__/`, `backend/tests/__pycache__/` 삭제
- 남긴 것: `frontend/src/screens/`(git 추적 안 됨이지만 이번 task의 구현 코드), `.env`, `node_modules/`, `.venv/`, `.claude/settings.local.json`. `data/`는 없음.
