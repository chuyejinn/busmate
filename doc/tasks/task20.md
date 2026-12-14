# task20 · 교재 올리기 진행률 표시 (task3 보완)

## id

F20 · 근거: FR-001 보완(원문에 없는 기능, 프로젝트 담당 요청) · DECISION DEC-058(둘째 안: 실제 처리한 쪽 수) · SPEC 2.2, 4.1("진행은 실제 결과로"), 9 `POST /materials` · DESIGN 설정 › 교재 PDF, 1-5 진행 막대 모양(재사용)

## behavior

마감(17:00) 전 16:00까지 끝내는 최소 범위다. DEC-058 보완 규칙(16:30까지 30분 이하 남으면 첫째 안)에는 걸리지 않으므로(14:50 시작) 둘째 안을 따르되, 아래 "설계 선택"대로 SSE 대신 조회로 줄인다.

- 서버
  - `POST /materials`의 경로·쿼리(`overwrite`)·응답 필드 `{material_id, file_name, pages_total, pages_saved, pages_skipped}`·409·400은 **그대로** 둔다(SPEC 9).
  - 업로드 처리 중 진행을 메모리(사용자별 1개, `user_id` 키)에 둔다: `{state, file_name, pages_done, pages_total}`. `state`는 `reading`(쪽 추출 중) → `saving`(임베딩·저장 중) → `done` / `failed`. `pages_total`은 글자가 있어 저장할 쪽 수(`len(pages)`), `pages_done`은 Chroma에 저장을 마친 쪽 수.
  - `materials.add`는 쪽을 작은 묶음(예: 8쪽)으로 나눠 `embed`·`collection().add`를 하고, 묶음마다 `pages_done`을 늘린다. 저장 결과(ids·메타데이터)는 지금과 같아야 한다. 실패하면 지금처럼 기록을 되돌리고 `state=failed`.
  - 새 경로 `GET /materials/progress` → `{state, file_name, pages_done, pages_total}`. 올리는 중이 아니면 `{state: "idle"}`. 비밀번호 인증 뒤에서만(FR-006, 401).
  - 업로드 라우트는 지금처럼 `def`(스레드풀)라 처리 중에도 조회가 응답한다.
- 화면(설정 › 교재 PDF, `Materials.jsx`)
  - 올리는 동안 1초 간격으로 `GET /materials/progress`를 부르고, 버튼 위에 한 줄과 막대를 보여 준다. 업로드 응답이 오면 조회를 멈추고 지금과 같은 완료 문구("N쪽 저장했어요 · M쪽은 …건너뛰었어요")와 목록 갱신.
  - 한 줄 문구(순수 함수 `uploadProgressText(progress)` 등, `VOICE_COPY.materials`에 추가):
    - 서버가 아직 `reading`이거나 `idle`(파일 전송 중) → "파일을 보내고 쪽을 읽고 있어요"
    - `saving` → "23 / 66쪽 저장했어요"
  - 막대: 1-5 계획 만들기의 `mk-prog`/`mk-bar` 모양을 재사용, 폭 = `pages_done / pages_total`, 오른쪽에 %. 토큰은 `design/tokens.css` 변수만(빈 막대 `--line-divider`, 늘어남 `--dur-progress`). 그라데이션·새 색 없음. 해요체.
  - 덮어쓰기 시트(409) 흐름, 400·오류 문구는 그대로.
- 설계 선택(generator가 DECISION.md에 DEC로 기록, Status 확인 대기)
  - DEC-058은 "`POST /materials`를 SSE로"라고 적었지만, 그러면 응답 방식(SPEC 9)과 409·400 처리, 기존 테스트가 바뀐다. 기존 API를 바꾸지 않으려고 **새 경로 `GET /materials/progress` 조회(폴링)**로 한다. 새 경로가 필요한 이유: 업로드 응답은 끝날 때 한 번만 오므로 처리 중 진행을 알릴 다른 통로가 없다.
- 하지 않는 것
  - 보낸 바이트 % 표시(XHR 업로드 진행) — `api()` 도우미가 fetch라 바꿔야 해서 뺀다. 전송 단계는 문구 한 줄로만 알린다.
  - SSE, 업로드 취소, 여러 파일 동시 업로드, 새로고침 뒤 진행 이어 보기, 진행 상태 DB 저장.
  - 기존 API 경로·필드, 단원·쪽 추출 규칙, 검색 결과 변경.
- 환경 변수: 새로 없음.

## verification

```bash
cd backend && uv run pytest tests/test_materials.py -q && uv run pytest -q
cd frontend && npm run lint && npx vitest run && npm run build
```

- pytest(새 테스트)
  - 처리 중 `GET /materials/progress`의 `pages_done`이 0에서 시작해 늘어나고(묶음마다), 끝나면 `pages_done == pages_total`·`state=done`. (임베딩을 가짜로 바꾸고 묶음 사이에 진행을 기록해 확인)
  - 업로드 없음 → `{state: "idle"}`. 로그인 없음 → 401.
  - 처리 실패 → `state=failed`, 기록 되돌림은 지금과 같음.
  - 기존 test_materials 전부 통과(응답 필드·409·400·덮어쓰기 그대로).
- vitest: `uploadProgressText` — idle/reading → 전송·읽는 중 문구, saving 23/66 → "23 / 66쪽 저장했어요", % 계산(0쪽 total이면 0%).
- e2e_tester(로컬 build+preview, 402x874): 설정 › 교재 PDF → 작은 PDF(10쪽 안팎) 올리기 → 진행 한 줄과 막대가 보임(스크린샷) → 끝나면 기존 완료 문구와 목록에 파일. 같은 파일 다시 올리기 → 덮어쓰기 시트 그대로. 회귀: 로그인, 교재 삭제.
- 사람 확인(실기기, 아이폰 홈 화면 앱·배포 URL): 실제 강의 PDF(60쪽 이상)를 올리며 "n / N쪽 저장했어요"가 늘어나고 막대가 차는지, 끝나면 완료 문구가 뜨는지 본다.

## state

passing

## evidence

passing 때 채운다: pytest·vitest·lint·build 출력, e2e 스크린샷 내용(진행 중·완료), 아이폰 실기기 확인 결과(파일 쪽 수·걸린 시간), evaluator 3개 Verdict, 추가한 DEC 번호. PRD 7.2 FR-001 체크박스는 기존 task3 근거를 유지하는지(회귀 없음)만 적는다.

### loop 1 verifier (2026-12-10 15:03 KST)

- evaluator 최종 Verdict(loop 1): static_reviewer PASS(minor 1: 정리용 remove 실패 시 원래 예외 가려짐) / unit_tester PASS(minor 2: 409 진행 유지·덮어쓰기 실패 저장소 테스트 없음, Materials.jsx 연결은 e2e로) / e2e_tester PASS
- verifier 재실행(15:03): `uv run pytest tests/test_materials.py -q` 20 passed · `uv run pytest -q` 212 passed · `npm run lint`(oxlint) 오류 없음 · `npx vitest run` 7 files 103 passed · `npm run build` 성공(generateSW, precache 5 entries)
- 기준별 근거
  - 처리 중 pages_done 0부터 묶음마다 증가, 끝나면 done N/N: `test_progress_counts_saved_pages_per_batch`(0→8→16, done 20/20), `test_progress_is_readable_while_upload_runs`(처리 중 실제 GET saving 0/2), `test_progress_total_excludes_blank_pages`; e2e 400쪽 0→8→16…392/400, 중간 GET `{"state":"saving","pages_done":368,"pages_total":400}`
  - 업로드 없음 idle / 로그인 없음 401: `test_progress_is_idle_before_any_upload`, `test_progress_without_token_is_401`; e2e curl·fetch 401
  - 실패 → failed, 기록 되돌림: `test_progress_failed_and_record_rolled_back`, `test_not_a_pdf_sets_progress_failed`; e2e 가짜 PDF 400 → failed
  - 기존 test_materials 13개 그대로 통과(20/20)
  - vitest `src/materials.test.js` 7개: idle/reading 문구, saving 23/66, %(total 0이면 0%), 조회 반복·멈춤·실패 견딤·늦은 응답 무시
  - e2e(로컬 build+preview, 402x874) 스크린샷 `.playwright-mcp/`(cleaner가 지움, 내용 기록):
    - `task20-saving.png`(8/400, 2%), `task20-saving-mid2.png`: 버튼 위 "112 / 400쪽 저장했어요", 코랄 막대가 어두운 트랙 위 28%, 오른쪽 28%, 버튼 "올리고 있어요" 비활성
    - `task20-done.png`: 이름과 달리 완료 화면이 아니라 "368 / 400쪽 저장했어요" 92% 진행 중 화면
    - `task20-after-big.png`: 진행 블록 사라지고 "60쪽 저장했어요", 목록에 e2e_task20_big.pdf(60쪽), 버튼 "PDF 추가하기"로 복귀(완료 흐름 근거). 400쪽 완료("400쪽 저장했어요"·목록 추가)는 e2e DOM 기록 근거
    - `task20-overwrite-sheet.png`: 시트 "같은 이름의 교재가 있어요" · 덮어쓰기/취소 그대로(409 회귀 없음)
    - `task20-bad-pdf.png`(400 문구 그대로), `task20-regress-plan-making.png`(계획 만들기 회귀)
  - 회귀: 로그인·로그아웃·교재 삭제(새로고침 뒤 남는 청크 없음)·계획 만들기 e2e PASS
- DEC: DEC-085(SSE 대신 `GET /materials/progress` 조회, 확인 대기)
- PRD 7.2 FR-001 체크박스: task3 근거 유지(올리기·덮어쓰기·삭제·검색 회귀 없음). 이 task로 새로 체크하는 PRD 박스는 없음(원문에 없는 보완 기능)
- 남은 것(사용자): verification의 사람 확인(실기기) — Railway 백엔드 재배포 뒤 아이폰 홈 화면 앱에서 60쪽 이상 강의 PDF를 올려 "n / N쪽 저장했어요"가 늘고 막대가 차며 완료 문구가 뜨는지, 쪽 수·걸린 시간 기록. 결과 없음 → 미완료

### verify_only verifier (2026-12-10 15:11 KST) — passing

- 아이폰 실기기 확인(사람 확인): 2026-12-10 15:08경 프로젝트 담당 아이폰 홈 화면 앱(배포 URL, 빌드 12/10 15:05, task20 loop 1 배포본)에서 새 강의 PDF 79쪽(기준 60쪽 이상 충족)을 올림 → 진행 막대(퍼센티지 바)가 나타남, 업로드부터 끝까지 약 10초. 담당 보고 원문: "새 pdf 79쪽을 올렸는데 퍼센테이지바가 나왔고 약 10초정도 걸렸어". 완료 문구·목록 갱신은 따로 언급 없음(이상 보고 없음) — 완료 문구·목록 갱신은 e2e `task20-after-big.png`("60쪽 저장했어요", 목록 추가)와 400쪽 DOM 기록으로 근거
- verifier 재실행(15:10): `uv run pytest tests/test_materials.py -q` 20 passed · `uv run pytest -q` 212 passed · `npm run lint` 종료 코드 0(오류 없음) · `npx vitest run` 7 files 103 passed · `npm run build` 성공(precache 5 entries)
- 스크린샷 존재 확인(15:10): `.playwright-mcp/task20-{saving,saving-mid,saving-mid2,uploading-1,done,after-big,overwrite-sheet,bad-pdf,regress-plan-making}.png` 9개 있음(내용은 loop 1 기록 참고)
- evaluator 최종 Verdict(loop 1): static PASS / unit PASS / e2e PASS. DEC-085(확인 대기)
- 인수 기준 7/7 충족(pytest 진행·idle/401·failed·기존 테스트, vitest, e2e, 사람 확인). PRD 7.2 FR-001은 task3 근거 유지, 새 체크 없음

- 2026-12-10 15:12 프로젝트 담당 추가 확인: 79쪽 업로드 뒤 완료 문구와 자료 목록 갱신도 정상.
