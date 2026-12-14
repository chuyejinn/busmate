# tasks

[SPEC.md](../SPEC.md)를 사람이 눈으로 보고 직접 시험할 수 있는 단위로 나눈 구현 순서다. 한 번에 task 하나만(WIP=1), e2e를 통과한 뒤 다음 task로 넘어간다(AGENTS.md).

## 형식

각 `taskN.md`는 아래 다섯 항목을 이 순서로 둔다.

| 항목 | 내용 |
|---|---|
| id | 기능 id (`F01`…). 근거 FR·SPEC·DESIGN 절을 함께 적는다 |
| behavior | 이 기능이 해야 하는 동작. 범위 밖은 "하지 않는 것"에 적는다 |
| verification | 어떤 커맨드로 검증하는가 + 사람이 직접 해 보는 순서 |
| state | `not_started` / `active` / `blocked` / `passing` |
| evidence | 검증 결과의 근거로 무엇을 남기는가. passing 때 실제 기록을 채운다 |

state 규칙: generator가 시작하면 `active`. 이후 state는 verifier가 바꾼다 — evaluator 3개가 모두 PASS하고 인수 기준마다 근거가 있으며 실기기 항목은 아이폰 결과까지 있으면 `passing`(완료 선언, [REPORT.md](../../REPORT.md)에 기록), 3회 FAIL이나 결정 필요로 진행할 수 없으면 `blocked`.

## 순서

표의 위에서 아래 순서로 진행한다. task 번호는 처음 나눈 번호 그대로이고, task9는 task4 다음으로 당겼다(DECISION.md 2026-12-09). 마감 전 남은 Must는 task7 → task10 → task8 순서이고, 오늘은 Should를 시작하지 않는다(DEC-070).

| task | id | 기능 | FR | 우선순위 | state |
|---|---|---|---|---|---|
| [1](task1.md) | F01 | 앱 뼈대 UI (Must 화면을 더미 데이터로) | FR-001~006 화면 | Must | passing |
| [2](task2.md) | F02 | 비밀번호 로그인·로그아웃 | FR-006 | Must | passing |
| [3](task3.md) | F03 | 교재 PDF 올리기·목록·삭제·검색 | FR-001 | Must | passing |
| [4](task4.md) | F04 | 계획 만들기(SSE 진행)·계획 확인 | FR-002 | Must | passing |
| [9](task9.md) | F09 | HTTPS 배포·홈 화면 앱 | FR-006 | Must | passing |
| [5](task5.md) | F05 | 듣기: 구간 mp3 재생·조작·잠금화면 정보 | FR-003 | Must | passing |
| [6](task6.md) | F06 | 화면 퀴즈: 귀 반쪽 터치·눈 4칸·건너뜀 | FR-004 | Must | passing |
| [7](task7.md) | F07 | 정리 카드·오답 노트·다음 계획 첫 구간 | FR-005 | Must | passing |
| [10](task10.md) | F10 | 잠금화면 퀴즈판·이어폰 한 번 톡 (실기기) | FR-004, FR-003 | Must | passing |
| [8](task8.md) | F08 | 계획 미리 만들기·재사용 | FR-002 | Must | passing |
| [20](task20.md) | F20 | 교재 올리기 진행률 표시 (task3 보완, DEC-058) | FR-001 보완 | 보완 | passing |
| [11](task11.md) | F11 | 출근 확인 / 퇴근 정리 자동 모드 | FR-007 | Should | active |
| [12](task12.md) | F12 | 피곤 모드 | FR-008 | Should | active |
| [13](task13.md) | F13 | 노선 등록·노선 선택 시트 | FR-009 | Should | active |
| [14](task14.md) | F14 | 시간 기준 구간 챕터·환승·하차 알림 | FR-009 | Should | active |
| [15](task15.md) | F15 | 기록과 연속 기록 | FR-010 | Should | active |
| [16](task16.md) | F16 | 내 버스 따라가기 | FR-011 | Should | active |
| [17](task17.md) | F17 | 노선 미션 탭 | FR-015 | Should | active |
| [18](task18.md) | F18 | 음성 선택·미리 듣기 | FR-017 | Should | passing |
| [19](task19.md) | F19 | 하단 탭 완성·오답 노트 시트·고급 설정 | FR-018 | Should | active |

Should 8개(task11~17·19)는 2026-12-14에 구현과 자동 확인(pytest 300·vitest 123·build)을 끝냈고, evaluator 리뷰와 사람·실기기 확인이 남아 `active`다.

Could(FR-012·013·019), 보류(FR-014), Won't(FR-016)는 task로 만들지 않았다.
