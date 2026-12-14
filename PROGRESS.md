# Project Progress

progress_tracker 에이전트가 갱신한다. 세션을 시작할 때 읽고, 끝날 때 갱신한다(AGENTS.md "작업 연속성"). 마감 **2026-12-10(목) 17:00 KST**. 결정의 이유는 [DECISION.md](DECISION.md).

## 현재 상태
- **2026-12-14 갱신:** Should 8개(task11~17·19) 구현 끝, state `active`(사람·실기기 확인 대기). backend pytest 300/300, frontend vitest 123/123, oxlint 0건, build OK. 결정 DEC-087~094. 배포는 아직 안 함(아래 줄들은 12-10 제출 때 상태)
- Latest commit: YK David KIM (Merge pull request #19 from yk-david/claude/task20-upload-progress) — main d8b59d7
- Test status: backend pytest 212/212 passing, frontend vitest 103/103 passing (2026-12-10 15:18 KST 교육장 WSL에서 직접 실행). `make check` OK(AGENTS 100줄·pytest·lint·vitest·build)
- Lint: passing (frontend oxlint, 0건)
- Branch / PR: main, 열린 PR 없음. 오늘 머지 PR #13~#19. 운영 배포: 프론트 Vercel https://busmate-phi.vercel.app , 백엔드 Railway 서비스 busmate-api(https://busmate-api-production.up.railway.app)
- Task: 12/20 passing (Must 10/10 + 보완 task20 + Should task18 FR-017) — [doc/tasks/README.md](doc/tasks/README.md). blocked: task13(C1). 나머지 Should 7개 not_started
- 제출 직전 상태(마감 2026-12-10 17:00 KST). PRD 7.2 Must 인수 기준 20/21 충족, 1개(FR-006 ② 안드로이드 Chrome) 미확인(DEC-055) — 근거는 [REPORT.md](REPORT.md) "제출 요약"

## 완성
- [x] 프로젝트 초기화, PRD–SPEC 대조, 문서 정리(`doc/`, ARCHITECTURE.md, AGENTS.md 100줄 이내), task1~20 작성
- [x] 에이전트 구성과 `task-pipeline` workflow(최대 3 loop, awaiting_user·verify_only·feedback·e2e 15분 제한)
- [x] 제출 문서: PRD.md 원안 PART 1(수정 없음), DECISION.md DEC-001~085(모두 확인 대기), README, REPORT.md
- [x] task1 F01 앱 뼈대 UI — passing (PR #6)
- [x] task2 F02 비밀번호 로그인·로그아웃 — passing (PR #7)
- [x] task3 F03 교재 PDF 올리기·목록·삭제·검색 — passing (PR #9)
- [x] task4 F04 계획 만들기(SSE 진행)·계획 확인 — passing (PR #10)
- [x] task9 F09 HTTPS 배포·홈 화면 앱 — passing (PR #11)
- [x] task5 F05 듣기: mp3 재생·다시·속도 4단계·Media Session — passing (PR #12)
- [x] task6 F06 화면 퀴즈: 귀 반쪽·눈 4칸·건너뜀 — passing (PR #13, 새 버전 자동 반영 DEC-068·069, 퀴즈 길이 DEC-067)
- [x] 버전 표시와 "새 버전으로 바꿨어요" 알림 — 원안에 없음, DEC-077 (PR #14)
- [x] task7 F07 정리 카드·오답 노트·다음 계획 첫 구간 — passing (PR #15, DEC-073~076)
- [x] task10 F10 잠금화면 퀴즈판·이어폰 한 번 톡 — passing (PR #16, DEC-078·079)
- [x] task8 F08 계획 미리 만들기·재사용 — passing (PR #17, DEC-080~083)
- [x] 퀴즈 구간이 문제보다 많을 때 첫 퀴즈 구간이 비던 문제, 이미 쓴 계획의 '준비됐어요' 오표시 수정 — DEC-084 (PR #18)
- [x] task20 F20 교재 올리기 진행률(task3 보완) — passing (PR #19, DEC-058·085)
- [x] 실기기 확인(아이폰 홈 화면 앱, AirPods Pro): FR-003 ① 잠가도 재생, ② 설명 5개 교재 대조 5/5, FR-004 잠금화면 ⏭/⏮·이어폰 한 번 톡, task8 미리 만든 계획 3초 안 표시·진행 단계, task20 79쪽 약 10초

## 진행중
- 없음 (제출 정리 중. 이 PROGRESS·REPORT 갱신은 메인 세션이 커밋·push)

## 알려진 이슈
- 미확인: 안드로이드 Chrome(FR-006 ②) — 기기 없음(DEC-055)
- 생략: 통화 뒤 이어 듣기(task10 사람 확인 ⑤) — 프로젝트 담당 결정, PRD 7.2 체크박스 아님. 로직은 vitest·e2e로만 확인
- 대신 확인: 서버 answers의 `input` 값(lock_screen·earbud) 대조는 구두 보고 + e2e DB 기록으로 대신함. 눈 모드 4칸 터치는 e2e 집중 시나리오로 대신함(task6, 담당 결정)
- 미구현 Should: FR-007, 008, 009(task13 blocked — 노선 API에 버스 번호·정류장 ID 없음, C1), 010, 011(실시간 버스), 015, 018 — DEC-070에 따라 Must와 보완을 먼저 끝내고 남은 시간에 FR-017(task18)만 완료. Could·보류·Won't는 원래 범위 밖
- 의뢰인 확인 대기: DECISION.md DEC-001~085 전부 확인 대기(Pending). 특히 DEC-072(듣기 구간 건너뛰기·재생 위치 막대가 없는 것이 의도인지), "중대 사항" 표(DEC-016·017·018·020·028·035·036·037·059·064·065·074·079)
- 알려진 한계·보완 목록:
  - 연결 코드(`frontend/src/screens/Quiz.jsx`·`media.js`·`pwa.js`·`Materials.jsx`·`Home.jsx`)에 저장소 테스트가 부족함(순수 함수만 테스트, COMPOUND.md 재발 항목)
  - 눈 모드에서, 그리고 답한 뒤 잠금화면에서 해설을 멈출 수 없음(static minor)
  - 퀴즈 화면 귀/눈 모드 토글 글자 버튼이 99×15px로 작음
  - 오답 노트 개념 이름이 길면 오른쪽 '연속 0 / 2'가 두 줄로 줄바꿈됨
  - 퀴즈 프롬프트 `QUIZ_SYSTEM` 길이 조이기 안 함(길이는 DEC-067 측정값으로 충족 판정)
  - 홈 목업 날짜가 `frontend/src/mock.js`에 고정됨
  - AOD(상시 표시) 기기는 잠근 직후 잠금화면 위젯 버튼이 흐리게 보이고 화면을 한 번 터치해야 눌림(앱 문제 아님, 2026-12-10 iPhone 18 Pro Max 확인 — 깨운 뒤 재생/멈춤·↺10 정상). 듣기 위젯은 ↺10/↻10 모양으로 보임
  - 복습 문제를 한 이동에서 두 번 맞히면 오답 노트에서 빠짐(DEC-084 한계)
  - 교재는 텍스트만 저장해 그림 위주 쪽 내용이 빠짐
- 환경: 파이프라인 에이전트는 배포 권한이 없어 배포는 메인 세션이 한다. Railway 재시작 직후 1~2분은 bge-m3 내려받기로 느림(`HF_HOME=/tmp/hf`). 원안 PDF·cnn.pdf는 `data/`(커밋 금지)라 다른 기기엔 없을 수 있음. 공공데이터포털 키 반영 여부 미확인(Should FR-009·011 전에 재확인). 아직 안 넣은 의존성 `pywebpush`, 스케줄러

## 다음 step
1. 제출: 이 갱신을 커밋·push(메인 세션), 17:00 KST 전 제출
2. 의뢰인 확인 대기 항목 답 받기 — DECISION.md 확인 대기 전부, 특히 DEC-072와 "중대 사항" 표. 답에 따라 Status·구현 조정
3. Should 우선순위대로: FR-007~011(task11 → 12 → 13(C1 결정 필요) → 14 → 15 → 16) → FR-015(task17) → FR-018(task19)
4. 알려진 한계·보완 목록 처리(연결 코드 테스트부터), 안드로이드 기기가 생기면 FR-006 ② 확인

## 실행 방법

명령은 [AGENTS.md](AGENTS.md) "Run Commands", 구조는 [ARCHITECTURE.md](ARCHITECTURE.md). 필요한 환경 변수(값은 적지 않는다): `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `DATA_GO_KR_API_KEY`, `APP_PASSWORD`.

## 작업 일지

최신 기록을 맨 위에 추가한다.

### 2026-12-14 · 클라우드 작업 세션(의뢰인 요청, 제출본 zip에서 이어서)
- **한 일**: task11(자동 모드)·12(피곤 모드)·13(노선 등록, C1은 DEC-089로 해소)·14(시간 기준 구간·알림)·15(연속 기록)·16(내 버스 따라가기)·17(미션)·19(오답 시트·고급 설정) 구현. 새 백엔드 모듈 settings·stats·routes·bus_api·trip·push·scheduler·missions·review, 새 화면 RouteNew·Routes·Review·Streak·Advanced, mock.js 삭제. 헤드리스 Chrome으로 21개 화면 확인
- **다음 할 일**: ① `DATA_GO_KR_API_KEY`를 `.env`·Railway에 넣고 TAGO 버스위치·노선·도착 정보와 특일 정보 활용 신청 확인 ② 실제 노선(302·8106) 검색·등록, 도시 코드 확인(DEC-090) ③ 푸시를 쓰려면 `uv add pywebpush` + VAPID 키(DEC-091) ④ 배포 후 아이폰·실제 탑승 확인 ⑤ task-pipeline evaluator 리뷰 뒤 state를 passing으로
- **막힌 점**: 작업 환경에서 apis.data.go.kr 접속 불가 → 버스·공휴일 API는 가짜 응답 테스트만. `uv.lock`을 다시 만들 수 없어 pywebpush는 의존성에 넣지 않음

### 2026-12-10 15:18 KST · 교육장 WSL 노트북(asus)
- **한 일**: Must 남은 task 모두 passing·main 머지·운영 배포 — task6(PR #13, 원인은 옛 버전 캐시 → DEC-068·069 새 버전 자동 반영, 퀴즈 길이 DEC-067), 버전 표시·알림(PR #14, DEC-077), task7(PR #15, DEC-073~076), task10(PR #16, DEC-078·079), task8(PR #17, DEC-080~083), 퀴즈 구간 빈 문제·쓴 계획 '준비됐어요' 수정(PR #18, DEC-084), 보완 task20 교재 올리기 진행률(PR #19, DEC-058·085). 아이폰 홈 화면 앱·AirPods Pro 실기기 확인: FR-003 ①잠가도 재생 ②설명 5개 교재 대조 5/5, FR-004 잠금화면 ⏭/⏮·이어폰 톡, task8 3초 안 표시·진행 단계, task20 79쪽 약 10초. 통화 뒤 이어 듣기는 담당 결정으로 생략. 제출용 PROGRESS·REPORT 정리. backend 212/212, vitest 103/103, lint 0, make check OK
- **다음 할 일**: 커밋·push 후 17:00 전 제출 → 의뢰인 확인 대기 항목(DEC-072 등) → Should FR-007~011 → FR-015 → FR-018
- **막힌 점**: 안드로이드 기기 없음(DEC-055), task13(C1), 의뢰인 연락은 마감 뒤에만 가능
- **커밋**: 277f526, 2e1e275, 767121b, a0dfb00, b52e48a, 03ba944, 0557891, 94bef15, f2a0107, aeb2ad9, 9dd598e, f132638, 846df3f, ca9f121 (머지 8610d17, ae769a6, ebb6864, 6672784, 3166c70, ee0dc4c, d8b59d7) (+ 이 갱신, 메인 세션이 생성)

### 2026-12-10 00:50 KST · 맥 집 기기
- **한 일**: task5 F05 듣기 passing(loop 1 + verify_only, QUALITY A, PR #12 머지) — vitest 추가(`npm test`, make check 포함), 나머지 구간 서버 생성(DEC-059·060), e2e 임시 비밀번호 테스트 서버로 로그인 해결(DEC-062), 아이폰·맥 사람 확인 정상, FR-003 ②는 task10으로(사용자 결정). task6 F06 화면 퀴즈: 2 loop 뒤 evaluator 셋 PASS, 7e1ff7b 커밋·push, Railway·Vercel 배포. 00:45 아이폰 사람 확인에서 귀 모드 반쪽 터치 실패(FR-004 ①, 원인 미확인, 가설은 touch-action·pointercancel). e2e 브라우저 음소거 설정(`.claude/playwright-mcp.json`). generator가 DEC-059~066 추가. backend 135/135, vitest 31/31, lint 0
- **다음 할 일**: `./init.sh`(재시작) → task6 반쪽 터치 원인 확인 → task-pipeline(loops_done 2, resume) → 배포 → 아이폰 재확인 → PR → 퀴즈 길이 결정 → task7·8·10
- **막힌 점**: task6 아이폰 터치(원인 미확인, loop 1개 남음), 퀴즈 길이 결정 대기, task8(C3)·task13(C1) 결정 대기, 안드로이드 기기 없음
- **커밋**: 4054a6c, 46fa93f, 7e1ff7b (+ 이 갱신과 task6 evidence 커밋, 메인 세션이 생성)

### 2026-12-09 23:40 KST · 맥 집 기기
- **한 일**: task4 PR #10 머지. task9 F09 passing(QUALITY A, PR #11 머지, main 8d622d3) — 파이프라인 에이전트가 Railway 프로젝트 생성 권한이 없어 3 loop blocked → 메인 세션이 승인받아 직접 배포 → verify_only로 passing. Vercel https://busmate-phi.vercel.app, Railway https://busmate-api-production.up.railway.app(Hobby, 볼륨 /data 5GB, railpack.json, HF_HOME=/tmp/hf로 볼륨 93% 문제 해결 후 볼륨 재생성). 맥·아이폰에서 로그인·교재·계획, 아이폰 홈 화면 PWA 전체 화면 확인. 결정 DEC-057(모델 캐시 볼륨 밖), DEC-058(업로드 진행률은 Must 뒤). `claude/task5-listen` 브랜치 생성. backend 97/97, lint 0
- **다음 할 일**: 새 세션 `./init.sh` → task5(vitest 먼저, task-pipeline, 메인 세션 배포, 아이폰 잠금화면 재생 확인) → task6·7·8·10 → DEC-058
- **막힌 점**: e2e 에이전트 로그인 불가(사람 확인으로 대신), 파이프라인 에이전트 배포 권한 없음, 안드로이드 기기 없음, task8(C3)·task13(C1) 결정 대기
- **커밋**: 1514a83, 4b9caa6, 3edad6f, d1bddf5, 9bac3da, e7c1b3c, 8d622d3 (+ 이 갱신과 task9 evidence 커밋, 메인 세션이 생성)

### 2026-12-09 22:55 KST · 맥 집 기기
- **한 일**: 새 기기 준비(`./init.sh --check` 통과: .env 키 4개, Playwright Chromium, 프로젝트 `.mcp.json` playwright 활성화. vercel·railway CLI는 npx로 로그인, 전역 설치 없음. cnn.pdf 다시 올림 — 66쪽, 단원 = 파일 하나). 결정: `OPENAI_FALLBACK_MODEL`=gpt-6.2-sol, TTS gpt-4o-mini-tts-2025-12-15·목소리 marin/onyx/nova, task9를 task4 다음으로, 계획 JSON 화면 2용 필드(SPEC 4.3), 새 계획 30초 구조(개요 → 첫 구간 글·퀴즈 동시, 첫 듣기 구간 4분 상한, 요지 한 문장, TTS 조각 동시). task4 F04 passing(loop 3 + verify_only, QUALITY A, 30초 8회 중 7회·최대 30.7초). e2e는 .env 비밀번호를 못 읽어 UI를 사용자가 맥 Chrome에서 확인(정상), 출처 대조 일치(DEC-053). 새 과제 지시에 따라 PRD.md를 원안 PART 1로 교체(옛 PRD는 doc/PRD-impl.md), DECISION.md를 DEC-001~055로 재작성, SPEC 안내·AGENTS·에이전트 기록 규칙·README 정리. backend 88/88, lint 0
- **다음 할 일**: task4 PR 머지 → task9 배포(`claude/task9-deploy`, Railway 비밀값은 사용자가 입력) → task5(vitest 먼저)
- **막힌 점**: e2e 에이전트 로그인 방법 미정, 안드로이드 기기 없음, task8(C3)·task13(C1) 결정 대기
- **커밋**: 1afa365, 3fbe6bc, decd4fd, f803ed0, e11397d, 734239d, db50fa5, ef72684 (+ 이 갱신과 문서 재정리 커밋, 메인 세션이 생성)

### 2026-12-09 17:45 KST · 교육장 WSL 노트북(asus)
- **한 일**: task1 앱 뼈대 UI passing(QUALITY B, PR #6 머지). task2 로그인 passing(QUALITY A, PR #7). task3 교재 PDF passing(loop 2/3, 실제 강의 PDF로 G4 보완·G22·G23 해석). init.sh 맥·WSL 준비물 점검(PR #8). task-pipeline에 awaiting_user·verify_only·feedback·e2e 15분 제한 추가, task마다 새 브랜치 규칙. `make check` OK(backend 24/24, lint 0, build OK)
- **다음 할 일**: PR #7 → task3 PR → #8 머지 → 집에서 `./init.sh --check` → cnn.pdf 다시 올리기 → task4 계획(`claude/task4-plan`, `OPENAI_FALLBACK_MODEL` 결정)
- **막힌 점**: 원격 옛 브랜치 삭제 권한(사용자가 GitHub에서), 공공데이터포털 키 반영 대기, 그림 위주 쪽 내용 누락
- **커밋**: 829ddb1, 2e9f22e 외 (+ 이 갱신과 task3 커밋, 메인 세션이 생성)

### 2026-12-09 15:26 KST · WSL 노트북(asus)
- **한 일**: SPEC.md·DESIGN.md를 `doc/`로 이동(링크 수정). `doc/tasks/`에 README + task1~19(id·behavior·verification·state·evidence). ARCHITECTURE.md 작성(문서 지도·폴더 구조·시스템 구성·에이전트 흐름). AGENTS.md 80줄로 압축(100줄 상한 규칙 추가). 에이전트 파일 경로·state·planner 템플릿 갱신.
- **다음 할 일**: PR #5 머지 → task1
- **막힌 점**: task8(C3)·task13(C1) 결정 대기, API 키 미설정
- **커밋**: (이 갱신 커밋)

### 2026-12-09 15:19 KST · WSL 노트북(asus)
- **한 일**: frontend(React+Vite PWA)·backend(FastAPI) 초기화와 Run Commands 검증(스택 동작 확인, init 페이지). `.claude/agents`에 planner·generator·static_reviewer·unit_tester·e2e_tester, `.mcp.json` Playwright 설정. PRD–SPEC 대조 후 G1~G11 해석을 SPEC [구현 결정]·PRD 9.4에 반영. AGENTS.md에 Run Commands·Agent Workflow·E2E 게이트 추가. main(PR #4) 병합.
- **다음 할 일**: PR #5 머지 → FR-001 task-01
- **막힌 점**: API 키 미설정, `/health` 처리 결정 대기
- **커밋**: bd2e375, ca8693f, e2beb4e, d4efab2 (+ 이 갱신 커밋)

### YYYY-MM-DD HH:MM KST · 기기
- **한 일**:
- **다음 할 일**:
- **막힌 점**:
- **커밋**:
