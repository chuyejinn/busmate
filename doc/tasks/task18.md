# task18 · 음성 선택·미리 듣기

## id

F18 · 근거: FR-017 · SPEC 5.4, 8.3, 9 (`/voices`, `/settings`) · DESIGN 9

## behavior

- 한국어 목소리 3개(`VOICES` 상수, OpenAI TTS 목소리 ID)를 설정에서 고르고 각각 미리 듣기(`GET /voices` → `sample_url`).
- 고른 목소리로 이후 mp3 생성(`/settings.voice_id`), 속도 4단계와 마지막 선택 기억.
- 고정 안내 문구 mp3는 목소리별로 한 번 만들어 재사용(G7).

## verification

```bash
cd backend && uv run pytest tests/test_voices.py -q
```

- e2e_tester: 설정에서 목소리 변경 → 새로고침 후 유지, 미리 듣기 재생.
- 사람 확인: 세 목소리를 들어 보고 하나를 골라 새 계획의 목소리가 바뀌는지.

## state

passing

## evidence

verifier 2026-12-10 15:40 KST · verify_only(loop 1 결과 + 사용자 확인) · 판정: 완료

- 다시 돌린 커맨드(verifier, 15:40): `uv run pytest tests/test_voices.py -q` → 8 passed / `uv run pytest -q` → 220 passed / `npm run lint` → exit 0 / `npx vitest run` → 106 passed / `npm run build` → OK(dist/sw.js)
- 스크린샷 `.playwright-mcp/task18-settings-initial.png` 아직 있음(내용은 아래 6번).
- 사람 확인(실기기, 충족): 2026-12-10 15:38경 아이폰 홈 화면 앱(빌드 12/10 15:32, task18 loop 1 배포본) 설정 › 목소리에서 세 목소리 미리 듣기 모두 정상 재생, 목소리를 바꾼 뒤 새 계획의 듣기 mp3 목소리가 바뀜. 사용자 보고 원문: '미리 듣기 세 개 다 정상이고 새 계획 목소리도 바뀌었어'.
- evaluator 최종 Verdict(loop 1): static PASS / unit PASS / e2e PASS. 인수 기준 6/6 충족(PRD 7.2에 FR-017 체크박스 없음 — PRD 7.1 FR-017 행과 task behavior·verification 기준).

verifier 2026-12-10 15:32 KST · loop 1/3 · 판정: 미완료(사용자 확인 대기)

- PRD 7.2에는 FR-017(Should) 체크박스가 없다. 완료 기준은 PRD 7.1 FR-017 행(한국어 목소리 3개 + 미리 듣기, 속도 4단계)과 이 task의 behavior·verification이다.
- 다시 돌린 커맨드(verifier):
  - `cd backend && uv run pytest tests/test_voices.py -q` → 8 passed
  - `uv run pytest -q` → 220 passed
  - `cd frontend && npm run lint` → exit 0 / `npx vitest run` → 106 passed / `npm run build` → OK(dist/sw.js 생성)
- evaluator 최종 Verdict(loop 1): static_reviewer PASS(minor 2) / unit_tester PASS(minor 3) / e2e_tester PASS(minor F1·F2)
- 기준별 근거:
  1. 목소리 3개 + 미리 듣기(`GET /voices` → `{id,name,sample_url}`): test_voices_lists_constant_voices_with_sample_url, e2e 시나리오 3·6(onyx 미리 듣기 play() 성공)
  2. 고른 목소리로 이후 mp3(`/settings.voice_id`): test_settings_default_and_saved_voice, test_new_plan_uses_chosen_voice, test_rest_audio_uses_current_voice_and_keeps_made_audio, test_settings_rejects_unknown_voice, test_voices_requires_login, e2e 시나리오 4·7
  3. 마지막 선택 기억: e2e 시나리오 5(새로고침 뒤 onyx 유지, localStorage에는 token만 → 서버 값), voices.test.js 3개
  4. 속도 4단계 기억: 기존 player.test.js(nextRate·saveRate/readRate), 이번 변경 없음
  5. 미리 듣기 mp3 목소리별 1회 생성·재사용(G7): test_sample_made_once_and_reused, test_sample_failure_gives_null_and_retries_later
  6. 화면: `.playwright-mcp/task18-settings-initial.png` — 설정 화면에 '따뜻한 안내형'(선택됨)·'차분한 낮은 목소리'·'친근한 밝은 목소리' 3줄과 각 '미리 듣기' 필, sample 없는 세 번째 필은 흐리게(비활성). 아래로 퀴즈 기본 방식·내 노선·교재 PDF·연속 기록·고급·로그아웃·버전. design/screens/09-settings.png와 배치 같음(e2e 보고). 저장 실패 되돌리기 스냅샷 `.playwright-mcp/page-2026-12-10T06-28-48-201Z.yml`
- 남은 것(사람 확인, 미충족): 아이폰 홈 화면 앱에서 세 목소리 미리 듣기 재생, 하나를 골라 새 계획 mp3 목소리가 바뀌는지. 배포 백엔드를 새 코드로 다시 시작한 뒤 확인해야 함.
- minor(미해결, COMPOUND.md 기록): 예외 경로 저장소 테스트 없음, Settings.jsx 언마운트 정리·저장 실패 안내 없음, tts.py samples() 잠금·원자적 쓰기 없음.
