# task5 · 듣기: 구간 mp3 재생·조작·잠금화면 정보

## id

F05 · 근거: FR-003 · SPEC 4.1(먼저 듣기 시작), 5.2, 5.4, 9 (`GET /audio/{audio_id}`), PRD 9.4 G7·G8 · DESIGN 3-1

## behavior

**선행(이 task를 시작하기 전에)**: 프론트 테스트 도구 vitest를 추가한다(순수 함수 테스트용, DOM 라이브러리 없이). `package.json`에 `npm test`, Makefile `check`에 프론트 테스트 추가, generator 지침에 "프론트 로직은 vitest로 테스트" 추가. (DECISION.md)

- 계획 확인 → 이대로 시작 → 듣기(3-1). 첫 구간 mp3를 `GET /audio/{audio_id}`를 fetch → Blob URL로 `<audio>` 재생. 나머지 구간은 서버가 재생 중에 만들고, 앱은 `GET /plans/{id}`로 `audio_id`가 채워지면 받는다.
- 조작: 재생/멈춤, "다시"(약 10초 뒤로), 속도 0.85→1.0→1.2→1.5 순환(`playbackRate`, 재합성 없음, 마지막 값 기억).
- 화면: 지금 듣는 것(구간 이름·개념 제목·진행 막대·시간·다음 할 것), "오늘은 여기까지". 화면을 켜 두면 Wake Lock.
- Media Session `MediaMetadata`: "CNN 복습 3/5", "다음: 퀴즈".
- 대체: TTS 실패 또는 받지 못한 구간은 계획 JSON `script`를 `speechSynthesis`로 읽는다. 받은 mp3는 계획이 끝날 때까지 보관.
- 외부 끊김(PRD 9.4 G18·G19): 사용자가 멈추지 않았는데 재생이 멈추면 위치를 기억하고, 끊김이 끝나면 다시 재생을 시도한다(안 되면 잠금화면 재생·이어폰 톡으로 이어 듣기). 현재 구간·재생 위치를 localStorage에 저장해 새로고침·재실행 뒤에도 이어 듣는다.
- 코드·수식은 읽지 않고 "정리 카드에서 확인하세요"(task4 스크립트 규칙 확인).

하지 않는 것: 노선 진행 막대·정류장(task14), 목소리 선택(task18), 잠금 상태 실기기 판정(task10).

## verification

```bash
cd frontend && npm test          # vitest: 속도 순환, 재생 위치 저장·복원 등 순수 로직
cd backend && uv run pytest tests/test_audio.py -q
cd frontend && npm run lint && npm run build
```

- 테스트: `/audio/{id}` 인증 필요·mp3 응답, 없는 id 404, 구간 mp3가 뒤에서 생성돼 `audio_id`가 채워짐.
- e2e_tester: 듣기 화면에서 재생 → `audio.currentTime` 증가, 다시 → 약 10초 감소, 속도 4단계 순환 → `playbackRate` 값, 새로고침 후 마지막 속도 유지, 재생 중 새로고침 → 같은 구간·위치에서 이어 듣기, 외부 끊김 흉내(`audio.pause()`를 사용자 조작 없이 호출) 뒤 이어 듣기 안내, 네트워크 차단(오프라인 에뮬레이션) 시 받은 구간까지 재생.
- 사람 확인: 이어폰을 끼고 실제로 들어 본다. 데스크톱에서 미디어 키·OS 미디어 위젯에 제목이 보이는지 본다.

## state

passing

## evidence

verifier 재판정(verify_only, 2026-12-10 00:04 KST): **passing**

- 다시 실행한 verification
  - `npm test`: vitest 11 passed
  - `uv run pytest tests/test_audio.py -q`: 12 passed. 전체 pytest는 109 passed
  - `npm run lint`(oxlint): rc=0
  - `npm run build`: 성공(sw.js·precache 5개, 270.26 KiB)
- 스크린샷: `.playwright-mcp/e2e-task5-listen.png`가 아직 있다. 3-1 화면에 "지금 듣는 중 · 1 / 4", CNN 풀링층, 0:08 / 1:30, 다음: 퀴즈, 다시 / 코랄 멈춤 / 1.0x, "오늘은 여기까지"가 보인다. `e2e-task5-speech-offline.png`도 있다.
- 사람 확인 2건 완료(프로젝트 담당, 2026-12-09 23:55~2026-12-10 00:03)
  - 배포 상태: 커밋 4054a6c. Railway SUCCESS, 로그인 없이 /materials·/audio를 부르면 401. Vercel https://busmate-phi.vercel.app 은 200.
  - 이어폰 듣기: 아이폰 홈 화면 앱과 맥에서 직접 들었다. 재생·멈춤·다시·속도가 동작하고 다음 구간으로 이어졌다. 사용자가 정상이라고 확인했다.
  - 데스크톱 미디어 키·OS 미디어 위젯 제목: 맥에서 정상이라고 사용자가 확인했다.
- 실기기: 아이폰 홈 화면 PWA(배포 주소)에서 듣기 화면 재생·조작이 정상이다(사용자 확인, 00:03). 잠금 상태 판정은 task10에서 한다.
- PRD 7.2 FR-003 판정
  - ③ "다시"·속도 4단계: 충족. 근거는 e2e, player.test.js, 사람 확인이다.
  - ② 샘플 5개 대조: 사용자 결정(2026-12-10)으로 task10에서 함께 확인한다. task10.md verification에 옮겨 적었다.
  - ①: task 문서대로 task10에서 판정한다.
  - PRD 체크박스는 고치지 않았다.

verifier 1회차 기록(2026-12-09 23:55 KST, loop 1/3)

- 다시 실행한 verification 결과
  - `cd frontend && npm test`: vitest 11 passed. 속도 순환, 다시, 위치 저장·복원, mediaInfo를 확인한다.
  - `cd backend && uv run pytest tests/test_audio.py -q`: 12 passed.
  - 전체 `uv run pytest -q`: 109 passed.
  - `npm run lint`(oxlint): 경고 0. `npm run build`: 성공(sw.js·precache 5개). 이 빌드로 e2e용 :8011 dist를 덮어썼다.
- 단위 테스트 근거
  - `/audio` 인증: test_audio_needs_login
  - mp3 응답: test_audio_returns_mp3
  - 없는 id 404: test_unknown_audio_is_404
  - 구간을 뒤에서 생성: test_rest_segments_get_script_and_audio_in_background, _go_in_order_one_at_a_time, first_segment_only_tts
  - 실패 시 script 유지: test_llm_failure_keeps_gist_and_is_not_retried, test_tts_failure_keeps_new_script_for_speech
  - 계획이 끝났거나 지워짐: test_finished_plan_is_not_filled, test_plan_deleted_while_filling
- e2e 측정값(e2e_tester. DEC-062 임시 서버 :8011, preview :4183, 402×874)
  - currentTime: 3.34 → 6.35(3초), Blob src
  - 다시: 40.44 → 30.47
  - playbackRate: 1.2 → 1.5 → 0.85 → 1.0, localStorage와 일치
  - 새로고침: 1/4 구간 46초 근처에서 1.5x로 이어 재생
  - 외부 끊김(`audio.pause()`): 60.43초 저장, 안내 문구, 약 3초 뒤 재생
  - 사용자 멈춤: 끊김 처리 없음
  - 백엔드 정지: 받은 1구간은 끝까지 재생, 퀴즈 건너뜀, 3/4·4/4는 speechSynthesis로 읽음
  - Media Session: "CNN 풀링층 1/4" / "다음: 퀴즈"
  - "오늘은 여기까지": 저장 위치를 지우고 #/summary/1로 이동
  - `/audio`: 인증 없으면 401, 200 audio/mpeg, 없는 id 404, `..%2F` 404
  - task1~4·9 회귀: 모두 PASS
- 스크린샷(cleaner가 지울 예정)
  - `.playwright-mcp/e2e-task5-listen.png`: 3-1 화면이다. "지금 듣는 중 · 1 / 4", 듣기 / CNN 풀링층, 진행 막대, "0:08 / 1:30 · 다음: 퀴즈", 다시 / 코랄 멈춤 / 1.0x, "오늘은 여기까지"가 보인다.
  - `.playwright-mcp/e2e-task5-speech-offline.png`: "4 / 4 정리", "기기 음성으로 읽고 있어요", "오늘 들을 구간을 다 들었어요", 1.5x가 보인다.
  - `.playwright-mcp/task5-listen.png`: generator 스크린샷
- evaluator 최종 Verdict(loop 1)
  - static_reviewer PASS(minor 2)
  - unit_tester PASS(minor 4)
  - e2e_tester PASS(minor 4)
- PRD 7.2 FR-003
  - [x] ③ "다시"·속도 4단계: e2e 9·10번, player.test.js로 충족
  - [ ] ① 화면을 꺼도 재생 유지(실제 아이폰): task 문서상 task10에서 판정한다. 이 task에서는 판정하지 않는다.
  - [ ] ② 교재에 없는 내용 없음(샘플 5개 대조): 대조표가 없다. 실제 키로 계획을 만들어야 한다(task evidence 요구 항목).
- 남은 사람 확인(task verification)
  - 이어폰을 끼고 실제로 들어 보기: 결과 없음
  - 데스크톱 미디어 키와 OS 미디어 위젯 제목: 결과 없음
- 참고
  - 오프라인 에뮬레이션 대신 백엔드 정지로 확인했다. 받은 구간 재생과 대체 재생은 같은 경로다.
  - minor Finding은 고치지 않았다. /audio Cache-Control, _failed 증가, 기기 음성 속도 반영 시점, 다 들은 뒤 새로고침하면 마지막 구간을 다시 읽음, 10초 폴링이 멈추지 않음, 경계값 테스트.
