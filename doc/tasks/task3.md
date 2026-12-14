# task3 · 교재 PDF 올리기·목록·삭제·검색

## id

F03 · 근거: FR-001 · SPEC 2.2, 9 (`/materials`, `/materials/search`), PRD 9.4 G1~G4 · DESIGN 9(교재 PDF 줄)

## behavior

- 설정 › 교재 PDF 화면: 목록(파일명, 페이지 수), 추가, 삭제.
- `POST /materials`: PyMuPDF로 쪽마다 텍스트 추출 → 단원(목차 1단계, 없으면 파일 = 한 단원)·파일명·원본 쪽과 함께 bge-m3로 임베딩 → Chroma 저장(로컬 `data/`). 응답 `{material_id, file_name, pages_total, pages_saved, pages_skipped}`, 화면에 "N쪽 저장했어요 · M쪽은 글자가 없어 건너뛰었어요".
- 같은 파일명이면 409 → 화면에서 덮어쓸지 확인 → `?overwrite=true`로 기존 청크·임베딩 삭제 후 저장.
- `DELETE /materials/{id}`: 청크·임베딩 함께 삭제.
- `GET /materials/search?q=&k=3` → `[{file_name, page, unit, text}]`. 화면 없음.
- 모든 경로는 인증 뒤(task2).

하지 않는 것: 강의자료 공유, 스캔 쪽 OCR.

허용 의존성: `python-multipart`(FastAPI 파일 업로드에 필요). 그 밖의 새 의존성은 설치 전에 멈추고 보고한다. 테스트의 SQLite·Chroma는 임시 폴더만 쓰고, bge-m3 실제 로드는 검색 품질 테스트에만 쓴다.

## verification

```bash
cd backend && uv run pytest tests/test_materials.py -q
cd frontend && npm run lint && npm run build
```

- 테스트: 글자 있는 PDF → 전 쪽 저장, 빈 쪽 섞인 PDF → 건너뛴 쪽 번호, 같은 이름 → 409, overwrite → 교체, 삭제 → 검색 결과에서 사라짐, 토큰 없이 → 401. 테스트용 PDF는 테스트 안에서 PyMuPDF로 만든다(강의자료 PDF 커밋 금지).
- e2e_tester: 로그인 → 설정 › 교재 PDF → 업로드 → 목록에 파일명·쪽 수 → 같은 파일 다시 → 덮어쓰기 확인 → 삭제.
- 사람 확인: 실제 CNN 강의 PDF를 올리고 `curl -H "Authorization: Bearer <token>" "localhost:8000/materials/search?q=CNN이%20뭐야?&k=3"` 결과의 파일명·쪽을 PDF 원문과 대조한다.

## state

passing

## evidence

verifier 기록 (2026-12-09 17:35 KST, loop 2/3) — `passing` (task 완료 선언).

- evaluator 최종 Verdict(회차 2): static_reviewer PASS / unit_tester PASS / e2e_tester PASS. blocker·major 0건. minor: (1) 자동·실제 제목이 섞인 목차는 그대로 쓴다는 가정 (a)와 regex 범위 (b)가 저장소 테스트·PRD 9.4에 없음(unit_tester 임시 테스트 9건으로 동작은 확인), (2) e2e 환경: :8000 백엔드가 G4 수정 전 코드로 실행 중(재시작 필요).
- 회차 2 변경: 사용자 요청 3번(G4 보완) — `backend/app/materials.py`에 `AUTO_TITLE` regex, 1단계 목차 제목이 모두 '슬라이드 N'·'Slide N'·숫자면 목차 무시 → 파일 = 한 단원. 테스트 `test_auto_generated_toc_is_ignored`(3가지 형태)를 먼저 써서 실패(3 failed) 확인 후 수정. 요청 2번(G22)은 커밋 829ddb1에서 task4·SPEC·PRD 9.4로 이미 이관, 코드 변경 없음.
- verifier 재실행(17:35):
  - `cd backend && uv run pytest tests/test_materials.py -q` → 13 passed in 1.45s (전체 `uv run pytest -q` → 24 passed)
  - `cd frontend && npm run lint` → exit 0, 경고·오류 없음
  - `npm run build` → 성공, PWA dist/sw.js 생성(precache 5 entries)
- 스크린샷(`.playwright-mcp/`, 402×874, 존재 확인, cleaner가 삭제 예정):
  - e2e-r2-02-uploaded-auto-toc.png: "교재 PDF" 화면, "4쪽 저장했어요 · 1쪽은 글자가 없어 건너뛰었어요", 목록 e2e-auto-toc.pdf · 5쪽, 삭제 버튼, 주황 "PDF 추가하기"(e2e 리뷰상 GET /materials units=["e2e-auto-toc.pdf"])
  - e2e-r2-03-overwrite-sheet.png: 목록(e2e-auto-toc.pdf 5쪽, e2e-real-toc.pdf 4쪽) 위 스크림과 아래 시트 "같은 이름의 교재가 있어요 / e2e-auto-toc.pdf · 덮어쓰면 예전 쪽은 지워져요", 주황 "덮어쓰기"·"취소"
  - e2e-r2-01-home-after-reload.png(재로그인 후 홈), e2e-r2-04-settings-row.png("교재 PDF 1개 · 5쪽")
- 사람 확인(2026-12-09 17:20 KST, 사용자): 실제 cnn.pdf(66쪽) 업로드 후 'CNN이 뭐야?' 상위 3개를 원문과 대조 — 4쪽 원문 일치, 40쪽 파일명·쪽 맞음(그림이 텍스트 추출에서 빠진 알려진 한계, DECISION.md·PROGRESS.md 기록), 48쪽 파일명·쪽 맞음(47쪽과 이어지는 내용은 PRD 9.4 G22로 task4에서 처리). 사용자가 둘째 체크박스 충족과 passing을 승인함. 단원 66개 문제는 회차 2에서 수정·검증(위 테스트, e2e 시나리오 7·8).
- PRD 7.2 FR-001 체크박스 근거 (3/3):
  1. [충족] 전 쪽 저장·건너뛴 쪽 구분 → test_pdf_with_text_saves_every_page, test_blank_pages_are_skipped_with_page_numbers, e2e 회차 2 시나리오 7·8, 스크린샷 e2e-r2-02
  2. [충족] 'CNN이 뭐야?' 상위 3개 파일명·쪽, 원문 대조 → test_search_returns_file_name_page_unit_text, 사람 확인(17:20, 4·40·48쪽 파일명·쪽 원문과 대조 가능)
  3. [충족] 중복 업로드 덮어쓰기 확인·삭제 후 검색에서 사라짐 → test_same_file_name_is_409, test_overwrite_replaces_chunks, test_delete_removes_from_search, e2e 회차 2 시나리오 10·11·13, 스크린샷 e2e-r2-03
- task 추가 기준: 토큰 없이 401 → test_without_token_is_401, e2e 회차 2 시나리오 15. G4 보완(자동 목차 무시) → test_auto_generated_toc_is_ignored, e2e 시나리오 7(units == [파일명]), 실제 목차 회귀 e2e 시나리오 8(units = [Intro, CNN])
- 권장(완료 조건 아님): 최신 코드로 백엔드를 재시작한 뒤 cnn.pdf를 덮어쓰기로 다시 올려 units == [cnn.pdf] 확인. 이전에 올린 파일은 덮어쓰기 전까지 66단원이 남음.

이전 기록 (2026-12-09 17:08 KST, loop 1/3) — 사람 확인 대기로 `active`.

- evaluator 최종 Verdict(회차 1): static_reviewer PASS / unit_tester PASS / e2e_tester PASS. blocker·major 0건, minor 5건(시트 r24 토큰 변수 없음, 가정 (1)~(7) PRD 9.4 미기록, 덮어쓰기 중 remove 실패 시 Chroma 고아 청크 main.py:79-87, 실제 bge-m3 회귀 테스트 저장소에 없음, 삭제 확인 없음).
- verifier 재실행:
  - `cd backend && uv run pytest tests/test_materials.py -q` → 10 passed in 1.14s
  - `cd frontend && npm run lint` → exit 0, 경고·오류 출력 없음
  - `npm run build` → 성공, PWA dist/sw.js 생성(precache 5 entries)
- 스크린샷(`.playwright-mcp/`, 402×874, 존재 확인):
  - e2e-t3-03-uploaded.png: "교재 PDF" 화면에 "3쪽 저장했어요 · 1쪽은 글자가 없어 건너뛰었어요", 목록 e2e-lecture.pdf · 4쪽, 삭제 버튼, 하단 "PDF 추가하기"
  - e2e-t3-04-overwrite-sheet.png: 어두운 스크림 위 아래 시트 "같은 이름의 교재가 있어요 / e2e-lecture.pdf · 덮어쓰면 예전 쪽은 지워져요", 주황 "덮어쓰기"·"취소"
  - e2e-t3-02-materials-empty.png, e2e-t3-05-overwritten.png, e2e-t3-06-settings-row.png, e2e-t3-01-home.png (e2e 리뷰 시나리오 4·10·12·3)
- PRD 7.2 FR-001 체크박스 근거:
  1. [충족] 전 쪽 저장·건너뛴 쪽 구분 → test_pdf_with_text_saves_every_page, test_blank_pages_are_skipped_with_page_numbers, e2e 시나리오 5(3쪽 저장·1쪽 건너뜀), 스크린샷 e2e-t3-03
  2. [미충족 — 사람 확인 대기] 'CNN이 뭐야?' 상위 3개 파일명·쪽, 원문 대조 → 형식은 test_search_returns_file_name_page_unit_text, unit_tester 임시 실제 bge-m3 테스트(합성 PDF에서 1위 CNN 쪽), e2e 시나리오 7. 실제 CNN 강의 PDF로 원문과 대조한 기록 없음
  3. [충족] 중복 업로드 덮어쓰기 확인·삭제 후 검색에서 사라짐 → test_same_file_name_is_409, test_overwrite_replaces_chunks, test_delete_removes_from_search, e2e 시나리오 9·10·13, 스크린샷 e2e-t3-04·05
- task 추가 기준: 토큰 없이 401 → test_without_token_is_401, e2e 시나리오 14
- 남은 것: task verification의 사람 확인(실제 CNN 강의 PDF 업로드 후 `/materials/search?q=CNN이 뭐야?&k=3` 결과 파일명·쪽을 원문과 대조)
