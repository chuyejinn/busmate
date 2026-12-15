# BUSMATE

이동 시간에 맞춘 출퇴근 공부 AI 에이전트. 
수업 PDF를 통째로 올리면, 오늘 버스 이동 시간·컨디션·오답에 맞춰 "듣기 + 귀로 푸는 퀴즈" 계획을 짜 주고, 
화면을 보지 않고도 공부를 끝낼 수 있게 돕는 웹 앱(PWA)이다.

- **써 보기**: https://busmate-two.vercel.app (비밀번호로 잠겨 있다)
- **상태**: 배포 완료. 실제 버스에서 써 보며 다듬는 중이다.

![홈, 귀 모드 듣기, 눈 모드 듣기](doc/images/screens-1.png)
![눈 모드 퀴즈, 이번 주 기록, 설정](doc/images/screens-2.png)
![교재, 노션 추가하기, 오답 노트](doc/images/screens-3.png)

## 왜 만들었나

* 판교와 인천을 오가는 통학 버스에서 보내는 시간이 길다. 
* 흔들리는 버스에서는 화면을 보며 공부하기 어렵다. 
* "버스에서 버리는 시간이 아깝다"는 경험에서 출발해, 화면을 끄고 귀로 듣고 귀로 퀴즈까지 푸는 앱을 만들었다.


## 무엇을 하나

1. 수업 PDF를 올리거나 노션 페이지 주소를 넣으면 단원별로 정리한다. 노션은 하위 페이지까지 읽고, 하위 페이지 이름이 단원이 된다.
2. 타는 곳, 갈아타는 곳, 내리는 곳을 방향까지 골라 노선을 등록한다.
3. 컨디션(쌩쌩·보통·피곤)과 공부할 단원을 고르고 "출발하기"를 누른다.
4. AI가 오늘 버스 타는 시간에 딱 맞게 듣기와 퀴즈 계획을 짠다.
5. 버스에서는 이어폰으로 듣는다. 눈 모드로 바꾸면 듣는 글도 함께 보인다.
6. 퀴즈는 귀 모드(듣고 고르기)와 눈 모드(읽고 고르기) 가운데 고른다.
7. 버스 위치를 따라가다가 환승할 때와 내릴 때를 알려 준다. 길이 막히면 오늘 버스 속도로 도착 시간을 다시 재고, 남은 공부 계획도 달리는 중에 다시 맞춘다.
8. 실제로 걸린 시간을 기억해 두었다가 다음 계획은 그 평균으로 짠다.
9. 정리 카드, 오답 노트, 연속 기록이 쌓인다.

![서비스 흐름](doc/images/service-flow.png)

## 누가 무엇을 했나

| 단계 | 한 일 |
|---|---|
| 기획 | 문제 정의, PRD 작성, 화면과 말투 방향 정하기 — 저장소 주인 |
| 1차 개발 | PRD를 받아 꼭 필요한 기능(Must) 구현 — 함께 수업을 듣는 다른 교육생 |
| 마무리와 배포 | 나머지 기능(Should) 완성, 실제 노선과 버스 API 연결, 모델 교체, Vercel·Railway 배포 — 저장소 주인 |

요구사항은 [PRD.md](PRD.md)에 원안 그대로 두고, 개발 중 생긴 모호한 점과 결정은 [DECISION.md](DECISION.md)에 기록했다(DEC-001~099).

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

![아키텍처](doc/images/architecture.png)

| 부분 | 쓰는 것 | 설명 |
|---|---|---|
| 프론트 | React + Vite PWA | 아이폰 Safari 홈 화면 앱 우선. Vercel에 배포 |
| 백엔드 | FastAPI, SQLite, Chroma, PyMuPDF | 기록 저장, 교재 검색, PDF 페이지 추출. Railway에 배포, 볼륨 `/data`에 저장 |
| AI | OpenAI `gpt-5.4-mini`, `gpt-4o-mini-tts` | 계획 에이전트는 `ANTHROPIC_API_KEY`가 있으면 Claude, 없으면 OpenAI를 쓴다. 지금 배포본은 OpenAI만 쓴다. 목소리는 OpenAI TTS다 |
| 교재 검색 | OpenAI 임베딩 `text-embedding-3-small` | `EMBED_PROVIDER=openai`일 때. 없으면 내 컴퓨터에서 bge-m3를 돌린다. 작은 서버에서는 openai로 둔다(DEC-097) |
| 노션 | 노션 API | 페이지 글을 읽어 PDF와 같은 길로 저장한다. 몇 분 걸릴 수 있어 서버가 뒤에서 읽고 화면에 진행을 보여 준다(DEC-099) |
| 버스 정보 | 국토교통부 TAGO API | 버스노선·버스위치·버스도착 정보. 예상 소요 시간은 주지 않아서, 오늘 버스가 지나온 속도와 내가 탄 기록으로 이동 시간을 맞춘다(DEC-098) |
| 배포 | Vercel + Railway | `main`에 push하면 자동으로 새로 배포한다 |

버스 기능은 `DATA_GO_KR_API_KEY`가 있어야 하고, 푸시 알림은 `pywebpush`와 VAPID 키가 있어야 켜진다(DEC-090·091). 없으면 시간 기준과 앱 안 알림으로 동작한다. 노션 가져오기는 `NOTION_TOKEN`(노션 연결의 비밀 값)이 있어야 하고, 그 연결을 추가한 페이지만 읽는다.

## 지키는 약속

- API 키와 비밀번호는 환경 변수로만 넣는다. `.env`, `data/`, 교재 PDF는 커밋하지 않는다.
- 모든 API는 비밀번호 로그인 뒤에만 열린다.
- 폰 GPS는 쓰지 않는다. 탄 버스 번호판 정보는 내리면 지운다.

## 아직 확인하지 못한 것

- 실제 버스 안에서의 버스 따라가기와 하차·환승 알림, 막히는 길 반영(2026-12-15에 고침, 가짜 버스 데이터로만 확인)
- 푸시 알림(VAPID 키 미설정), 안드로이드

구현 현황은 [doc/tasks/README.md](doc/tasks/README.md)의 state 열을 본다.

## 실행 방법

준비물: git, Node.js(npm), [uv](https://docs.astral.sh/uv/)(Python 3.12를 받아 준다), make. 처음이면 `./init.sh --check`로 점검한다.

터미널 두 개를 쓴다. 백엔드와 프론트를 동시에 켜 두어야 한다. 모두 저장소 맨 위 폴더에서 시작한다.

**1) 백엔드 (터미널 1)** — http://localhost:8000

```bash
cd backend
uv sync
cp .env.example .env
uv run uvicorn app.main:app --reload --port 8000
```

`cp` 다음에 `backend/.env`를 열어 값을 채운다. 이 파일은 커밋하지 않는다.

| 이름 | 꼭 필요? | 설명 |
|---|---|---|
| `OPENAI_API_KEY` | 필수 | 계획·목소리·교재 검색 |
| `APP_PASSWORD` | 필수 | 로그인 비밀번호(내가 정한다) |
| `DATA_GO_KR_API_KEY` | 버스 기능에 필요 | 없으면 시간 기준으로 동작 |
| `EMBED_PROVIDER` | 권장 `openai` | 비우면 내 컴퓨터에 bge-m3(약 2GB)를 받는다 |
| `ANTHROPIC_API_KEY` | 선택 | 있으면 계획을 Claude가 짠다 |
| `NOTION_TOKEN` | 선택 | 노션 가져오기에만 쓴다 |

**2) 프론트 (터미널 2)** — http://localhost:5173 (`/api`는 8000으로 넘겨 준다)

```bash
cd frontend
npm install
npm run dev
```

같은 와이파이의 아이폰에서 보려면 `npm run dev -- --host`로 켠다.

**3) 확인 (저장소 맨 위 폴더에서)**

```bash
make check    # AGENTS.md 100줄, pytest, lint, build
```

브라우저에서 http://localhost:5173 을 열고 `APP_PASSWORD`로 로그인한다. 설정 › 교재에서 강의 PDF를 올리거나 노션 페이지를 추가한 뒤 홈에서 "출발하기"를 누르면 계획이 만들어진다.

- 교재·기록·음성 파일은 로컬 `data/`에 저장된다(커밋하지 않음).
- 화면에 나오는 정류장·기록 사진은 예시 데이터다.
- 서비스 워커·Web Push·잠금화면 재생은 HTTPS에서만 동작하므로 아이폰 확인은 배포 주소에서 한다.
