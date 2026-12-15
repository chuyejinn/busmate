# ARCHITECTURE.md

저장소 지도다. 필요한 문서·코드의 경로를 빨리 찾는 데 쓴다. **폴더나 문서가 추가·이동·삭제되면 같은 커밋에서 이 파일을 고친다**(AGENTS.md).

## 1. 문서 바로 찾기

| 알고 싶은 것 | 문서 |
|---|---|
| 작업 규칙, 실행 명령, 세션 루틴 | [AGENTS.md](AGENTS.md) (`CLAUDE.md`는 이것을 불러오기만 함) |
| 세션 시작 / 일관성 확인 | [init.sh](init.sh) / [Makefile](Makefile) (`make check`) |
| 지금 상태, 완성·진행중, 이슈, 다음 step, 작업 일지 | [PROGRESS.md](PROGRESS.md) |
| 기능별 품질 등급, 세션 종료 체크리스트 | [QUALITY.md](QUALITY.md) |
| 과거 task에서 생긴 문제·원인·해결 (generator가 시작 전에 읽음) | [COMPOUND.md](COMPOUND.md) |
| task별 완료 판정·지표·기능 상태 | [REPORT.md](REPORT.md) |
| 무엇을·왜·우선순위·인수 기준(AC, 7.2) — 의뢰 원안 그대로, 수정 금지 | [PRD.md](PRD.md) |
| 개발 해석·결정(DEC-ID, Status) | [DECISION.md](DECISION.md) |
| 원안을 템플릿으로 다시 정리했던 보관본(옛 9.4 참조용) | [doc/PRD-impl.md](doc/PRD-impl.md) |
| 동작·API·화면·디자인 값 | [doc/SPEC.md](doc/SPEC.md) |
| 화면별 규격·컴포넌트·화면 흐름 | [doc/DESIGN.md](doc/DESIGN.md) |
| 구현 순서와 task별 동작·검증·상태 | [doc/tasks/README.md](doc/tasks/README.md) → `doc/tasks/taskN.md` |
| 디자인 토큰(CSS 변수) | [design/tokens.css](design/tokens.css) |
| 화면 시안 / 의뢰인 원본 | `design/screens/*.png` / `design/wireframes/*.png`, 클릭 프로토타입 `design/prototype.html` |
| 서브에이전트 역할 / task 실행 workflow | `.claude/agents/*.md` / `.claude/workflows/task-pipeline.js` (아래 4장) |

## 2. 폴더 구조

```
.
├── AGENTS.md · CLAUDE.md      작업 규칙 (모든 에이전트 공통)
├── ARCHITECTURE.md            이 파일
├── init.sh                    세션 시작 루틴 (맥·WSL 준비물 점검, PROGRESS·DECISION 출력, make check)
├── Makefile                   check = AGENTS 100줄 + pytest + vitest(npm test) + lint + build
├── PRD.md                     요구사항 기준 (의뢰 원안 PART 1 그대로, 수정 금지)
├── PROGRESS.md                진행 상황·인수인계 일지 (progress_tracker가 작성)
├── DECISION.md                개발 해석·결정 기록 (DEC-ID, Status — 과제 제출 형식)
├── QUALITY.md                 세션 종료 체크리스트·기능별 품질·정리 기록 (cleaner가 작성)
├── COMPOUND.md                문제·원인·해결 기록 (compound 에이전트가 작성)
├── REPORT.md                  task 완료 판정 기록 (verifier 에이전트가 작성)
├── doc/
│   ├── SPEC.md                동작·API·화면·디자인 (원안 PART 2 + [구현 결정] 표시)
│   ├── PRD-impl.md            원안을 템플릿으로 다시 정리했던 보관본 (옛 PRD 9.4 참조용)
│   ├── DESIGN.md              화면별 디자인 스펙
│   └── tasks/                 README.md(순서·형식) + task1~20.md
├── design/                    tokens.css, tokens.figma-variables.json, prototype.html, screens/, wireframes/
├── frontend/                  React + Vite PWA (npm)
│   ├── vite.config.js         PWA manifest, /api → :8000 프록시, ../design 접근 허용
│   └── src/                   main.jsx, App.jsx(화면 이동·로그인 여부), api.js(Bearer 토큰·401이면 로그인 화면, 배포는 VITE_API_BASE로 백엔드 주소), constants.js(APP_NAME·VOICE_COPY), index.css(토큰·Pretendard 가변 글꼴)
│       ├── screens/           화면 1개 = 파일 1개 (Login, Home, Materials, PlanMaking, PlanReview, Listen, Quiz, Summary, WrongNotes, Review, Settings, Routes, RouteNew, Streak, Advanced, Missions)
│       ├── components/        여러 화면이 쓰는 것 (TabBar, Icon, RouteSheet)
│       ├── player.js          듣기 순수 로직(속도 순환, 재생 위치 저장·복원 등) — player.test.js(vitest)
│       ├── quiz.js            퀴즈 순수 로직(채점, 문제 흐름 상태, 듣기↔퀴즈 이동, 답 안내 횟수, 퀴즈 화면 배경음 WAV) — quiz.test.js(vitest)
│       ├── remote.js          잠금화면 퀴즈판·이어폰 한 번 톡(Media Session 동작 → 답·입력 방법, 잠금화면 제목, 재생 거부 기록·소리 끝 감지·재생 권한 받기) — remote.test.js(vitest)
│       ├── summary.js         정리 카드·오답 노트 순수 로직(정리 카드 경로·불러오기/finish, 정답률·출처·틀린 날짜 표시) — summary.test.js(vitest)
│       ├── prefetch.js        계획 미리 만들기 순수 로직(홈 진입 때 POST /plans/prefetch, 미리 만든 계획이면 바로 계획 확인, 홈 상태 한 줄 재조회, DEC-081·083) — prefetch.test.js(vitest)
│       ├── materials.js       교재 올리기 진행률 순수 로직(GET /materials/progress 1초 재조회, "n / N쪽 저장했어요" 문구·막대 비율, DEC-085) — materials.test.js(vitest)
│       ├── voices.js          설정 › 목소리 순수 로직(저장된 voice_id가 목록에 없으면 첫 목소리, DEC-086) — voices.test.js(vitest)
│       ├── update.js          새 버전 반영 순수 로직(안전한 화면, 새로고침 여부, DEC-068·069) — update.test.js(vitest)
│       ├── pwa.js             서비스 워커 등록·새 버전 확인(virtual:pwa-register), update.js 판단으로 새로고침
│       ├── media.js           듣기·퀴즈가 함께 쓰는 <audio> 하나(퀴즈에서는 배경음), 퀴즈 문제·해설용 두 번째 <audio>, 받은 mp3 보관, 효과음(또롱·띵·뚱, Web Audio)
│       ├── trip.js            노선·탑승·기록 순수 로직(기본 노선 고르기, 승차권 문구, 주간 막대, 노선 막대, 미션 줄, 새 노선 입력 검사) — trip.test.js(vitest)
│       └── push.js            Web Push 구독(공개 키가 있을 때만, DEC-091). 받는 쪽은 public/push-sw.js
├── backend/                   FastAPI (uv, Python 3.12)
│   ├── app/main.py            앱 진입점, 로그인·로그아웃, 교재 경로(/materials 업로드·목록·삭제·검색, /materials/progress 올리기 진행률), 계획(/plans SSE 생성·조회, /plans/prefetch 미리 만들기), 퀴즈 답(/plans/{id}/answers), 정리 카드(/plans/{id}/finish), 오답 노트(/wrong-concepts), 목소리(/voices 미리 듣기, /settings voice_id), mp3(/audio), /auth/login 외 모든 경로 토큰 검사, CORS_ORIGINS(프론트 도메인) 허용
│   ├── app/db.py              SQLite 연결·스키마 (DB_PATH, 기본 data/busmate.db; plans·prefetches·answers·wrong_concepts·settings 등)
│   ├── app/materials.py       교재 PDF: 쪽 텍스트 추출·단원 나누기·bge-m3 임베딩·Chroma 저장(8쪽 묶음마다 진행 상태, 메모리)·검색 (data/chroma)
│   ├── app/notion.py          노션 페이지를 교재로: 하위 페이지까지 글 읽기·단원 나누기·쪽 묶기(DEC-099, 열쇠는 NOTION_TOKEN)
│   ├── app/constants.py       모델 이름(CLAUDE_MODEL·OPENAI_FALLBACK_MODEL·TTS_MODEL)·VOICES·SSE 문구(VOICE_COPY)
│   ├── app/tools.py           에이전트 도구(search_materials 이웃 쪽 묶기·get_wrong_concepts·list_units)와 도구·계획 스키마
│   ├── app/llm.py             LLM 호출 하나로 감싸기: Claude → 실패 시 OpenAI, 거절은 넘어가지 않음
│   ├── app/plans.py           계획 생성: 단계 SSE·계획 검사·저장·최근 정리 카드 대체·끊기면 중단
│   ├── app/prefetch.py        계획 미리 만들기(/plans/prefetch): 최근 계획의 이동 분·보통으로 뒤에서 만들고 모든 mp3까지, 출발 때 같은 조건·30분 안이면 재사용, 하루 4번, 30분 뒤 삭제(DEC-020·081·082)
│   ├── app/quiz.py            퀴즈 구간마다 낼 문제(quiz_ids), 문제·해설 음성 글, 채점·답 기록·오답 저장·연속 맞힘
│   ├── app/summary.py         정리 카드: 진행 저장, 공부 시간·정답률, 오늘 배운 3가지(LLM, 실패 시 구간 제목), 내일은 이것부터
│   ├── app/settings.py · stats.py  설정 읽기·부분 저장(DEC-088) / 날짜별 기록·연속 기록·공휴일·피곤 제안·저녁 알림 때
│   ├── app/routes.py · bus_api.py  노선 저장·구간(leg) 나누기(DEC-089) / TAGO 버스 위치·도착·노선 검색(DEC-090)
│   ├── app/trip.py            탑승(board·confirm)·위치(position)·하차 알림·다시 계획(DEC-093), 끝나면 번호판 삭제
│   ├── app/push.py · scheduler.py  Web Push 구독·보내기(선택, DEC-091) / 저녁 알림·탑승 중 알림 주기 실행(SCHEDULER=off로 끔)
│   ├── app/missions.py · review.py  노선 미션(DEC-092) / 오답 다시 풀기(DEC-094)
│   ├── app/tts.py             OpenAI TTS mp3 생성·저장 (data/audio), 고른 목소리(voice_of), 목소리별 미리 듣기 mp3 한 번 만들어 재사용
│   ├── tests/                 pytest
│   ├── railpack.json · .railwayignore  Railway(Railpack) 시작 명령, 올리지 않을 파일(.env 등)
│   └── .env.example           필요한 환경 변수 이름
├── .claude/agents/            planner, generator, static_reviewer, unit_tester, e2e_tester, compound, verifier, progress_tracker, cleaner
├── .claude/workflows/         task-pipeline.js (task 하나를 구현→검증→판정, 최대 3 loop)
├── .claude/playwright-mcp.json  Playwright MCP 브라우저 실행 옵션(--mute-audio: e2e 소리 끔)
├── .vercelignore              Vercel에 올리지 않을 파일(backend·data·.env·PDF), 저장소 루트에서 올리고 frontend를 빌드(DEC-057)
└── .mcp.json                  Playwright MCP (Chromium, 402×874 아이폰 에뮬레이션, --config .claude/playwright-mcp.json)
```

git에 넣지 않는 것: `.env`, `data/`(SQLite·Chroma), PDF, `backend/.venv/`, `frontend/node_modules/`·`dist/`, `.playwright-mcp/`(e2e 스크린샷), `.claude/settings.local.json`.

## 3. 시스템 구성

```
아이폰 홈 화면 앱 (React PWA, Vercel)
  │  Authorization: Bearer <token>        Media Session · Web Audio · Wake Lock · Pointer Events
  ▼
FastAPI (Railway) ── SQLite(기록·세션) / Chroma + bge-m3(교재 검색)  ← 볼륨
  ├─ Claude claude-sonnet-5-5 계획 에이전트 (SPEC 4.3 도구, 상수 CLAUDE_MODEL)
  ├─ OpenAI                   TTS mp3(실패 시 브라우저 speechSynthesis), Claude 실패 시 계획 에이전트 대체(OPENAI_FALLBACK_MODEL)
  ├─ 공공데이터포털            버스 위치·도착, 특일 정보 (실패 시 시간 기준)
  └─ Web Push                 하차·환승·저녁 알림
```

API 목록은 SPEC 9장, 계획 JSON은 SPEC 4.3. 로컬 개발은 Vite가 `/api`를 `localhost:8000`으로 넘긴다.

## 4. 에이전트 작업 흐름

task는 workflow [`.claude/workflows/task-pipeline.js`](.claude/workflows/task-pipeline.js)로 돌린다. 메인 세션이 `Workflow({name: "task-pipeline", args: {task: "doc/tasks/taskN.md", now: "YYYY-MM-DD HH:MM", device_results?: "..."}})`로 부르고 결과를 사용자에게 전한다.

0. **planner** — 요청 → `doc/tasks/taskN.md`(형식은 tasks/README.md). 사용자가 task를 확인한 뒤 workflow 실행.
1. 한 loop: **generator**(COMPOUND.md 먼저 읽기, state `active`) → **static_reviewer · unit_tester · e2e_tester 동시 실행**(e2e는 `.mcp.json` Playwright로 passing task 전부 + 이번 task, 서버를 띄우는 것은 e2e뿐, 테스트는 `data/` 대신 임시 폴더). evaluator는 의심이 기본값, 코드를 고치지 않고 Verdict + Findings만 반환.
2. evaluator 중 FAIL이 있으면 그 Findings로 다음 loop.
3. 셋 다 PASS면 **compound**(COMPOUND.md에 Task#·Function#·ERROR·WHY·FIX, 문제가 없었으면 생략) → **verifier**(인수 기준·근거 판정, 커맨드 재실행, task state·evidence, tasks/README 표, REPORT.md 갱신).
4. verifier가 `passing`(완료 선언)이면 끝. generator가 고칠 것이 있으면 다음 loop. **사람 확인·실기기·사용자 결정만 남았으면 loop를 돌지 않고 `awaiting_user`로 멈춘다** — 메인 세션이 사용자에게 확인을 받아 `task-pipeline {task, verify_only: true, loops_done, human_results, device_results}`로 verifier만 다시 돌린다(loop 수를 쓰지 않음).
5. **loop는 최대 3번.** 3번째에도 passing이 아니면 compound → verifier가 REPORT.md에 중단 사유를 쓰고 state `blocked`, workflow는 `status: "stopped"`를 반환한다. 메인 세션은 **다음 task로 넘어가지 않고 세션을 멈추고** 사유를 사용자에게 보고한다.
5-1. **컨텍스트 80%** — loop 안의 에이전트(generator·evaluator)가 자기 컨텍스트가 80% 이상 찼다고 판단하면 안전한 지점에서 멈추고 인계 내용을 반환한다. workflow는 loop를 멈추고 **progress_tracker**로 PROGRESS.md에 인계를 기록한 뒤 `status: "paused"`로 끝난다(compound·verifier·cleaner 생략, task state는 `active`). 새 세션에서 `./init.sh` → `task-pipeline {task, loops_done, resume: true}`로 이어서 한다. 3 loop 제한은 세션을 넘어 합산한다.
6. **cleaner** — workflow의 가장 마지막(passing·stopped 모두). 세션 종료 체크리스트, QUALITY.md 기능 품질, immediate cleanup(passing일 때만 임시 파일·스크린샷 삭제), 모듈 구조가 바뀌었으면 periodic cleanup(구조 이슈·harness 벤치마크, 삭제는 사용자 승인 후).
7. **progress_tracker** — workflow가 끝났을 때(passing·stopped 모두)와 세션이 끝날 때 메인 세션이 부른다. PROGRESS.md를 갱신하고 새 결정을 DECISION.md에 추가한다.
