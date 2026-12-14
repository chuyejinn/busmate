# task9 · HTTPS 배포·홈 화면 앱

## id

F09 · 근거: FR-006 · SPEC 2.1, 2.4(조건), PRD 9.1(Vercel·Railway), 8장 호환성

## behavior

- 프론트 Vercel, 백엔드 Railway(SQLite·Chroma는 볼륨). 두 곳 모두 HTTPS.
- 프론트가 백엔드 주소를 환경 변수로 받는다. 백엔드는 프론트 도메인에 CORS 허용(토큰 방식이라 쿠키 없음).
- PWA manifest(`APP_NAME`, standalone, 차콜 바탕)와 서비스 워커로 아이폰 Safari "홈 화면에 추가" → 전체 화면 실행.
- 배포 서버에서 bge-m3 인덱싱·검색이 되는지 확인(PRD 9.4 Q4).

하지 않는 것: Web Push 발송(task14·15).

## verification

```bash
cd frontend && npm run build
curl -i https://<railway 주소>/materials   # 401
```

- e2e_tester: 배포 주소에서 지금까지 완료된 흐름(로그인 → 교재 올리기 → 계획). task4 다음으로 당겨 진행하므로(DECISION.md 2026-12-09) 듣기·퀴즈·정리 카드는 각 task에서 이 배포 주소로 확인하고, Must 흐름 전체는 task10 뒤 마감 검수에서 확인한다.
- 사람 확인(실기기 필수): 아이폰 Safari → 공유 → 홈 화면에 추가 → 아이콘으로 실행해 주소창 없이 열리는지, 로그인·교재·계획 흐름이 되는지. 안드로이드 Chrome에서도 같은 흐름.

## state

passing

## evidence

- 사람 확인 추가(2026-12-09 23:40, 프로젝트 담당): 아이폰 Safari에서 홈 화면에 추가한 PWA로 열었을 때 상단 주소창 없이 전체 화면으로 열림 — PRD 7.2 FR-006 체크박스 ① 직접 근거.

- 배포 주소(값만, 비밀 값 제외), curl 401 응답
- 아이폰 홈 화면 실행 화면 사진·화면 기록, 안드로이드 Chrome 화면(PRD 7.2 FR-006 체크박스 1·2)
- 배포 서버 검색 결과(Q4)
- evaluator 3개 리뷰 결과

### 기록 (verifier, 2026-12-09 23:33 KST, verify_only) — passing

- 배포: 메인 세션이 사용자 승인을 받아 직접 배포했다(2026-12-09 23:10~23:30). 에이전트는 Railway 프로젝트 생성 권한이 없어 3회 blocked였다. 프론트 Vercel https://busmate-phi.vercel.app (Root Directory frontend, VITE_API_BASE=백엔드 주소, 운영 주소만 로그인 보호 해제), 백엔드 Railway https://busmate-api-production.up.railway.app (서비스 busmate-api, 볼륨 /data, 시작 명령 backend/railpack.json — 커밋 d1bddf5, HF_HOME=/tmp/hf로 볼륨 재생성 — DEC-057). 비밀값 4개는 프로젝트 담당이 Railway 대시보드에 직접 넣었다(이름만 확인).
- verifier 재실행(23:33): `cd frontend && npm run build` → 성공, dist/sw.js·workbox, precache 5 entries / `npm run lint`(oxlint) → 경고·오류 없음 / `cd backend && uv run pytest -q` → 97 passed.
- 배포 서버 curl(verifier 23:33): `curl -i https://busmate-api-production.up.railway.app/materials` → `HTTP/2 401` `{"detail":"로그인이 필요해요"}` / OPTIONS 사전 요청(Origin https://busmate-phi.vercel.app, Authorization 헤더) → 200, `access-control-allow-origin: https://busmate-phi.vercel.app`, allow-credentials 없음 / 프론트 `/` 200, `/sw.js` 200, manifest `{name BUSMATE, display standalone, background_color·theme_color #18181D}` / 빌드 JS(index-s1p1wdOt.js)에 `busmate-api-production.up.railway.app` 포함(VITE_API_BASE 적용). 메인 세션 확인: 틀린 비밀번호 로그인 401.
- 사람 확인(프로젝트 담당, 23:30): 배포 URL이 맥과 아이폰에서 모두 정상 — 로그인, 교재 올리기, 계획 만들기. 아이폰 Safari 홈 화면 앱에서도 동작. 서버 로그 POST /plans 200 두 번, GET /plans/1·/plans/2 200 → 계획은 교재 검색이 있어야 만들어지므로 배포 서버 bge-m3 인덱싱·검색 동작(Q4).
- evaluator 최종 Verdict(3회차): static FAIL / unit FAIL / e2e FAIL — 셋 다 blocker가 '실제 HTTPS 배포 없음' 하나였고, 위 배포·curl·사람 확인으로 해소됐다. e2e_tester는 .env 비밀번호를 못 읽어 로그인 뒤 UI는 사람 확인으로 대신했다(task4와 같은 방식). 남은 지적은 minor(manifest icons 없음 — 사용자 결정으로 넣지 않음, lang en).
- PRD 7.2 FR-006 체크박스: ① 아이폰 Safari 홈 화면 전체 화면 — 충족(사람 확인: 아이폰 홈 화면 앱 동작, manifest display standalone) ② 안드로이드 Chrome — 미확인, DEC-055 사용자 결정으로 확인하지 않음(제외) ③ 비밀번호 없이 API 호출 불가 — 충족(배포 서버 curl 401, test_every_get_route_needs_login_on_deploy).
- 범위 밖으로 미룬 것: 업로드 진행 표시(DEC-058, Must 뒤 task3 보완).

### 기록 (verifier, 2026-12-09 22:53 KST, loop 3/3) — blocked: 실제 배포 없음

- evaluator 최종 Verdict(3회차): static_reviewer FAIL / unit_tester FAIL / e2e_tester FAIL. 세 평가자 모두 blocker 1건이 같다(실제 HTTPS 배포 없음). 1·2회차도 같은 이유로 셋 다 FAIL.
- verifier 재실행(22:53): `cd backend && uv run pytest -q` → 97 passed / `cd frontend && npm run lint`(oxlint) → 경고·오류 없음 / `npm run build` → 성공, dist/sw.js·workbox 생성, precache 5 entries.
- 배포 주소: 없음. `curl -i https://<railway 주소>/materials` 실행 불가. 배포 서버 bge-m3(Q4) 결과 없음. 아이폰·안드로이드 실기기 결과 없음.
- 로컬에서 확인된 것(배포 준비분):
  - behavior 2 CORS: tests/test_deploy.py 9개(사전 요청 200·credentials 헤더 없음, 401에도 CORS 헤더, 다른 Origin 거부, 끝 '/'·빈 항목, CORS_ORIGINS 미설정, 잘못된 토큰, 모든 GET 경로 401) 통과. e2e 3회차 :8001에서 허용 도메인만 ACAO, set-cookie 없음.
  - behavior 2 VITE_API_BASE: 자동 테스트 없음. unit_tester 1회차 수동 빌드로 번들에 주소가 들어가고 없으면 `/api` 폴백 확인.
  - behavior 3 PWA(데스크톱 preview): manifest name BUSMATE, display standalone, background·theme #18181D, sw.js activated, body rgb(24,24,29). icons 없음·lang en(minor).
  - task1 회귀: 틀린 비밀번호 거부 문구 "비밀번호가 맞지 않아요. 다시 입력해 주세요", 비로그인 /materials 401. 스크린샷 .playwright-mcp/task9-r3-login-wrong.png(로그인 화면, 차콜 바탕에 틀린 비밀번호 안내) — verifier가 파일 존재 확인. task2~4 로그인 뒤 회귀는 e2e 비밀번호가 없어 미확인.
- PRD 7.2 FR-006 체크박스: ① 아이폰 홈 화면 전체 화면 — 미충족(배포·실기기 없음) ② 안드로이드 Chrome — 미충족(DEC-055로 미확인) ③ 비밀번호 없이 API 호출 불가 — 로컬은 충족(test_every_get_route_needs_login_on_deploy 등), 배포 서버 curl 근거 없음.
- 미검증 가정: railway.json의 `uvicorn` PATH, 리눅스 +cpu torch(DEC-056), Vercel Root=frontend에서 루트 .vercelignore 적용.
