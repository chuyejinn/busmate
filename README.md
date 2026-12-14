# BUSMATE

이동 시간에 맞춘 출퇴근 공부 AI 에이전트. 수업 PDF를 통째로 올리면, 오늘 버스 이동 시간·컨디션·오답에 맞춰 "듣기 + 귀로 푸는 퀴즈" 계획을 짜 주고, 화면을 보지 않고도 공부를 끝낼 수 있게 돕는 웹 앱(PWA)이다.

다른 교육생이 작성한 PRD(《BUSMATE 프로젝트 문서》)를 기반으로 구현했다. 요구사항은 [PRD.md](PRD.md)에 원안 그대로 두고, 개발 중 생긴 모호한 점·결정은 [DECISION.md](DECISION.md)에 기록했다.

## 제출 파일

| 파일 | 내용 |
|---|---|
| [PRD.md](PRD.md) | 최초 프로젝트 요구사항 — 의뢰 원안 PART 1을 그대로 옮김(수정하지 않음) |
| [DECISION.md](DECISION.md) | 모호한 사항·개발 의사결정 기록(DEC-ID, Status). 맨 위 "중대 사항"은 PRD 작성자 확인이 필요한 핵심 기능·보안·비용 항목 |
| README.md | 이 문서 — 프로젝트 소개와 실행 방법 |
| [CLAUDE.md](CLAUDE.md) | AI 개발 지침. 내용은 [AGENTS.md](AGENTS.md)를 불러오며, Claude Code를 포함한 모든 코딩 에이전트가 같은 AGENTS.md를 따른다 |
| 소스코드 | `src/` 대신 [backend/](backend/)(FastAPI)와 [frontend/](frontend/)(React + Vite PWA)로 나뉜다 |

그 밖의 문서: [doc/SPEC.md](doc/SPEC.md)(동작·API·화면, 원안 PART 2 + 구현 결정 표시), [doc/DESIGN.md](doc/DESIGN.md)(화면 규격), [doc/tasks/](doc/tasks/README.md)(구현 순서와 task별 상태), [ARCHITECTURE.md](ARCHITECTURE.md)(폴더·시스템 구성·에이전트 작업 흐름), [PROGRESS.md](PROGRESS.md)(진행 상황).

## 구성

- **프론트**: React + Vite PWA (아이폰 Safari 홈 화면 앱 우선)
- **백엔드**: FastAPI, SQLite(기록), Chroma + bge-m3(교재 검색), PyMuPDF(PDF 페이지 추출)
- **AI**: Claude(계획 에이전트), 실패 시 OpenAI로 대체, OpenAI TTS(mp3) — 모델 선택 근거는 DECISION.md DEC-018·035·036
- **배포(예정)**: Vercel(프론트) + Railway(백엔드, SQLite·Chroma 볼륨)

2026-12-14에 Should 기능(자동 모드, 피곤 모드, 노선 등록, 하차·환승 알림, 연속 기록, 내 버스 따라가기, 노선 미션, 오답 다시 풀기·고급 설정)을 더했다. 버스 기능은 `DATA_GO_KR_API_KEY`(TAGO 버스위치·노선·도착 정보 활용 신청)가 있어야 하고, 푸시 알림은 `pywebpush`와 VAPID 키가 있어야 켜진다(DEC-090·091). 없으면 시간 기준과 앱 안 알림으로 동작한다.

구현 현황은 [doc/tasks/README.md](doc/tasks/README.md)의 state 열을 본다.

## 실행 방법

준비물: git, Node.js(npm), [uv](https://docs.astral.sh/uv/)(Python 3.12를 받아 준다), make. 처음이면 `./init.sh --check`로 점검한다.

```bash
# 1) 백엔드 — http://localhost:8000
cd backend
uv sync
cp .env.example .env      # ANTHROPIC_API_KEY, OPENAI_API_KEY, DATA_GO_KR_API_KEY, APP_PASSWORD 채우기 (커밋 금지)
uv run uvicorn app.main:app --reload --port 8000

# 2) 프론트 — http://localhost:5173 (/api → 8000 프록시)
cd frontend
npm install
npm run dev               # 같은 와이파이의 아이폰에서 보려면: npm run dev -- --host

# 3) 확인
make check                # AGENTS.md 100줄, pytest, lint, build
```

브라우저에서 http://localhost:5173 을 열고 `APP_PASSWORD`로 로그인한다. 설정 › 교재 PDF에서 강의 PDF를 올린 뒤 홈에서 "출발하기"를 누르면 계획이 만들어진다.

- 교재·기록·음성 파일은 로컬 `data/`에 저장된다(커밋하지 않음).
- 서비스 워커·Web Push·잠금화면 재생은 HTTPS에서만 동작하므로 아이폰 확인은 배포 주소에서 한다.
