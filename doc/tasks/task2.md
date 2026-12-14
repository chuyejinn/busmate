# task2 · 비밀번호 로그인·로그아웃

## id

F02 · 근거: FR-006 · SPEC 2.1, 9 (`/auth/login`, `/auth/logout`), PRD 9.4 G11

## behavior

- 로그인 화면: 비밀번호 입력 → `POST /auth/login {password}` → `{token}`. 비밀번호는 환경 변수 `APP_PASSWORD`. 틀리면 401과 해요체 안내.
- 토큰은 서버 세션 테이블(SQLite, `user_id` 포함)에 저장, 앱은 localStorage에 두고 모든 요청에 `Authorization: Bearer`.
- `/auth/login` 외 모든 API는 토큰이 없거나 틀리면 401(초기 검증용 `/health`는 **삭제**한다 — 사용자 결정 2026-12-09, DECISION.md. `tests/test_health.py`도 지우고 인증 검증은 `test_auth.py`가 맡는다). 앱은 401을 받으면 로그인 화면으로.
- 설정(9)의 로그아웃 → `POST /auth/logout` → 세션 삭제, 토큰 삭제, 로그인 화면.
- task1 뼈대 화면은 로그인 뒤에만 보인다.

하지 않는 것: 회원가입·다중 사용자(FR-016), HTTPS 배포(task9).

## verification

```bash
cd backend && uv run pytest tests/test_auth.py -q
cd frontend && npm run lint && npm run build
```

- 테스트: 맞는 비밀번호 → 토큰, 틀린 비밀번호 → 401, 토큰 없이 보호 API → 401, 로그아웃 뒤 같은 토큰 → 401.
- e2e_tester: 첫 접속 → 로그인 화면 → 틀린 비밀번호 안내 → 맞는 비밀번호 → 홈 → 새로고침해도 로그인 유지 → 설정 › 로그아웃 → 로그인 화면.
- 사람 확인: 위 순서를 직접 해 보고, 터미널에서 `curl -i localhost:8000/materials`가 401인지 본다.

## state

passing

## evidence

verifier 재판정 (2026-12-09 17:05 KST, loop 1/3, verify_only)

- 커맨드 재실행 (verifier가 직접 실행)
  - `cd backend && uv run pytest tests/test_auth.py -q`: 11 passed in 0.27s
  - `cd frontend && npm run lint`: oxlint 종료 코드 0, 경고 0건
  - `npm run build`: 성공, generateSW, precache 5 entries (258.82 KiB)
  - `backend/tests/`에는 `test_auth.py`만 있다(`test_health.py` 삭제 확인)
- 스크린샷 `.playwright-mcp/e2e-t2-01-login.png` ~ `e2e-t2-05-after-logout.png` 5개가 지금도 있다(내용은 아래 16:54 기록)
- 사람 확인 (사용자, 2026-12-09 17:04 KST, uvicorn :8000 + npm run dev :5173)
  - ① 처음 열면 로그인 화면 ② 틀린 비밀번호에 안내 문구 ③ 맞는 비밀번호(APP_PASSWORD)로 홈 ④ 새로고침해도 로그인 유지 ⑤ 설정 › 로그아웃 → 로그인 화면: 모두 정상
  - `curl -i localhost:8000/materials` → 401
  - 로그인 화면 디자인(시안 없음)도 괜찮다고 확인
- 판정: 인수 기준 8/8 충족, evaluator 최종 static PASS / unit PASS / e2e PASS, 사람 확인 1건 완료, 실기기 확인 필요 0건 → passing
- PRD 7.2 FR-006 셋째 체크박스("비밀번호 없이 보호 API를 직접 호출해도 학습 자료나 기록을 받을 수 없다") 충족. 첫째(아이폰 홈 화면)·둘째(안드로이드)는 task9 범위. PRD 체크박스는 고치지 않았다

verifier 기록 (2026-12-09 16:54 KST, loop 1/3)

- 커맨드 재실행 (verifier가 직접 실행)
  - `cd backend && uv run pytest tests/test_auth.py -q`: 11 passed in 0.35s
  - `cd frontend && npm run lint`: oxlint 경고 0건
  - `npm run build`: 성공, generateSW, precache 5 entries (258.82 KiB). `frontend/dist`는 git에서 제외된 경로
- curl (generator 임시 서버 :8011, e2e_tester 임시 서버 :8000, 둘 다 임시 DB 사용)
  - 토큰 없이 `/materials` 호출: 401 `{"detail":"로그인이 필요해요"}`. `/docs`도 401
  - 틀린 비밀번호: 401 `{"detail":"비밀번호가 맞지 않아요"}`
  - 로그인 → 로그아웃 204 → 같은 토큰으로 다시 호출: 401
  - 유효 토큰으로 `/health` 호출: 404 (삭제 확인)
- 스크린샷 (e2e_tester, `.playwright-mcp/`, 402×874)
  - 마지막 단계에서 cleaner가 이 파일들을 지운다
  - `e2e-t2-01-login.png`: 첫 접속에서 로그인 화면이 보인다
  - `e2e-t2-02-wrong.png`: verifier가 직접 열어 봤다. BUSMATE 로고, "비밀번호를 입력해요", 부제 "나만 쓰는 앱이라 비밀번호로 잠가 뒀어요", 입력칸 아래 "비밀번호가 맞지 않아요. 다시 입력해 주세요"(해요체), 아래쪽에 코랄색 "들어가기" 버튼이 있다
  - `e2e-t2-03-home.png`: 로그인한 뒤 홈 화면
  - `e2e-t2-04-settings.png`: 설정 화면
  - `e2e-t2-05-after-logout.png`: verifier가 직접 열어 봤다. 로그아웃한 뒤 로그인 화면으로 돌아왔다. 입력칸은 비어 있고(placeholder "비밀번호"), "들어가기" 버튼은 흐리게 비활성화돼 있다
- e2e 측정값
  - 로그인하면 localStorage 토큰은 43자이고, sessions 테이블에 user_id=1인 행이 1개 생긴다
  - 새로고침해도 홈이 유지된다
  - 로그아웃하면 sessions 0행, 토큰 null, 경로 `#/`가 된다
  - 로그아웃 상태에서 `#/settings`나 `#/wrong`로 들어가도 로그인 화면이 보인다
  - task1 흐름(홈 → 계획 → 듣기 → 퀴즈 → 정리 → 홈, 하단 탭 4개)은 회귀 없이 PASS
- evaluator 최종 Verdict (loop 1): static_reviewer PASS / unit_tester PASS / e2e_tester PASS
  - blocker·major 0건. minor만 있다
    - `Bearer null` 헤더
    - 204를 두 번 지정
    - `!= 401` 단언
    - 해요체 문구를 단언하지 않음
    - 가짜 토큰으로도 홈이 보임(task3 이후 해결)
    - 예전 서비스 워커 캐시
- 인수 기준 대응
  - 맞는 비밀번호 → 토큰: test_correct_password_returns_token, e2e 시나리오 3
  - 틀린 비밀번호 → 401과 해요체 안내: test_wrong_password_is_401, e2e 시나리오 2, 스크린샷 02
  - 토큰 없이 보호 API → 401: test_protected_api_without_token_is_401, curl /materials 401, e2e 시나리오 7
  - 로그아웃 뒤 같은 토큰 → 401: test_logout_then_same_token_is_401, e2e 시나리오 8
  - `/health` 삭제: test_health_is_removed
  - 앱이 401을 받으면 로그인 화면으로 돌아감: unit_tester 임시 api_test.mjs, e2e 시나리오 9
  - 로그인 유지와 로그아웃 흐름: e2e 시나리오 1~6, 스크린샷 01~05
  - task1 화면은 로그인 뒤에만 보임: e2e 시나리오 1, 6
- PRD 7.2 FR-006 세 번째 체크박스("비밀번호 없이 보호 API를 직접 호출해도 학습 자료나 기록을 받을 수 없다")
  - 자동 근거로 확인했다: 위 테스트, curl 401, e2e 7·8
  - 첫째(아이폰 홈 화면)와 둘째(안드로이드) 체크박스는 task9 범위다
- 남은 것: 사람 확인
  - 사용자가 위 순서(첫 접속 → 틀린 비밀번호 → 맞는 비밀번호 → 새로고침 → 로그아웃)를 직접 해 본다
  - `curl -i localhost:8000/materials`가 401인지 본다
