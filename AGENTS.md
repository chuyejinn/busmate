# AGENTS.md

BUSMATE 구현 저장소의 작업 규칙이다. Claude Code 등 모든 코딩 에이전트가 이 파일 하나를 따른다(`CLAUDE.md`는 불러오기만 한다). **이 파일은 100줄 이내로 유지한다.** 넘으면 뜻을 바꾸지 않고 압축(컴팩션)하고, 자세한 내용은 다른 문서로 옮겨 링크한다.

## Project Overview

- 다른 참가자(의뢰인)의 제안서 《BUSMATE 프로젝트 문서》를 그대로 구현하는 과제다. 마감 **2026-12-10(목) 17:00 KST**, 마감 전에는 의뢰인에게 연락할 수 없다.
- 요구사항 기준은 [PRD.md](PRD.md)(무엇·우선순위·인수 기준)와 [SPEC.md](doc/SPEC.md)(동작·API·화면·디자인)뿐이다. 의뢰 문서에 없는 기능은 개발자 판단으로 넣을 수 있다 — 단 DECISION.md에 이유를 남기고 Must를 먼저 끝낸다(2026-12-10, 프로젝트 선생님 안내). PRD.md는 의뢰 원안 그대로이며 고치지 않는다. 모호·누락·충돌·임의 판단은 문서 안 근거로 가장 가까운 해석을 고르고 [DECISION.md](DECISION.md)에 DEC 형식(Status 확인 대기)으로 기록한다. 핵심 기능·보안·비용은 확정하지 않고 임시 구현으로 둔다.
- 우선순위: FR-001~006(Must) 한 바퀴 → FR-007~011 → FR-015 → FR-017·018. Must가 돌기 전에는 Should에 손대지 않는다.
- 문서·폴더 위치, 시스템 구성, 에이전트 작업 흐름: [ARCHITECTURE.md](ARCHITECTURE.md). 구현 순서: [doc/tasks/](doc/tasks/README.md).

## Tech Stack (PRD 9.1)

- 프론트: React + Vite PWA, Vercel / 백엔드: FastAPI, SQLite(기록), Chroma + bge-m3(검색), PyMuPDF(페이지 추출), Railway(SQLite·Chroma는 볼륨)
- LLM: Claude Sonnet 5.5 (`claude-sonnet-5-5`, 원문은 Opus 5.5 — DEC-035), Claude 실패 시 OpenAI로 대체(DEC-018). TTS: OpenAI TTS mp3(DEC-036), 실패 시 브라우저 `speechSynthesis`
- 외부 API: 공공데이터포털(인천 버스위치, 경기도 버스위치·도착, 특일 정보). 실패 시 시간 기준(FR-009)으로 자동 전환
- 웹 기능: Media Session, Web Audio, Web Push, Wake Lock, Pointer Events

## Run Commands

```bash
# 백엔드 (FastAPI, uv, Python 3.12) — http://localhost:8000
cd backend && uv sync && cp .env.example .env     # .env에 키 채우기, 커밋 금지
uv run uvicorn app.main:app --reload --port 8000
uv run pytest
# 프론트 (React + Vite PWA, npm) — http://localhost:5173, /api → 8000 프록시
cd frontend && npm install
npm run dev                         # 아이폰(같은 와이파이)은 npm run dev -- --host
npm run lint
npm run build && npm run preview    # 서비스 워커 포함 확인
```

- SQLite·Chroma는 로컬 `data/`(커밋 금지), Railway에서는 볼륨 경로. 서비스 워커·Web Push는 HTTPS에서만 동작하므로 아이폰 확인은 배포 URL에서.

## Rules (Constraints)

내가 요청한 것만 수행한다. 내가 지시하지 않은 것을 임의로 판단하고 결정해서 진행하지 않는다.

- **WIP=1**: 한 번에 하나의 기능(= task 하나, `doc/tasks/taskN.md`)만 구현한다. 기능 A를 구현하는 동안 다른 task 구현이나 기존 코드 리팩터링을 하지 않는다.
- **E2E 게이트**: 현재 기능이 end-to-end 테스트(e2e_tester PASS)를 통과한 뒤에 다음 기능을 시작한다.
- **3 loop 제한**: task는 `task-pipeline` workflow로 돌리고 최대 3 loop. 3번에도 verifier가 passing을 내지 않으면 세션을 멈추고 REPORT.md의 중단 사유를 사용자에게 보고한다.
- **컨텍스트 80%**: task 진행 중 컨텍스트 윈도우가 80% 이상 차면(메인 세션이든 workflow 에이전트든) loop를 멈추고 progress_tracker로 인계를 기록한 뒤, 새 세션에서 `./init.sh`로 다시 시작한다.
- task 상태(`not_started`/`active`/`blocked`/`passing`)와 evidence는 task 파일에 기록한다.

LLM 코딩 실수를 줄이기 위한 지침. 속도보다 신중함을 우선하되, 사소한 작업은 상황에 맞게 판단한다.

1. **코딩 전에 생각하기** — 추측하지 않고, 혼란을 숨기지 않고, 트레이드오프를 드러낸다. 가정을 명시하고 확실하지 않으면 질문한다. 해석이 여러 가지면 임의로 고르지 말고 모두 제시한다. 더 단순한 방법이 있으면 말하고, 필요하면 반대 의견을 낸다. 불명확하면 멈추고 무엇이 헷갈리는지 짚어 질문한다.
2. **단순함 우선** — 문제를 해결하는 최소한의 코드만. 요청받지 않은 기능, 한 번만 쓰이는 추상화, 요청받지 않은 유연성·설정 가능성, 일어날 수 없는 상황의 에러 처리를 넣지 않는다. 200줄을 50줄로 쓸 수 있으면 다시 쓴다("시니어 엔지니어가 과하게 복잡하다고 할까?").
3. **필요한 부분만 정확히 수정하기** — 주변 코드·주석·포맷을 "개선"하지 않고, 고장 나지 않은 것을 리팩터링하지 않는다. 기존 스타일을 따른다. 관련 없는 죽은 코드는 삭제하지 말고 알려준다. 내 변경으로 안 쓰이게 된 import/변수/함수만 제거한다. 변경된 모든 줄은 사용자의 요청과 직접 연결되어야 한다.
4. **목표 중심으로 실행하기** — 작업을 검증 가능한 목표로 바꾼다("버그 수정" → 재현 테스트 작성 후 통과, "리팩터링" → 전후 테스트 통과). 여러 단계 작업은 계획을 먼저 밝힌다(1. [단계] → 검증: [확인 방법]). 모호한 기준은 구현 전에 확인한다.

이 지침이 잘 작동하면 diff에 불필요한 변경이 줄고, 과도한 복잡도로 인한 재작성이 줄며, 실수 후가 아니라 구현 전에 확인 질문이 나온다.

## 코드 규칙

- 앱 이름 `APP_NAME`, Claude 모델 `CLAUDE_MODEL`, 대체 모델 `OPENAI_FALLBACK_MODEL`, 목소리 `VOICES`, 화면 문구 `VOICE_COPY`, 교통수단 설정 `TRANSPORT_PROFILES`는 상수에서 읽는다. 하드코딩하지 않는다.
- 데이터 테이블에는 `user_id`를 둔다(지금은 사용자 1명).
- 에이전트 도구·출력 JSON, API 경로·필드 이름은 SPEC 4.3과 9장을 그대로 쓴다.
- 디자인 토큰은 SPEC 11장 값만. 그라데이션·캐릭터·일러스트·목록 외 색 금지. 문구는 해요체.
- 화면을 만들거나 고치기 전에 [DESIGN.md](doc/DESIGN.md)를 읽는다. 토큰은 `design/tokens.css` CSS 변수만, 레이아웃은 `design/screens/` 시안과 `design/wireframes/` 원본에 맞춘다.

## 보안

- API 키는 환경 변수로만. `.env`, `data/`, 강의자료 PDF는 커밋하지 않는다.
- 모든 API는 비밀번호 인증 뒤에서만 동작한다(FR-006).
- 폰 GPS를 쓰지 않고, 버스 번호판은 이동이 끝나면 삭제한다.

## 검증

- 완료 판단은 PRD 7.2의 Acceptance Criteria 체크박스로 한다.
- 잠금화면 재생·퀴즈판·이어폰 입력은 실제 아이폰 홈 화면 앱에서 확인해야 완료로 본다. 시뮬레이터나 데스크톱 결과만으로 완료라고 하지 않는다.

## 세션 루틴

**시작(clock in)** — `./init.sh`가 준비물(도구·`backend/.env` 키·Chromium, 맥·WSL 자동 구분)을 점검한 뒤 1~3을 한다. 새 기기에서는 `./init.sh --check`부터.
1. [PROGRESS.md](PROGRESS.md)에서 현재 상태를 읽는다.
2. [DECISION.md](DECISION.md)에서 중요한 결정을 읽는다.
3. `make check`로 저장소가 일관된 상태인지 확인한다(AGENTS 100줄, pytest, lint, build). 실패하면 그것부터 보고한다.
4. PROGRESS.md의 "다음 step"부터 이어서 한다.

**끝(clock out)**
1. progress_tracker로 PROGRESS.md를 갱신한다(새 결정은 DECISION.md에 무엇·왜·언제만).
2. `make check`로 일관된 상태인지 확인한다.
3. 끝난 작업을 모두 커밋하고 push한다.

## 작업 연속성 (인수인계)

교육장 컴퓨터(CLI)와 집 컴퓨터를 오가며 작업한다. 대화 세션은 기기를 따라오지 않으므로, 이어 가는 기준은 리포다.

- 작업 단위(task 하나 또는 의미 있는 중간 지점)마다 커밋하고 push한다. 교육장을 떠나기 전(18:00 KST)에는 PROGRESS.md 갱신까지 포함해 반드시 push한다.
- 폴더·문서를 추가·이동·삭제하면 같은 커밋에서 [ARCHITECTURE.md](ARCHITECTURE.md)를 고친다.
- 서브 에이전트·스킬·훅 등 Claude Code 설정은 리포의 `.claude/`에 둔다(`~/.claude`는 다른 기기로 따라오지 않는다).
- API 키 등 비밀 값은 PROGRESS.md에 적지 않는다. 필요한 환경 변수 이름만 적는다.
