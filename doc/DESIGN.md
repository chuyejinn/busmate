# DESIGN.md

BUSMATE 화면·디자인 기준 문서다. 코딩 에이전트는 화면을 만들거나 고칠 때 이 문서와 `design/` 폴더를 먼저 본다.

## 0. 기준과 우선순위

1. **[SPEC.md](SPEC.md) 11장 "디자인 (FR-015)"** 이 최종 기준이다. 값이 다르면 SPEC을 따른다.
2. **의뢰인 와이어프레임** (`design/wireframes/`, 원문 PDF에서 추출, 아이폰 17 402×874 기준) 이 레이아웃 기준이다.
3. **이번 제작 시안** (`design/screens/`, `design/prototype.html`) 은 1·2를 그대로 옮긴 구현 참고본이다. 원본에 그림이 없던 상태(아래 6장)는 SPEC 글을 근거로 채웠다.

문서에 없는 화면·색·컴포넌트를 새로 만들지 않는다(AGENTS.md 프로젝트 조건).

## 1. 파일

| 경로 | 내용 |
|---|---|
| `design/prototype.html` | 클릭되는 프로토타입(18개 화면, 단일 파일, 오프라인 동작). 브라우저로 열면 "프로토타입 / 전체 화면 / 컬러 시스템" 3개 보기와 원본 나란히 비교가 있다. 화면별 HTML·CSS 구조를 그대로 참고해도 된다 |
| `design/screens/*.png` | 시안 18장 (402×874, @2x) |
| `design/wireframes/*.png` | 의뢰인 원본 와이어프레임 18장 |
| `design/tokens.css` | 디자인 토큰 CSS 변수. 프론트 전역 스타일에서 그대로 import |
| `design/tokens.figma-variables.json` | 같은 토큰의 피그마 변수(DTCG) 형식 |

## 2. 토큰

`design/tokens.css`를 import하고 아래 변수만 쓴다. 이 목록 밖의 색은 금지다.

### 색

| 변수 | 값 | 쓰는 곳 |
|---|---|---|
| `--bg-charcoal` | `#18181D` | 앱 바탕 |
| `--bg-black` | `#000000` | 듣기·퀴즈·잠금화면 바탕 |
| `--surface-card` | `#222228` | 카드·시트 |
| `--surface-tile` | `#2A2A31` | 버튼·아이콘 타일·선택된 줄 |
| `--line-divider` | `#2E2E35` | 구분선, 빈 진행 막대 |
| `--line-border` | `#3A3A42` | 테두리, 점선(쉬는 날·오답·추가) |
| `--accent-coral` | `#FF6A4D` | 주 버튼·진행·지금 위치·완료 체크·선택 상태. 포인트 색은 이것 하나 |
| `--accent-coral-14` | `rgba(255,106,77,0.14)` | 아이콘 타일·D+N 칩·"내일은 이것부터" 카드 바탕 |
| `--accent-peach` | `#FFD2C4` | 버스 번호 칩만 |
| `--text-primary` | `#F5F2EF` | 본문(웜화이트) |
| `--text-secondary` | `#CBC7C3` | 보조 본문 |
| `--text-tertiary` | `#9C9AA3` | 설명 |
| `--text-disabled` | `#6E6C75` | 비활성·완료·선택 안 된 탭 |

규칙: 그라데이션 금지. 그림자 없이 명도 차이와 1px 선으로 구분. 오답은 빨강 대신 회색 + 점선. 코랄 바탕 위 글자는 차콜(`--bg-charcoal`).

### 글꼴

Pretendard(OFL, npm `pretendard`). 숫자는 `font-variant-numeric: tabular-nums`.

| 용도 | 크기/굵기 | 예 |
|---|---|---|
| 제목 | 28/700 | 오늘 출근길, 110분 공부해요 |
| 섹션 | 20/700 | 오늘은 어디로 가세요? |
| 카드 제목 | 16~18/600 | 어제 오답 퀴즈 |
| 본문 | 15~16/400~500 | 풀링은 크기를 줄이고… |
| 설명 | 13/400 (최소 11~12는 칩·범례만) | 흔들리는 구간 · O/X 5문제 |
| 버튼 | 17/700 | 출발하기 |
| 큰 숫자(시안 값) | 티켓 시각 29/700, 총 공부 시간·D+N 44/800, 퀴즈 문제 28/700(귀)·22/700(눈), 보기 21/700, 잠금 시계 86/700 | |

### 간격·라운드·모션

- 간격: 4px 단위. 화면 좌우 24, 카드 안쪽 20, 리스트 줄 사이 12~16, 붙은 요소 8
- 라운드: 카드 20, 컨디션 카드·주 버튼 16, 아이콘 타일 12(40px)·10(32px), 칩·토글·스위치 999, 시트 위쪽 24(`--radius-sheet`), 막대·범례 점 2(`--radius-bar`)
- 모션: 누름 120ms(scale .97), 토글 200ms, 시트 320ms, `cubic-bezier(0.22, 0.61, 0.36, 1)`. 튕김·패럴랙스·반짝이 로딩 없음. 미션 체크는 취소선이 그어지는 효과. 진행 막대 늘어남 400ms(`--dur-progress`), 진행 중 표시 한 바퀴 800ms(`--dur-spin`)
- SPEC 11장에 없는 막대 라운드·진행 모션 3개는 시안(`prototype.html`) 값을 토큰으로 옮긴 것이다(DECISION.md)

## 3. 컴포넌트

| 컴포넌트 | 규격 | 쓰는 화면 |
|---|---|---|
| 주 버튼 | 240×56, r16, 코랄 바탕 + 차콜 17/700. 시트·폼 하단은 좌우 24 꽉 채움 | 1, 1-3, 1-4, 1-5, 2, 3-2, 10 |
| 티켓 카드 | 카드 r20, 높이 약 92. 출발 시각/설명 · 선 · 버스 칩 · 선 · 도착 시각/설명 + 꺾쇠. 누르면 1-3 | 1 |
| 버스 번호 칩 | 피치 바탕 + 차콜 12/700, 높이 22(목록) · 30(노선 추가) · 40(환승 대기), r999 | 1, 1-4, 2, 3, 3-2, 7 |
| D+N 칩 | 코랄 14% 바탕 + 코랄 14/700, 높이 30 | 1, 1-2 |
| 회색 칩 | 타일 바탕 + 보조 글자 11/700 ("환승", "하차") | 2, 7 |
| 컨디션 카드 | 3개 균등, 높이 96, r16, 배터리 아이콘 + 이름 + 설명. 선택 = 코랄 1.5px 테두리 + 코랄 14% 바탕 + 코랄 아이콘·설명 | 1 |
| 아이콘 타일 | 40px r12 (목록) / 32px r10 (설정). 기본 타일 바탕, 강조는 코랄 14% + 코랄 아이콘 | 1-2, 1-3, 2, 8, 9 |
| 아이콘 | 선 아이콘 1.7px, 24px 기본. `prototype.html`의 인라인 SVG와 같은 모양 | 전체 |
| 하단 탭 | 높이 84, 위 1px 구분선, 4개(홈/노선 미션/오답 노트/설정). 선택 탭만 흰색(홈은 채운 아이콘), 나머지 `--text-disabled`. 듣기·퀴즈에서는 숨김 | 1, 1-2, 7, 8, 9 |
| 시트 | 카드 바탕, 위 r24, 손잡이 40×4, 스크림 검정 60%, 320ms로 올라옴 | 1-3, 8 |
| 세그먼트 | 차콜 바탕 r999 안에 선택 칸 타일 바탕 | 1-3(버스/지하철), 9-2 |
| 귀/눈 토글 | 1px 테두리 r999, 선택 = 웜화이트 바탕 + 검정 글자 | 3, 3-1, 3-2 |
| 노선 진행 막대 | 4px 선, 지나온 곳 흰색, 남은 곳 구분선 색, 환승 지점 끊김, 지금 위치 코랄 12px 점, 아래 버스 번호·"환승"·도착 시각 | 3, 3-1, 3-2 |
| 재생 조작 | 다시·속도 68px 원(1px 테두리), 재생 92px 코랄 원 + 검정 아이콘 | 3, 3-1, 3-2 |
| 단계 목록 | 28px 원(완료 코랄 + 차콜 체크, 진행 중 도는 테두리, 대기 회색 점) + 세로 연결선(완료 구간 코랄) | 1-5 |
| 스위치 | 52×32, 켬 = 코랄 | 9-1 |
| 요일 칩 | 44×44 r12, 선택 코랄 + 차콜 글자, 아님 점선 테두리 | 9-1 |

## 4. 화면 흐름

```mermaid
flowchart LR
  H[1 홈] -->|티켓| S[1-3 노선 시트]
  S -->|새 노선 추가| N[1-4 새 노선]
  N -->|저장| S
  H -->|출발하기| M[1-5 계획 만드는 중]
  S -->|출근길로 출발하기| M
  M -->|계획 보기| P[2 계획 확인]
  P -->|이대로 시작| L[3-1 듣기]
  L <-->|구간| Q4[4 퀴즈 귀]
  L <-->|눈 모드| Q5[5 퀴즈 눈]
  Q4 -. 화면 끔 .-> LS[6 잠금화면 퀴즈판]
  L -->|2정거장 전| T[3 환승 직전]
  T -->|하차| W[3-2 환승 대기]
  W -->|8106번에 탔어요| L
  L -->|하차 알림 · 오늘은 여기까지| C[10 정리 카드]
  C -->|홈으로| H
  H --- TAB{하단 탭}
  TAB --> MI[7 노선 미션]
  TAB --> WR[8 오답 노트]
  TAB --> SE[9 설정]
  SE --> SK[9-1 연속 기록]
  SE --> AD[9-2 고급]
```

## 5. 화면별 스펙

시안의 예시 값(06:50, 302 → 8106, CNN 풀링층 등)은 SPEC 1장의 예시 노선과 와이어프레임 문구를 그대로 쓴 것이다. 실제 화면에서는 API 값으로 채우고, 고정 문구는 `VOICE_COPY`에서 읽는다.

### 1. 홈 첫 화면

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/01-home.png" width="260" alt="1 홈 첫 화면 시안"></td><td><img src="../design/wireframes/01-home.png" width="260" alt="1 홈 첫 화면 원본"></td></tr></table>

- SPEC: 3.1 · 경로(제안): `/`
- 구성: 맨 위 `APP_NAME` + 연속 기록 칩 D+N, 날짜·모드 한 줄, 인사(28/700, 분 숫자만 코랄), 티켓 카드, 컨디션 카드 3개, 출발 버튼(위에서 583px = 화면 2/3), 안내 한 줄, 하단 탭
- 동작: 티켓 → 1-3 시트, 컨디션 단일 선택(기본 보통), 출발하기 → 1-5, 아래로 스크롤하면 1-2

### 1-2. 홈 스크롤 아래

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/01-2-home-scroll.png" width="260" alt="1-2 홈 스크롤 아래 시안"></td><td><img src="../design/wireframes/01-2-home-scroll.png" width="260" alt="1-2 홈 스크롤 아래 원본"></td></tr></table>

- SPEC: 3.1 · 경로(제안): `/` (스크롤)
- 구성: 이번 주 카드(요일 막대: 지난 날 흰색, 오늘 코랄, 쉬는 날 점선 "쉼", 합계·정답률), 최근 공부 목록(아이콘 타일 + 제목 + 설명 + 분)
- 동작: 목록 줄 → 그날 정리 카드(10)

### 1-3. 노선 선택 시트

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/01-3-route-sheet.png" width="260" alt="1-3 노선 선택 시트 시안"></td><td><img src="../design/wireframes/01-3-route-sheet.png" width="260" alt="1-3 노선 선택 시트 원본"></td></tr></table>

- SPEC: 3.2 · 경로(제안): 시트 (홈 위)
- 구성: 홈을 어둡게 덮는 스크림 + 아래에서 올라오는 시트(320ms). 제목 옆 버스/지하철 세그먼트, 옵션 4개(출근·퇴근·노선 없이 시간만·새 노선 추가), 고른 줄은 타일 배경 + 코랄 체크
- 동작: 옵션 단일 선택, 새 노선 추가 → 1-4, "출근길로 출발하기" → 1-5, 스크림 → 닫기

### 1-4. 새 노선 추가

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/01-4-new-route.png" width="260" alt="1-4 새 노선 추가 시안"></td><td><img src="../design/wireframes/01-4-new-route.png" width="260" alt="1-4 새 노선 추가 원본"></td></tr></table>

- SPEC: 2.3 · 경로(제안): `/routes/new`
- 구성: 뒤로 + 제목, 노선 이름 입력, 버스별 피치 칩 + 세로 선 + 탈 곳/내릴 곳 줄, 구간 분, 점선 원 "환승 버스 추가", 예상 이동 시간 카드, 하단 주 버튼(넓게)
- 동작: 노선 저장하기 → 1-3 (Should)

### 1-5. 계획 만드는 중

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/01-5-plan-making.png" width="260" alt="1-5 계획 만드는 중 시안"></td><td><img src="../design/wireframes/01-5-plan-making.png" width="260" alt="1-5 계획 만드는 중 원본"></td></tr></table>

- SPEC: 4.1 · 경로(제안): `/plan/making`
- 구성: 노선 요약 칩 + 취소, 제목(준비되면 바뀜), 진행 막대 + %, 단계 5개(완료 코랄 체크 + 결과 한 줄 / 진행 중 도는 표시 / 대기 회색 점), 계획 보기
- 동작: SSE 단계 이벤트마다 한 줄씩 채움. 다 되면 "계획 보기" 활성 → 2. 취소 → 홈

### 2. 계획 확인

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/02-plan-review.png" width="260" alt="2 계획 확인 시안"></td><td><img src="../design/wireframes/02-plan-review.png" width="260" alt="2 계획 확인 원본"></td></tr></table>

- SPEC: 4.2 · 경로(제안): `/plan/:id`
- 구성: 총 공부 시간 큰 숫자(44/800), 듣기(코랄)/퀴즈(흰색)/정리(회색)/쉬기 막대 + 범례, 계획 이유 카드, 구간 목록(퀴즈·듣기 타일 코랄, 환승·정리 타일 회색, 버스 칩 피치), 퀴즈 방식 안내 + 이대로 시작
- 동작: 이대로 시작 → 3-1

### 3-1. 듣기 · 평소

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/03-1-listen.png" width="260" alt="3-1 듣기 · 평소 시안"></td><td><img src="../design/wireframes/03-1-listen.png" width="260" alt="3-1 듣기 · 평소 원본"></td></tr></table>

- SPEC: 5.2 · 경로(제안): `/trip/:id`
- 구성: 검정 바탕. 추적 방식 + 귀/눈 토글, 노선 진행 막대(지나온 곳 흰색, 지금 위치 코랄 점, 끝에 도착 시각), 환승할 곳 24px + 남은 정류장, 지금 듣는 것 + 진행 막대 + 시간 + 다음 할 것, 다시/재생(코랄 92px 원)/속도, "오늘은 여기까지"
- 동작: 재생/멈춤, 다시(약 10초 뒤로), 속도 0.85→1.0→1.2→1.5 순환, 귀/눈은 다음 문제부터

### 3. 듣기 · 환승 직전

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/03-listen-before-transfer.png" width="260" alt="3 듣기 · 환승 직전 시안"></td><td><img src="../design/wireframes/03-listen-before-transfer.png" width="260" alt="3 듣기 · 환승 직전 원본"></td></tr></table>

- SPEC: 5.3 · 경로(제안): `/trip/:id`
- 구성: "2정거장 남았어요 · 곧 내려요"(코랄), 환승 버스 도착 카드(피치 칩 + "내리고 4분 뒤 도착해요" + 기준 시각)
- 동작: 하차 후 → 3-2

### 3-2. 환승 대기

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/03-2-transfer-wait.png" width="260" alt="3-2 환승 대기 시안"></td><td><img src="../design/wireframes/03-2-transfer-wait.png" width="260" alt="3-2 환승 대기 원본"></td></tr></table>

- SPEC: 5.3 · 경로(제안): `/trip/:id`
- 구성: "OO 정류장에서 환승 중", 피치 칩(큰) + "3분 뒤 도착", 1분 요약 듣기, 큰 "8106번에 탔어요" 버튼
- 동작: 탔어요 → 다음 구간(귀 모드면 듣기, 눈 모드면 4지선다 가능)

### 4. 퀴즈 귀 모드

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/04-quiz-ear.png" width="260" alt="4 퀴즈 귀 모드 시안"></td><td><img src="../design/wireframes/04-quiz-ear.png" width="260" alt="4 퀴즈 귀 모드 원본"></td></tr></table>

- SPEC: 6.1–6.3 · 경로(제안): `/trip/:id/quiz`
- 구성: 검정 바탕. 퀴즈 n/N · 모드 + 주제, 진행 막대(맞힘 코랄, 지금 흰색), 문제 28/700, 답 안내(처음 3번만), 아래를 반반 나눈 O / X 큰 터치 영역
- 동작: 왼쪽 = O, 오른쪽 = X, 길게 = 다시 듣기. 답 뒤: 누른 칸 코랄(정답)/회색(오답), 결과 + 해설 + 출처, 다음 문제

### 5. 퀴즈 눈 모드

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/05-quiz-eye.png" width="260" alt="5 퀴즈 눈 모드 시안"></td><td><img src="../design/wireframes/05-quiz-eye.png" width="260" alt="5 퀴즈 눈 모드 원본"></td></tr></table>

- SPEC: 6.1–6.3 · 경로(제안): `/trip/:id/quiz`
- 구성: 문제는 위쪽 약 1/4, 아래 3/4을 2×2 칸으로 가장자리까지 꽉 채움, 번호 원 + 보기 21/700
- 동작: 칸 전체가 터치 영역. 답 뒤 누른 칸 코랄/회색 점선, 정답 칸에 "정답"

### 6. 잠금화면 퀴즈판

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/06-lock-screen-quiz.png" width="260" alt="6 잠금화면 퀴즈판 시안"></td><td><img src="../design/wireframes/06-lock-screen-quiz.png" width="260" alt="6 잠금화면 퀴즈판 원본"></td></tr></table>

- SPEC: 6.2 · 경로(제안): (OS 잠금화면)
- 구성: Media Session 제목 "O면 ⏭ / X면 ⏮", 부제에 문제. ⏮ 아래 X, ⏭ 아래 O
- 동작: 앱 UI가 아니라 MediaMetadata + nexttrack/previoustrack 핸들러로 만든다. 답하면 제목을 듣기용("CNN 복습 3 / 5")으로 되돌림

### 10. 정리 카드

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/10-summary-card.png" width="260" alt="10 정리 카드 시안"></td><td><img src="../design/wireframes/10-summary-card.png" width="260" alt="10 정리 카드 원본"></td></tr></table>

- SPEC: 7 · 경로(제안): `/summary/:id`
- 구성: 도착 정류장·시각, "오늘 N시간 N분 공부했어요"(시간 코랄), 정답률·미션·연속 기록 3칸, 오늘 배운 3가지(코랄 번호 + 출처), "내일 출근길은 이것부터" 카드(코랄 14% 바탕 + 코랄 제목), 홈으로
- 동작: 홈으로 → 1

### 7. 노선 미션 탭

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/07-route-mission.png" width="260" alt="7 노선 미션 탭 시안"></td><td><img src="../design/wireframes/07-route-mission.png" width="260" alt="7 노선 미션 탭 원본"></td></tr></table>

- SPEC: 8.1 · 경로(제안): `/missions`
- 구성: 굵은 세로 노선(지나온 곳 흰색, 남은 곳 회색, 환승 기다림 점선), 정류장 원(도착은 코랄), 구간마다 버스 칩 + 설명, 지금 위치 코랄 버스 아이콘 + "지금 여기", 미션 체크(코랄 체크 + 취소선 + 흐린 글씨), 완료 수/전체
- 동작: 손으로 체크 못 함. 해내면 자동 체크 + "띵" + 취소선 그어지는 효과

### 8. 오답 노트 탭

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/08-wrong-notes.png" width="260" alt="8 오답 노트 탭 시안"></td><td><img src="../design/wireframes/08-wrong-notes.png" width="260" alt="8 오답 노트 탭 원본"></td></tr></table>

- SPEC: 8.2 · 경로(제안): `/wrong`
- 구성: "한 번에 다시 풀기" 카드, 개념 목록(개념명 18/700, 출처·날짜, 연속 맞힘 점 2개 + "연속 n / 2"), 하단 안내, 비면 "아직 다시 볼 개념이 없어요"
- 동작: 한 번에 다시 풀기 → 퀴즈. 개념 → 시트(해설 다시 듣기 / 내가 틀린 문제 보기 / 교재 페이지 보기 / 지금 다시 풀기)

### 9. 설정 탭

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/09-settings.png" width="260" alt="9 설정 탭 시안"></td><td><img src="../design/wireframes/09-settings.png" width="260" alt="9 설정 탭 원본"></td></tr></table>

- SPEC: 8.3 · 경로(제안): `/settings`
- 구성: 목소리 3개 라디오 + 미리 듣기 필, 퀴즈 기본 방식 2칸(선택 = 웜화이트 바탕), 내 노선 / 교재 PDF / 연속 기록 / 고급 줄(32px 타일 + 값 + 꺾쇠), 로그아웃
- 동작: 연속 기록 → 9-1, 고급 → 9-2

### 9-1. 연속 기록

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/09-1-streak.png" width="260" alt="9-1 연속 기록 시안"></td><td><img src="../design/wireframes/09-1-streak.png" width="260" alt="9-1 연속 기록 원본"></td></tr></table>

- SPEC: 3.5, 8.3 · 경로(제안): `/settings/streak`
- 구성: D+N(44/800 코랄) + 남은 보호권(방패 타일), 공부하는 날 7칸(선택 코랄, 아님 점선), 공휴일/저녁 알림 스위치, 인정 기준 안내
- 동작: 요일 토글, 스위치 토글(200ms)

### 9-2. 고급

<table><tr><td align="center"><b>시안 (이번 제작)</b></td><td align="center"><b>의뢰인 와이어프레임</b></td></tr>
<tr><td><img src="../design/screens/09-2-advanced.png" width="260" alt="9-2 고급 시안"></td><td><img src="../design/wireframes/09-2-advanced.png" width="260" alt="9-2 고급 원본"></td></tr></table>

- SPEC: 8.3 · 경로(제안): `/settings/advanced`
- 구성: 알림 방식 3칸 세그먼트(소리/진동/둘 다) + 설명
- 동작: 단일 선택

## 6. 원본 그림이 없어 SPEC 글로 채운 부분

| 화면 | 채운 내용 | 근거 |
|---|---|---|
| 1-5 | 단계가 한 줄씩 채워지는 진행 상태(대기 회색 점 → 도는 표시 → 코랄 체크), 진행 막대 + % | SPEC 4.1 |
| 4, 5 | 답한 뒤 상태: 누른 칸 코랄(정답)/회색 점선(오답), 정답 칸 "정답", 결과("띵, 정답!" / "뚱, 정답은 X예요") + 해설 한 줄 + 출처, "다음 문제" | SPEC 6.3, 11장 오답 표시 |
| 8 | 개념을 누르면 여는 시트(4가지) | SPEC 8.2 |

## 7. 구현 메모

- 화면 기준 크기 402×874, 360~430 너비에서 늘고 줄어든다(SPEC 10장). 고정 px 대신 좌우 24 여백 + 유연한 너비.
- 홈 출발 버튼은 화면 높이 2/3 지점(874 기준 위에서 약 583px).
- 듣기·퀴즈 화면은 Wake Lock으로 꺼짐 방지(화면을 켜 둘 때), 하단 탭 숨김.
- 잠금화면 퀴즈판(6)은 앱 화면이 아니라 Media Session으로 만든다. 시안은 실제 아이폰에서 보일 모습의 참고다.
- `prototype.html`은 참고용 정적 파일이다. 앱 코드는 React 컴포넌트로 새로 만들고 이 파일을 import하지 않는다.
