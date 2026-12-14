# task1 · 앱 뼈대 UI

## id

F01 · 근거: FR-001~006이 쓰는 화면, FR-018 하단 탭 모양 · SPEC 3.1, 4.1, 4.2, 5.2, 6.1, 7, 8, 10, 11 · DESIGN 1, 1-5, 2, 3-1, 4, 5, 8, 9, 10

## behavior

기능 없이 **눈으로 볼 수 있는 화면 뼈대**부터 만든다. 모든 값은 `frontend/src/mock.js` 한 파일의 더미 데이터(SPEC 1장 예시 노선, DESIGN 시안 문구)로 채우고, 이후 task에서 API 값으로 바꾼다.

- 화면(React 컴포넌트, 라우팅): 홈(1) → 계획 만드는 중(1-5, 단계 5개를 1초 간격으로 채우는 더미 진행) → 계획 확인(2) → 듣기 평소(3-1) → 퀴즈 귀(4) / 눈(5) → 정리 카드(10) → 홈. 하단 탭 4개 중 오답 노트(8)·설정(9)은 화면, 노선 미션(7)은 "준비 중" 빈 화면.
- 디자인: `design/tokens.css` 변수와 Pretendard만, 402×874 기준·360~430 대응, DESIGN 3장 컴포넌트 규격(주 버튼, 티켓 카드, 컨디션 카드, 재생 조작, 4칸 보기 등). 듣기·퀴즈는 검정 바탕 + 탭 숨김.
- 상수: `APP_NAME`, `VOICE_COPY`(화면 문구)를 상수 파일에서 읽는다.
- 화면 안 조작은 화면 이동과 선택 상태 표시만(컨디션 단일 선택, 귀/눈 토글, 4칸·반반 터치 시 코랄/회색 표시).

하지 않는 것: 백엔드 호출, 로그인, 오디오 재생, Should 전용 화면(1-2, 1-3, 1-4, 3, 3-2, 7 내용, 9-1, 9-2).

## verification

```bash
cd frontend && npm run lint && npm run build
npm run dev   # http://localhost:5173
```

- e2e_tester: 402×874에서 위 흐름을 처음부터 끝까지 클릭, 화면마다 스크린샷을 `design/screens/` 같은 번호 시안과 비교, 콘솔 오류 0.
- 사람 확인: 브라우저(또는 같은 와이파이 폰)로 열어 홈 → 출발하기 → 계획 보기 → 이대로 시작 → 퀴즈 → 정리 카드 → 홈으로를 눌러 본다. 탭 4개를 눌러 본다. 시안과 나란히 놓고 색·글자 크기·배치가 같은지 본다.

## state

passing

## evidence

- 기록할 것: 화면별 스크린샷(`.playwright-mcp/`)과 시안 비교 메모(다른 점 목록), lint·build 출력, evaluator 3개 리뷰 결과(Verdict)

### verifier 기록 (2026-12-09 15:44 KST, loop 1/3)

- 판정: 미완료. state는 `active`로 둔다. 남은 것은 verification의 "사람 확인" 결과뿐이다.
- evaluator 최종 Verdict(회차 1): static_reviewer PASS · unit_tester PASS · e2e_tester PASS. blocker·major 0건, minor만 있음.
- verifier가 다시 실행한 커맨드:
  - `cd frontend && npm run lint`: oxlint exit 0, 경고 없음
  - `cd frontend && npm run build`: 통과. PWA precache 5 entries(257.83 KiB), dist/sw.js 생성. dist 17MB, Pretendard 글꼴 파일 18개(정적 import 때문, 사용자 결정 사항)
  - `cd backend && uv run pytest -q`: 1 passed
- PRD 7.2 Acceptance Criteria: 이 task에 직접 걸린 체크박스는 없다. task1은 더미 데이터 화면 뼈대라 FR-001~006의 체크박스(업로드·계획 시간·재생·채점·오답 연결·로그인)는 API task에서 충족한다. 그래서 task 파일 behavior 항목을 인수 기준으로 썼다.
- behavior 항목별 근거:
  1. 흐름 1 → 1-5(1초 간격 5단계) → 2 → 3-1 → 4/5 → 10 → 1: unit_tester 임시 테스트 `full flow`, 1-5 단계 테스트(11 passed) · e2e 시나리오 1~10. 스크린샷 e2e-t1-01-home ~ e2e-t1-13-summary
  2. 하단 탭 4개, 8·9 화면, 7 "준비 중이에요": unit `tabs switch screens` · e2e 시나리오 11~13(e2e-t1-14-missions, 15-wrong, 16-settings, 17-settings-selected)
  3. 디자인(토큰 변수만, Pretendard, 402×874·360~430, 듣기·퀴즈 검정 바탕+탭 숨김): static 리뷰 "src 안 hex/rgba 0, 색은 tokens.css 변수" · unit grep 0건, `.screen.black`·탭 없음 검사 · e2e 시나리오 1(Pretendard 400/600/700/800 로드, 버튼 240×56 r16), 6(바탕 rgb(0,0,0), nav 없음), 14(360×780·430×932에서 9개 경로 가로 넘침 0)
  4. `APP_NAME`·`VOICE_COPY` 상수: static 리뷰 코드 규칙 항목 · unit 로고 = APP_NAME, JSX 한글 리터럴 0
  5. 조작은 이동·선택 표시만(컨디션 단일 선택, 귀/눈 토글, 반반·4칸 코랄/회색): unit 단일 선택·퀴즈 표시·답 잠금 테스트 · e2e 시나리오 2, 7, 8
  6. 하지 않는 것(백엔드 호출·로그인·오디오 없음): static·unit grep에서 fetch/axios//api 0건 · e2e 네트워크 요청은 정적 파일뿐
- 스크린샷: `/home/asus/david/1209/manito/.playwright-mcp/e2e-t1-01-home.png` ~ `e2e-t1-19-listen-360.png` 19개가 있음을 확인했다(cleaner가 지울 수 있음). e2e_tester가 화면에서 확인한 내용: 01 홈·02 계획 확인·03-1 듣기·05 눈 퀴즈·08 오답 노트·09 설정·10 정리 카드가 같은 번호 시안과 색·글자 크기·배치가 같다. 정답 칸은 코랄에 차콜 글자, 오답 칸은 회색 점선이다. 콘솔 오류 0, 경고 0, 네트워크 실패 0.
- 시안과 다른 점(범위 밖이거나 minor): 1-5의 '처음부터 다시 보기' 없음, 눈 퀴즈에서 고정 '다음 문제' 버튼이 3·4번 칸 아래쪽을 가림, 재생 버튼·O/X 칸 접근성 이름 없음, 귀/눈 상태가 새로고침하면 귀로 돌아감, 정의되지 않은 `sp` 클래스(PlanReview.jsx:24), 3-1 라벨 위치 숫자가 코드에 있음
- 남은 것: verification의 사람 확인(브라우저 또는 같은 와이파이 폰에서 홈 → 출발하기 → 계획 보기 → 이대로 시작 → 퀴즈 → 정리 카드 → 홈으로, 탭 4개, 시안과 색·글자 크기·배치 비교) 결과가 아직 없다. 사용자 결정 사항: Pretendard 정적 import(빌드 17MB) 유지 또는 `--font`를 'Pretendard Variable'로 변경, 프론트 테스트 러너(vitest) 추가 여부

### verifier 기록 (2026-12-09 16:02 KST, loop 2/3)

- 판정: 미완료. state는 `active`로 둔다. 사람 확인 결과가 아직 없다. 코드 결함은 없다.
- evaluator 최종 Verdict(회차 2): static_reviewer PASS · unit_tester PASS · e2e_tester PASS. blocker·major 0건. generator는 이번 회차에 코드를 바꾸지 않았다(changed_files 없음).
- verifier가 다시 실행한 커맨드:
  - `cd frontend && npm run lint`: oxlint exit 0
  - `cd frontend && npm run build`: 통과. PWA precache 5 entries(257.83 KiB), dist/sw.js 생성
  - `cd backend && uv run pytest -q`: 1 passed
- PRD 7.2: 이 task에 직접 걸린 체크박스 0개(1회차 기록과 같음). behavior 6항목을 인수 기준으로 썼고 6/6 근거가 있다.
  1. 흐름: unit 임시 테스트 11 passed(`full flow`, `eye toggle → 4-cell quiz → summary → home`, `listen stop → summary; making cancel → home`) · e2e 시나리오 1~11, 16
  2. 탭 4개·8·9 화면·7 준비 중: unit `tabs switch screens and mark active`, `wrong notes redo → quiz`, `settings voice and mode single-select` · e2e 시나리오 12~14
  3. 디자인: static/unit grep hex·rgba·gradient 0건 · e2e 시나리오 5(rgb(0,0,0), nav 없음), 10(정답 칸 rgb(255,106,77), 글자 rgb(24,24,29)), 15(360/402/430에서 9개 경로 가로 넘침 없음), Pretendard 400~800 로드
  4. 상수: unit `home renders APP_NAME` · static 코드 규칙 항목
  5. 조작은 이동·선택 표시만: unit `condition single select`, `ear quiz...locked after answer`, `eye correct pick coral` · e2e 시나리오 2, 6~10
  6. 하지 않는 것: static·unit grep fetch/axios//api 0건 · e2e 정적 파일이 아닌 네트워크 요청 0건
- 스크린샷: `/home/asus/david/1209/manito/.playwright-mcp/e2e-r2-01-home.png` ~ `e2e-r2-16-quiz-ear-correct.png` 18개가 있음을 확인했다(cleaner가 지울 수 있음). e2e_tester 확인 내용: 01 홈(BUSMATE, D+4, 110분 코랄, 컨디션 3칸), 02 계획 확인(1시간 50분, 4색 막대, 구간 4줄), 03-1 듣기(검정 바탕, 탭 없음), 05 눈 퀴즈 2×2, 08·09·10 화면이 같은 번호 시안과 배치·문구·색이 같다. 콘솔 error 0, warning 0.
- 남은 minor(완료를 막지 않음): 귀 퀴즈 오답 때 정답 칸 '정답' 표시 없음, 1-5 '처음부터 다시 보기' 없음, 눈 퀴즈 고정 '다음 문제' 버튼이 3·4번 칸을 가림, 재생 버튼·O/X 칸 접근성 이름, 새로고침 시 귀 모드로 돌아감, `sp` 클래스, 토큰 밖 모션·라운드 값
- 남은 것: verification의 사람 확인 결과(브라우저 또는 폰에서 흐름·탭 4개·시안 비교). 사용자 결정 사항: Pretendard 정적 import(dist 17MB) 유지 여부, vitest 추가 여부

### verifier 기록 (2026-12-09 16:31 KST, verify_only, loop 2/3)

- 판정: 완료. state를 `passing`으로 바꾼다.
- evaluator 최종 Verdict(회차 2): static_reviewer PASS · unit_tester PASS · e2e_tester PASS(위 기록 그대로, blocker·major 0건)
- 사람 확인(verification 항목): 사용자가 브라우저에서 홈 → 출발하기 → 계획 만드는 중 → 계획 보기 → 이대로 시작 → 퀴즈 → 정리 카드 → 홈으로, 하단 탭 4개를 직접 눌러 보고 `design/screens` 시안과 비교함: "시안과 같음"(2026-12-09 16:30 KST)
- 사람 확인 뒤 바뀐 것: 글꼴을 Pretendard 가변 글꼴 한 파일로 변경(`frontend/src/index.css`가 `pretendardvariable.css` 불러옴, `design/tokens.css` `--font` 맨 앞에 'Pretendard Variable'). 같은 서체의 가변판이라 모양 변화는 없고, 사용자 결정으로 DECISION.md "글꼴은 Pretendard 가변 글꼴 한 파일"(커밋 84c34c2)에 기록됨. 1·2회차에 남은 사용자 결정 사항(정적 import 17MB) 해소
- verifier가 다시 실행한 커맨드:
  - `cd frontend && npm run lint`(oxlint): exit 0
  - `cd frontend && npm run build`: 통과. 글꼴 파일 1개(PretendardVariable woff2 2,057.68 kB), dist 2.3MB(전 17MB), PWA precache 5 entries(256.11 KiB), dist/sw.js 생성
  - `cd backend && uv run pytest -q`: 1 passed
- PRD 7.2: 이 task에 직접 걸린 체크박스 0개(FR-001~006 체크박스는 API task에서 충족). task behavior 6항목을 인수 기준으로 썼고 6/6 근거 있음(2회차 기록의 테스트·e2e 시나리오 + 사람 확인)
- 스크린샷: `/home/asus/david/1209/manito/.playwright-mcp/e2e-r2-01-home.png` ~ `e2e-r2-16-quiz-ear-correct.png`, `e2e-r3-01-home.png` ~ `e2e-r3-13-settings.png`, `e2e-r3-network.txt`가 있음을 확인(cleaner가 지울 수 있음). 확인 내용은 2회차 기록과 같다(홈 BUSMATE·D+4·110분 코랄·컨디션 3칸, 계획 확인 1시간 50분·4색 막대, 듣기·퀴즈 검정 바탕·탭 없음, 눈 퀴즈 2×2, 8·9·10 화면이 시안과 같음). network.txt: 정적 파일 요청만, 모두 200
- 실기기(아이폰) 확인: 이 task verification에 실기기 항목 없음(잠금화면·퀴즈판·이어폰은 task5·task10)
- 남은 minor(완료를 막지 않음, 다음 task에서 다룰 수 있음): 귀 퀴즈 오답 때 정답 칸 표시 없음, 1-5 '처음부터 다시 보기' 없음, 눈 퀴즈 고정 '다음 문제' 버튼이 3·4번 칸을 가림, 재생 버튼·O/X 칸 접근성 이름, 새로고침 시 귀 모드로 돌아감, `sp` 클래스, 토큰 밖 모션·라운드 값
