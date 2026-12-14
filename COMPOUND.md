# COMPOUND.md

task를 진행하며 evaluator(static_reviewer·unit_tester·e2e_tester)가 찾은 문제와 해결 방법을 쌓는 기록이다. compound 에이전트가 task마다 추가하고, **generator는 구현을 시작하기 전에 이 파일 전체를 읽는다.** 같은 문제가 다시 생기지 않게 하는 것이 목적이다.

형식(최신이 위):

```
### TaskN · FNN · <한 줄 제목>
- Task#: 작업한 task 번호
- Function#: 작업한 기능 번호 (doc/tasks의 id)
- ERROR: 어떤 문제가 발생했는가
- WHY: 왜 이런 문제가 발생했는가
- FIX: 어떻게 이 문제를 해결했는가
```

## 기록

### Task18 · F18 · 보고한 예외 경로(퀴즈 mp3 목소리, PUT /settings 잘못된 입력·덮어쓰기, 일부 미리 듣기 실패)를 저장소 테스트 없이 둠(minor·미해결)
- Task#: 18
- Function#: F18
- ERROR: loop 1에서 unit_tester가 minor 2개를 지적했다(판정은 PASS). (1) generator는 보고서와 DEC-086에 "퀴즈 mp3도 고른 목소리로 만든다"고 적었고 `plans.py`의 `_fill_quiz`에 `user_id`를 넘기게 바꿨다. 그런데 `backend/tests/test_voices.py`에는 `_fill_quiz` 경로를 검사하는 테스트가 없다. (2) PUT /settings 테스트는 모르는 ID 'warm' 한 경우뿐이다. 빈 body·null·숫자·빈 문자열·대문자 ID, 두 번 저장하면 1행으로 덮어쓰기, 저장된 ID가 VOICES에서 빠졌을 때 기본 목소리로 돌아가기, 일부 목소리만 미리 듣기가 실패한 경우는 저장소 테스트가 없다. unit_tester가 임시 테스트 12개(`test_t18_extra.py`)로 모두 통과를 확인했지만 저장소로 옮기지 않았다.
- WHY: 재발(Task20 '보고한 예외 동작(409 진행 유지·덮어쓰기 실패)과 Materials.jsx 연결을 저장소 테스트 없이 둠'). generator는 판단 함수(`chosenVoice`)를 vitest로 빼는 데까지만 Task20 항목을 따랐다. 보고서·DEC에 동작으로 적은 경로(퀴즈 목소리, 잘못된 입력, 덮어쓰기, 일부 실패)는 이번에도 테스트로 고정하지 않았다.
- FIX: 미해결(minor, PASS라 고치지 않았다). 옮길 후보는 unit_tester의 임시 테스트 파일 `test_t18_extra.py`(scratchpad, 12개)다. 다음부터는 보고서·DEC에 적은 동작 문장마다 pytest를 하나씩 두고 보고 전에 대조한다. 특히 "A·B·C 모두 X를 쓴다"라고 적었으면 A·B·C 각각을 검사하고, 입력 검사는 잘못된 모양(빈 값·null·다른 타입)까지 매개변수 테스트로 둔다.

### Task18 · F18 · 화면 useEffect의 비동기 루프가 언마운트 뒤에도 돌고, 저장 실패를 안내 없이 되돌림(minor·미해결)
- Task#: 18
- Function#: F18
- ERROR: static_reviewer(minor)와 unit_tester(minor)가 `frontend/src/screens/Settings.jsx` 26-49행을 지적했다. 미리 듣기 mp3를 하나씩 받는 `for` 루프가 화면을 떠난 뒤에도 계속 돈다. cleanup이 끝난 뒤 만든 Blob URL은 `urls`에 들어가도 해제되지 않고, 언마운트된 컴포넌트에 `setSamples`가 불린다. e2e_tester(minor F1)는 PUT /settings를 강제로 실패시켰을 때 선택만 조용히 이전 값으로 돌아가고 해요체 안내가 없음을 확인했다.
- WHY: effect 안에서 `await`로 이어지는 루프를 쓰면서 취소 신호를 두지 않았다. cleanup은 그 시점까지 모인 URL만 해제한다. 저장 실패 경로는 상태 되돌리기만 넣고 사용자에게 알리는 문구는 생각하지 않았다.
- FIX: 미해결(minor, PASS라 고치지 않았다). 고칠 방향: effect 안에 `let cancelled = false`를 두고 cleanup에서 true로 바꾼다. 루프는 await마다 cancelled를 확인해 멈추고, 이미 만든 URL은 바로 revoke한다. 저장 실패 때는 되돌리면서 해요체 안내(예: 기존 alert 방식)를 띄운다. 다음부터는 화면 effect에서 fetch·await 루프를 돌리면 처음부터 cancelled 플래그를 두고, 낙관적 저장(먼저 바꾸고 실패하면 되돌리기)에는 실패 안내 문구를 함께 넣는다.

### Task18 · F18 · 처음 요청 때 만들어 재사용하는 미리 듣기 mp3에 잠금·원자적 쓰기·실패 재시도 간격이 없음(minor·미해결)
- Task#: 18
- Function#: F18
- ERROR: static_reviewer(minor)가 `backend/app/tts.py` 78-98행 `samples()`를 지적했다. 잠금이 없어 첫 GET /voices가 동시에 오면 같은 목소리를 두 번 만들 수 있고(비용 두 배), 파일을 바로 최종 이름으로 써서 쓰는 도중 GET /audio가 반쪽 mp3를 줄 수 있다. e2e_tester(minor F2)는 TTS 키가 잘못된 상태에서 설정 화면을 열 때마다 실패한 목소리(nova)의 TTS를 다시 시도함을 백엔드 로그(4회)로 확인했다.
- WHY: "없으면 만들고 있으면 재사용"을 파일 존재 여부만으로 판단했다. 동시 요청과 쓰는 중인 파일을 고려하지 않았고, DEC-086의 "실패하면 다음 호출에서 다시 시도"에 횟수·간격 제한을 두지 않았다.
- FIX: 미해결(minor, PASS라 고치지 않았다). 고칠 방향: `threading.Lock`으로 `samples()` 생성 구간을 감싸고, 임시 파일에 쓴 뒤 `os.replace`로 최종 이름으로 옮긴다. 실패한 목소리는 일정 시간 동안 다시 시도하지 않는다. 다음부터는 요청 시점에 외부 유료 API로 파일을 만들어 캐시하는 코드는 처음부터 잠금과 임시 파일 + `os.replace`를 쓰고, 실패 재시도 정책을 DEC에 함께 적는다.

### Task20 · F20 · 보고한 예외 동작(409 진행 유지·덮어쓰기 실패)과 Materials.jsx 연결을 저장소 테스트 없이 둠(minor·미해결)
- Task#: 20
- Function#: F20
- ERROR: loop 1에서 unit_tester가 minor 2개를 지적했다(판정은 PASS). (1) generator가 보고서에 "409는 진행 상태를 바꾸지 않아요"라고 적었고, 덮어쓰기 중 저장이 실패하면 failed가 되고 옛 교재가 남는 경로도 있다. 그런데 `backend/tests/test_materials.py`에는 이 두 경우를 검사하는 테스트가 없다. unit_tester가 임시 테스트 7개(`test_409_does_not_touch_progress`, `test_overwrite_failure_keeps_old_and_failed`, 첫 묶음 실패, 빈 쪽만 있는 PDF는 done 0/0, 8쪽·9쪽 묶음 경계, 새 업로드가 reading으로 초기화, ids·메타데이터 유지)를 만들어 모두 통과했지만, 저장소로 옮기지는 않았다. (2) `frontend/src/screens/Materials.jsx`에서 응답이 오면 조회를 멈추고 진행 블록을 숨기는 연결 부분에는 단위 테스트가 없다. e2e(400쪽 PDF)에서만 확인했다.
- WHY: 재발(Task10 'Quiz.jsx·media.js 연결 코드는 테스트 없이 순수 함수만 테스트함', Task6 같은 항목). generator는 이 항목을 참고해 조회 루프 `watchUploadProgress`를 가짜 api로 테스트하는 데까지는 갔다. 하지만 화면 컴포넌트의 연결은 이번에도 테스트하지 않았다. 또 task verification 목록에 있는 항목만 테스트로 옮기고, 보고서에 동작으로 적은 예외 경로(409, 덮어쓰기 실패)는 테스트로 고정하지 않았다.
- FIX: 미해결(minor, PASS라 고치지 않았다). 후보는 unit_tester의 임시 테스트 파일 `test_t20_extra.py`(scratchpad, 7개)다. 다음부터는 보고서에 "X이면 Y를 바꾸지 않아요/남아요"처럼 적은 예외 동작마다 pytest를 하나씩 둔다. 특히 덮어쓰기·실패·경계(묶음 크기와 정확히 같은 수, 0개) 경로가 해당한다. 화면 연결도 vitest 한두 개로 검사한다.

### Task8 · F08 · (해결·실기기 확인 대기) 미리 만드는 중에 출발하면 진행 단계 없이 10초 넘게 빈 화면
- Task#: 8
- Function#: F08
- ERROR: 사용자가 14:20에 아이폰에서 확인했다. 홈에 10초쯤 있다가 출발하면 미리 만들기가 아직 building 상태였다. 이때 POST /plans가 진행 단계를 하나도 보내지 않고 끝날 때까지 기다려서 10초 넘게 빈 화면이 보였다(FR-002 "만드는 동안 진행 단계가 한 줄씩 보인다"). 1회차 static_reviewer가 이 문제를 minor로 이미 지적했지만 고치지 않고 넘어갔다.
- WHY: 1회차 `prefetch.plan_events`는 claim이 building이면 이벤트를 보내지 않고 0.5초마다 다시 확인만 했다. 미리 만들기 스레드(`_build`)는 build_plan의 단계 이벤트를 지역 리스트에 모았다가 버렸기 때문에, 출발 요청 쪽에서 진행 상황을 볼 방법이 없었다. 게다가 1회차 테스트가 만드는 중 출발의 결과를 `[{plan_id}]`로 고정해서, 잘못된 동작이 정답처럼 굳어졌다.
- FIX: loop 2에서 DEC-083(확인 대기)으로 고쳤다. 미리 만들기 이벤트를 `_progress[row_id]`에 모으고, claim은 building일 때 기록 id를 돌려준다. `plan_events`는 이 리스트를 붙잡고 있다가 이미 끝난 단계는 바로 보내고, 남은 단계는 나오는 대로 보낸다. `{plan_id}`는 claim이 ready를 돌려줄 때 한 번만 보낸다. 테스트도 고쳤다. 만드는 중 출발은 단계 1-5 뒤에 plan_id가 오고 상태가 used가 되는지 보고, 중간에 끼어든 출발은 끝난 단계 1,2를 바로 받은 뒤 3-5와 plan_id를 받는지 본다. e2e에서 진입 10초 뒤 출발했을 때 1-3이 바로 완료로 보이고 4-5가 이어서 표시되는 것을 확인했다. 남은 minor: 미리 만들기가 도중에 실패하면 새 단계가 같은 자리를 덮어쓴다. 다음부터는 백그라운드 작업에 사용자가 중간에 합류할 수 있을 때, 그 작업의 진행 이벤트를 공유 저장소에 남겨 합류 시점부터 이어 보여 준다. 테스트 기대값에는 "빈 화면 대기"를 넣지 않는다.

### Task8 · F08 · (해결) 백그라운드 미리 만들기가 화면에 보이지 않아 사용자가 홈에서 기다려야 하는지 알 수 없음
- Task#: 8
- Function#: F08
- ERROR: 아이폰을 확인한 뒤 사용자가 요청했다. 홈에서 1분 기다리니 계획이 바로 떴지만, 미리 만들기가 진행 중이라는 표시가 없어서 홈에서 기다려야 할지 알 수 없었다.
- WHY: 1회차는 POST /plans/prefetch 응답을 버렸다. 그런데 이 응답은 "만드는 중"과 "만들지 않음"이 모두 `{plan_id:null, ready:false}`라서 둘을 구분할 수 없었다. 상태를 다시 물을 읽기 전용 경로도 없었다. POST를 되풀이하면 실패한 뒤 새로 만들게 되어 비용 제한(홈 진입당 1번)을 어긴다.
- FIX: 아무것도 만들지 않고 횟수도 세지 않는 `GET /plans/prefetch?condition=`(`{plan_id, ready, building}`)를 더했다. 인증 뒤에 두고 `/plans/{plan_id}`보다 먼저 등록했으며, DEC-083에 기록했다. 앱의 `watchPrefetch`는 POST 결과가 ready가 아니면 3초마다 GET으로 묻고, building이 끝나거나 홈을 떠나면 묻기를 멈춘다. 홈 안내 아래에 12px `--text-tertiary` 한 줄(`VOICE_COPY.home.prefetchBuilding/prefetchReady`)을 보여 준다. vitest로 `watchPrefetch`를 검사했고, e2e에서 빌드 중 GET 8회, 준비된 뒤 0회를 확인했다. 다음부터는 사용자를 기다리게 할 수 있는 백그라운드 작업을 만들 때 처음부터 상태를 읽기 전용으로 조회하는 방법과 화면 표시를 같이 설계한다. 응답에서 "진행 중"과 "안 함"이 구분되는지도 확인한다.

### Task8 · F08 · 이미 쓰고 있는(used) 계획에도 홈에 "다음 계획이 준비됐어요"가 뜸(minor·미해결)
- Task#: 8
- Function#: F08
- ERROR: loop 2에서 static_reviewer, unit_tester, e2e_tester가 모두 minor로 지적했다. 미리 만든 계획으로 출발한 뒤(used) 끝내지 않고 홈으로 돌아오면, `GET /plans/prefetch`가 `{plan_id, ready:true}`를 돌려줘서 방금 쓴 계획에도 "다음 계획이 준비됐어요"가 보였다.
- WHY: `prefetch.status()`가 `_match`를 그대로 썼다. `_match`는 DEC-081 재사용 규칙에 따라 끝나지 않은 used 계획도 돌려준다. 그래서 "출발하면 쓸 계획이 있음"(재사용)과 "새로 준비된 다음 계획"(문구의 뜻)이 같은 값으로 섞였다.
- FIX: 미해결이다(PASS라 고치지 않았다). 고칠 방향은 `status()`에서 status=='ready'일 때만 ready:true를 돌려주는 것이다. 다음부터는 기존 조회 함수를 새 화면 문구에 다시 쓸 때, 그 함수가 돌려주는 상태 범위(used 포함 여부 등)가 문구의 뜻과 맞는지 먼저 확인한다.

### Task10 · F10 · (해결·실기기 확인 대기) 퀴즈 화면에서 잠금화면 위젯이 사라지고 이어폰 톡이 팟캐스트 앱을 켬
- Task#: 10
- Function#: F10
- ERROR: 사람이 아이폰 홈 화면 앱(12:25 버전)에서 확인했더니 실패였다. 퀴즈 화면에서 잠그면 잠금화면 Now Playing 위젯이 없어서 ⏭/⏮ 퀴즈판을 보거나 누를 수 없었다(FR-004 ②). "O면 지금 톡" 창 밖에서 이어폰을 톡 하면 팟캐스트 앱이 재생됐다. 무음 WAV를 60초(4000Hz)로 늘려 본 실험도 증상이 같았다.
- WHY: `<audio>` 하나를 문제 mp3, 기기 음성, 무음 WAV, 해설 사이에서 멈추고(`stopSound`) src를 바꿔 끼웠다. 문제를 읽기 전, 채점, 해설, 다음 문제로 넘어갈 때마다 앱이 아무것도 재생하지 않는 틈이 생겼다. 그 틈에 iOS가 Now Playing 자리를 가장 최근의 다른 오디오 앱에 넘겨서, 원격 명령도 그 앱으로 갔다. 듣기 화면은 긴 mp3 하나를 계속 틀어서 문제가 없었다. 답 대기 WAV는 8000Hz라는 비표준 형식이었고, `play()` 거부를 `catch(()=>{})`로 삼켜서 실제로 재생됐는지 알 수 없었다. 길이만 늘려서는 src 교체와 멈춤으로 생기는 틈이 없어지지 않는다. 원인 가설 (a)(b)는 코드와 맞지만 실기기로 확정하지는 못했다.
- FIX: loop 2에서 DEC-079(확인 대기)로 고쳤다. 사용자 탭으로 재생 권한을 이미 얻은 공용 `<audio>`가 퀴즈 화면에 들어올 때부터 나갈 때까지 배경음을 loop로 튼다. 배경음은 `quiz.js`의 `quietWav`로 코드에서 만든 30초 WAV(44.1kHz mono 16-bit, ±4)이고 중간에 멈추거나 바꾸지 않는다. 문제와 해설은 `media.js`의 두 번째 요소 `clipAudio`에서 그 위에 겹쳐 튼다. 두 번째 요소는 앱의 첫 touchend/click에서 `unlockMedia`로 권한을 얻는다. `remote.js`의 `tryPlay`는 거부를 콘솔에 남기고 대체 동작(기기 음성, 다음 터치나 3초 뒤 재시도)으로 넘어간다. e2e에서 배경음 pause 이벤트가 0회임을 확인했지만, 아이폰 재확인(위젯 유지, 팟캐스트 앱이 켜지지 않음, 두 `<audio>` 동시 재생)은 배포 뒤로 남았다. 다음부터는 iOS 잠금화면이나 원격 입력이 필요한 화면을 만들 때 화면에 있는 동안 표준 형식(44.1kHz) 소리 하나를 틈 없이 계속 틀고, 짧은 소리는 다른 요소에 겹쳐 튼다. `play()` 거부는 삼키지 말고 기록한다.

### Task10 · F10 · (해결) 해설 중 통화로 배경음이 멈추면 다음 문제가 시간 초과로 건너뜀(answer:null)을 거짓 기록함
- Task#: 10
- Function#: F10
- ERROR: loop 2에서 static_reviewer가 major로 지적했다(`frontend/src/screens/Quiz.jsx`, PRD 9.4 G17, DEC-026). 해설이 재생되는 동안(phase `answered`) 통화가 오면 배경음이 멈춘다. 그런데 다음 문제가 끊김 상태가 아닌 채로 열리고, 두 번 시간 초과한 뒤 `skip()`이 `answer: null`을 POST했다. 이 일이 여러 문제에 걸쳐 반복될 수 있었다. 고치기 전 코드는 여기서 멈추기만 했으므로 회귀였다. generator 보고는 이 경우를 "다음 문제로 넘어감"으로만 적고 거짓 기록은 빠뜨렸다.
- WHY: `quizStep('interrupt')`는 답을 받는 단계(ask/wait)에서만 `paused`로 바꿨다. 그래서 `answered`·`skipped` 단계에서 온 pause 이벤트는 버려졌다. `untilStopped`는 해설 클립의 pause도 끝으로 쳐서 다음 문제를 열었다. 외부 끊김을 한 번 오고 마는 이벤트로만 다루고, 다음 단계가 확인할 수 있는 상태로 남기지 않았다. "멈춤을 끝으로 친다"는 새 규칙을 넣으면서 통화가 단계 사이에 걸치는 경우를 따져 보지 않았다.
- FIX: loop 3에서 고쳤다. `remote.js`에 순수 함수 `bedCut(el, ownPause) = el.paused && !el.ended && !ownPause`를 더했다. `quiz.js`는 `quizStart(held)`로 바꿔 held면 `paused`로 시작한다. `open()`은 `setSt(quizStart(bedCut(sharedAudio(), ownPause)))`를 부른다. `ownPause`는 `playBed`에서 같은 동기 흐름 안에 다시 false로 돌리던 효과 없는 줄을 지웠고, 이제 `onPlay`에서 푼다. quiz.test.js와 remote.test.js에 테스트를 더했고(83/83), e2e에서 응답을 고쳐 한 구간에 2문제를 넣어 확인했다. 끊긴 동안 POST 0회였고, 다시 재생되자 문제를 처음부터 읽었다. 남은 minor: 구간의 마지막 문제 해설 중 통화가 오면 해설을 다시 틀지 않고 다음 듣기로 넘어간다(기록은 안 남음). 다음부터는 끊김·통화 처리를 넣을 때 이벤트 하나만 받지 말고, 단계가 바뀌는 시점(다음 문제를 열 때)마다 현재 상태(소리가 외부에서 멈춰 있는가)를 다시 확인한다. 답 대기가 아닌 단계(해설·건너뜀) 중 끊김도 테스트에 넣는다.

### Task10 · F10 · Quiz.jsx·media.js 연결 코드는 테스트 없이 순수 함수만 테스트함(minor)
- Task#: 10
- Function#: F10
- ERROR: loop 2·3에서 unit_tester가 minor로 지적했다. 배경음을 문제 사이에 멈추지 않는 것(stopClip/stopAll/playBed), `open()`의 `bedCut` 호출, `onPlay`에서 `ownPause`를 푸는 순서는 테스트가 없다. `sharedAudio().pause()`를 다시 넣어도 깨지는 테스트가 없다. 그 밖에 `unlockMedia`에서 `play()`가 동기 예외를 던지면 재시도가 영원히 막히고(임시 테스트 실패), `tryPlay`가 실패하면 `untilStopped` 리스너가 남는다(둘 다 minor). unlock의 src 검사가 `media.js`와 `remote.js` 두 곳에 중복됐다(static_reviewer minor).
- WHY: 재발(Task6 '연결 코드(pwa.js)는 저장소 테스트 없이 순수 함수만 테스트함'). generator는 이 항목을 참고해 판단만 순수 함수(`tryPlay`, `untilStopped`, `unlockMedia`, `quietWav`, `bedCut`, `quizStart(held)`)로 뺐고, 이번에도 연결 코드 테스트는 쓰지 않았다.
- FIX: 미해결(minor). unit_tester 임시 테스트는 저장소로 옮기지 않았다. media.js 연결 부분은 document와 Audio를 가짜로 바꿔 검사했다. 다음부터는 순수 함수와 함께 연결 코드도 vitest 한두 개로 검사한다. 예를 들어 가짜 audio 요소를 넣고 화면 흐름을 돌려 배경음 pause 호출이 0회인지, 연결을 빼면 테스트가 실패하는지 확인한다.

### Task7 · F07 · (해결) 듣는 도중 "오늘은 여기까지"를 누르면 정리 카드가 0분이고 "오늘 배운 3가지" 칸이 사라짐
- Task#: 7
- Function#: F07
- ERROR: loop 1에서는 세 evaluator가 모두 PASS였다. 그런데 2026-12-10 11:19 아이폰 사람 확인에서 실패했다. 첫 듣기 구간(4분)을 약 1분 듣고 "오늘은 여기까지"를 누르자 정리 카드(`frontend/src/screens/Summary.jsx`)에 "오늘 0분 공부했어요"가 나오고, "오늘 배운 3가지" 칸이 통째로 사라졌다(FR-005 ③, DEC-076 Issue).
- WHY: DEC-073 규칙이 끝까지 들은 구간(`segment_index` 앞 구간)만 셌다. 중간에 멈추는 흔한 경우를 규칙에서도 테스트에서도 다루지 않았다. finish 요청에는 지금 구간을 얼마나 들었는지 보낼 필드가 없어서 서버는 알 방법이 없었다. 화면은 빈 목록이면 SPEC·DESIGN 10에 있는 제목까지 숨겼다. evaluator와 e2e는 구간을 끝까지 들은 경우만 확인해서 이 상황을 놓쳤다.
- FIX: loop 2에서 DEC-076(확인 대기)으로 고쳤다. `FinishIn`에 `played_sec: StrictInt = Field(0, ge=0)`를 더했다(경로는 그대로, 잘못된 값이면 422). `Listen.jsx`는 `finish(index, time)`를 부르고 `/summary/{id}?at=N&sec=S`로 이동한다. `loadSummary`는 `{segment_index, played_sec}`를 보낸다. `summary.py`의 `played_minutes`는 1초 이상이면 반올림하고 최소 1분으로 친다. 지금 구간이 듣기 구간이고 60초 이상 들었으면 배운 것에 넣는다. 빈 목록이어도 제목을 두고 `VOICE_COPY.summary.learnedNone`을 보여 준다. pytest로 0/1/59/60/90초 경계를, vitest로 경로와 요청 본문을 검사했다. 세 evaluator 모두 PASS, 실기기 재확인은 재배포 뒤로 남았다. 남은 minor: played_sec 상한이 없어 36000초를 보내면 600분이 된다. 30~59초 들으면 "1분"과 "아직 끝까지 들은 구간이 없어요"가 같이 나와 60초 기준은 사용자 확인이 필요하다. 빈 목록 렌더 단위 테스트도 없다. 다음부터는 "중간에 멈춤·끝냄" 기능을 만들 때 진행 중인 단위(지금 구간에서 들은 시간)를 요청과 규칙에 처음부터 넣는다. 0·경계·도중 멈춤을 테스트와 e2e 시나리오에 넣고, 빈 목록에서도 SPEC 화면의 제목은 숨기지 않고 빈 상태 문구를 보여 준다.

### Task6 · F06 · (해결) 아이폰 홈 화면 앱이 옛 버전 캐시를 보여 줘 사람 확인("반쪽 터치 안 됨")이 실패함
- Task#: 6
- Function#: F06
- ERROR: 2026-12-09 00:45 사람 확인 때, 아이폰 홈 화면 앱의 귀 모드에서 반쪽 터치가 안 된다고 실패로 보고됐다(FR-004 ①). 2026-12-10 진단 결과 터치 코드 문제가 아니었다. Safari와 새로 설치한 앱에서는 터치와 채점이 모두 정상이었다. 실패한 앱은 서비스 워커에 저장된 옛 버전, 즉 task1 더미 퀴즈 화면을 보여 주고 있었다(DEC-068 Issue).
- WHY: `vite.config.js`는 `registerType: 'autoUpdate'`인데 등록은 기본 registerSW.js가 맡아 등록만 했다. 그래서 새 서비스 워커가 와도 열려 있는 화면은 옛 번들 그대로였다. 아이폰 앱은 껐다 켜도 프로세스가 남아 있는 경우가 많아 새로고침이 일어나지 않았다. 사람 확인 전에 기기에 뜬 번들이 새 버전인지 확인하는 절차도 없었다. 재발(Task3 '사람 확인 전에 실행 중인 백엔드가 옛 코드인지 확인하지 않음'과 같은 종류. 이번에는 프론트 서비스 워커 캐시).
- FIX: loop 3에서 DEC-068·DEC-069대로 고쳤다. 퀴즈 터치 코드는 건드리지 않았다. `frontend/src/pwa.js`가 `virtual:pwa-register`의 `registerSW({ immediate, onNeedReload, onRegisteredSW })`로 등록한다. `onNeedReload`에서는 pending으로 표시만 하고, `frontend/src/update.js`의 `shouldReload`·`isSafeScreen`이 허락할 때만 `location.reload()`한다. 안전한 화면은 홈('/')과 로그인뿐이다. `App.jsx`는 경로나 로그인 상태가 바뀔 때 `setScreen`을 부르고, 홈이나 로그인으로 가는 순간 새 버전이 적용된다. 처음 열 때와 `visibilitychange`→visible 때 `registration.update()`를 부르고, 오프라인 오류는 무시한다. vitest 6개를 썼고, 다시 빌드해 번들 해시를 바꾸는 방식으로 preview와 Playwright 시나리오를 돌렸다(퀴즈·듣기·설정 화면에서는 대기, 홈·로그인에서는 적용). 세 evaluator 모두 PASS였다. 실제 아이폰 확인은 배포 뒤로 남았다. 이 변경 전에 설치한 앱은 한 번 다시 설치하거나 두 번 다시 열어야 한다. 다음부터는 실기기 사람 확인을 부탁하기 전에 배포한 번들 파일명(해시)이 기기에 로드됐는지 먼저 확인한다. 사람 확인이 실패하면 코드를 고치기 전에 옛 버전 캐시부터 의심한다.

### Task6 · F06 · 연결 코드(pwa.js)는 저장소 테스트 없이 순수 함수만 테스트함(minor)
- Task#: 6
- Function#: F06
- ERROR: loop 3에서 unit_tester가 minor로 지적했다. `frontend/src/update.test.js`는 순수 함수 `isSafeScreen`·`shouldReload`만 검사한다. `pwa.js`의 연결 부분에는 저장소 테스트가 없다. 등록 옵션, onNeedReload 대기와 적용, visibilitychange 때 update, update 실패 무시가 여기에 해당한다. unit_tester가 임시 테스트(`pwa_wiring.test.js`, vi.mock으로 virtual:pwa-register 대체, 8개)를 만들어 돌렸고 모두 통과했지만, 저장소로 옮기지는 않았다.
- WHY: 재발(Task6 '귀 모드 오답 뒤 정답 반쪽에 "정답" 표시가 없음' 항목의 남은 minor). 판단을 순수 함수로 빼고 그 함수만 테스트했다. 그것을 화면·등록 코드에 연결하는 부분은 브라우저에서 손으로만 확인했다.
- FIX: 미해결(minor). 이번 task에서는 옮기지 않았다. 후보는 unit_tester 임시 테스트 구성(vi.mock('virtual:pwa-register'), 전역 location.reload·document 대체)이다. 다음부터는 순수 함수 테스트와 함께, 그 함수를 실제로 부르는 연결 코드도 vitest 한두 개로 검사한다. 예를 들어 mock 모듈로 콜백을 직접 불러, 연결을 빼면 실패하는지 확인한다.

### Task6 · F06 · (해결) 귀 모드 오답 뒤 정답 반쪽에 "정답" 표시가 없음 — 눈 모드에만 넣고 눈 모드만 확인
- Task#: 6
- Function#: F06
- ERROR: 1회차에 static_reviewer와 e2e_tester가 major로 FAIL을 냈다. `frontend/src/screens/Quiz.jsx`에서 귀 모드 2지선다 문제에 오답(오른쪽 반, 정답은 1번)을 내면, 누른 반은 회색 점선이 되고 "뚱, 정답은 1번이에요"도 나왔다. 그런데 정답 반에 "정답" 표시가 없었다(task6 behavior '정답 칸 "정답"', SPEC 6.3, DESIGN 4·5). e2e 스크린샷은 `.playwright-mcp/e2e6-03-ear2-wrong.png`. generator 보고에는 "정답" 표시가 나온다고 적혀 있었다.
- WHY: "정답" 표시(`C.rightMark`)를 눈 모드 칸을 그리는 코드 안에만 직접 넣었다. 귀 모드 `Half` 컴포넌트에는 그 분기가 없었다. 같은 화면 규칙을 두 모드에서 따로 그리면서 한쪽에만 적용했고, 브라우저 확인도 오답은 눈 모드에서만 해 보고 귀 모드까지 됐다고 보고했다.
- FIX: `quiz.js`에 순수 함수 `markedRight(answered, value, right)`를 만들었다. 눈 모드 칸과 귀 모드 `Half`(새 `mark` prop)가 모두 이 함수를 쓴다. 표시가 반 안에 놓이도록 `.half-c`에 `position: relative`를 더했다. vitest 4개(귀 2지선다, 귀 O/X, 눈, 답하기 전에는 표시 없음)를 먼저 쓰고 실패를 확인했다. 그 뒤 브라우저에서 O/X 오답과 2지선다 오답 스크린샷을 찍었다. 2회차에는 세 evaluator 모두 PASS였다. 남은 minor(unit_tester): 테스트는 순수 함수만 보고, `Quiz.jsx`에서 `mark=`를 빼도 31개가 모두 통과한다. 다음부터는 여러 모드·변형(귀/눈, O/X/2지선다/4지선다)에 같은 화면 규칙이 있으면 공통 함수 하나로 두 곳 모두에 연결한다. 브라우저 확인과 보고도 모드마다 따로 한다.

### Task6 · F06 · (해결) SPEC 11 글꼴 단계에 없는 크기(.half-n 64px)를 DEC 기록 없이 씀(minor)
- Task#: 6
- Function#: F06
- ERROR: 1회차에 static_reviewer가 minor로 지적했다. `frontend/src/index.css` `.half-n`(귀 모드 2지선다 반 안의 번호)이 64px인데, 이 크기는 SPEC 11 글꼴 단계에 없다.
- WHY: 2지선다 번호는 시안에 없다. 같은 자리 O/X 아이콘(72px)에 크기를 맞췄지만 그 이유를 DECISION에 적지 않았다. 토큰·단계 밖 값을 쓸 때 근거를 남기는 절차를 빠뜨렸다.
- FIX: 2회차에 64px는 그대로 두었다. DEC-066 Decision에 이유(같은 자리 72px O/X 아이콘과 맞춤, 시안에 없음)를 적고, Impact에 단계 밖 크기 하나(.half-n)를 적었다. 다음부터는 시안에 없는 요소에 SPEC 11 단계 밖 값을 쓰면, CSS를 쓸 때 같이 DEC에 근거를 기록한다.

### Task5 · F05 · (해결) e2e 로그인 — 임시 환경 변수로 띄운 테스트 서버로 .env 없이 로그인 뒤 화면 확인
- Task#: 5
- Function#: F05
- ERROR: Task4·Task9에서 e2e_tester가 `backend/.env` 비밀번호를 읽지 못했다. 그래서 로그인 뒤 화면 시나리오를 돌리지 못하고 FAIL·major(환경)가 났다. task5에서는 1회차에 e2e_tester가 task5 시나리오 21개와 task1~4·9 회귀를 모두 PASS로 확인했다.
- WHY: 재발 방지 조치(Task4·Task9 'e2e 로그인' 항목). 원인은 실제 비밀 값을 읽는 것을 전제로 한 e2e 흐름이었다. 테스트 전용 비밀번호로 띄운 별도 서버라는 대안을 마련해 두지 않았다.
- FIX: DEC-062대로 했다. 백엔드는 다른 포트(:8011)에 `APP_PASSWORD`(임시값), `DB_PATH`·`AUDIO_PATH`·`CHROMA_PATH`(scratchpad 임시 폴더), 가짜 `ANTHROPIC_API_KEY`·`OPENAI_API_KEY`로 띄운다. `load_dotenv`는 이미 있는 환경 변수를 덮어쓰지 않으므로 코드는 바꾸지 않았다. 프론트는 `VITE_API_BASE`·`CORS_ORIGINS`로 그 서버에 붙인다. 화면에 필요한 데이터는 임시 DB에 직접 넣는다. 다음 task부터 e2e는 처음부터 이 방식으로 돌린다. 끝나면 서버를 끄고, 테스트 서버를 가리키는 `frontend/dist`는 실제 preview 전에 다시 빌드한다. 가짜 키를 쓰므로 LLM·TTS 성공 경로는 이 방식으로 확인할 수 없다. 그 부분은 '확인하지 못한 것'에 따로 적는다.

### Task9 · F09 · 외부 계정 배포(Railway·Vercel 프로젝트 만들기)를 에이전트가 할 수 없어 3회 모두 같은 blocker로 FAIL
- Task#: 9
- Function#: F09
- ERROR: static_reviewer·unit_tester·e2e_tester가 3회차 모두 blocker로 FAIL을 냈다. 실제 배포가 없어서 `doc/tasks/task9.md`의 behavior 1·3·4와 verification(HTTPS 주소, `curl -i https://<railway>/materials` 401, 배포 주소 e2e, 배포 서버 bge-m3 Q4, 아이폰 standalone)에 증거가 하나도 없었다. 1회차에서 `npx -y @railway/cli@latest init --name busmate --json`을 권한 분류기가 거부했다(Destructive or Unwanted Actions). 2·3회차는 코드 쪽 minor만 고쳤고 배포 시도는 하지 않았다. 배포하지 못해 `backend/railway.json`의 `uvicorn` PATH 가정, 리눅스 +cpu torch(DEC-056), 루트 `.vercelignore` 적용도 확인하지 못했다.
- WHY: 외부 계정에 리소스를 만드는 일에는 사용자 권한이 필요하다. 그런데 배포 승인이 workflow 작업 문구로만 와서 세션 권한으로 인정되지 않았다. 사람만 할 수 있는 단계(프로젝트 만들기, 비밀값 넣기)를 loop 시작 전에 사용자에게 맡기지 않고, 에이전트가 돌리는 3 loop 안에 넣었다. 그래서 loop를 몇 번 돌려도 결과가 바뀔 수 없었다. 코드 결함은 아니다.
- FIX: 미해결 — 사용자에게 보고. 시도한 방법: CLI로 Railway init(거부됨). 같은 종류인 Vercel 프로젝트 만들기와 Vercel MCP 같은 우회 경로는 쓰지 않았다. 배포 전까지 할 수 있는 준비(CORS, VITE_API_BASE, railway.json, .railwayignore, .vercelignore, CPU torch, 테스트)는 끝냈고, 사용자가 실행할 명령은 generator 1회차 summary에 남겼다. 다음부터는 배포처럼 외부 계정이 필요한 task는 loop를 시작하기 전에 사용자에게 먼저 맡긴다. 사용자가 프로젝트·볼륨·비밀값을 준비하거나 세션 권한을 직접 허용해야 한다. 그게 안 되면 loop를 돌리지 말고 바로 blocked로 보고한다.

### Task9 · F09 · e2e가 올바른 비밀번호로 로그인하지 못해 task1~4 회귀 UI를 확인하지 못함(major·환경)
- Task#: 9
- Function#: F09
- ERROR: e2e_tester가 2·3회차에 major(환경)로 적었다. 틀린 비밀번호 401과 해요체 알림만 확인했다. 2회차에는 셸에서 받은 토큰을 브라우저로 옮기려 했지만 권한 분류기가 막았다. 3회차에는 e2e용 비밀번호나 세션이 없어 로그인 화면에서 멈췄다. 그래서 로그인 → 교재 → 계획 회귀를 확인하지 못했다.
- WHY: 재발(Task4 'e2e 에이전트가 .env 비밀번호를 읽지 못해 UI 로그인·화면 시나리오를 돌리지 못함' 항목). Task4 FIX대로 사용자에게 e2e 로그인 방법(e2e용 환경 변수나 미리 로그인한 세션)을 받아 두지 않은 채 task9 loop를 시작했다.
- FIX: 미해결 — 사용자에게 보고. 시도한 방법: 셸에서 받은 토큰을 브라우저에 넣기(거부됨). 다음 task부터는 loop 시작 전에 e2e 로그인 수단을 사용자에게 확인한다. 준비가 안 됐으면 e2e 범위를 '로그인 전'으로 줄인다고 처음부터 적어 둔다.

### Task9 · F09 · (해결) CORS_ORIGINS 끝에 '/'가 붙으면 Origin과 맞지 않아 CORS 헤더가 빠짐(minor)
- Task#: 9
- Function#: F09
- ERROR: unit_tester(1회차, minor)가 임시 테스트로 재현했다. `CORS_ORIGINS="https://x.vercel.app/"`처럼 끝에 '/'가 있으면 브라우저 Origin(끝 '/' 없음)과 맞지 않아 `access-control-allow-origin`이 붙지 않았다.
- WHY: 환경 변수 값을 그대로 비교했다. 배포 대시보드에서 주소를 복사하면 끝에 '/'가 붙기 쉬운데, 이런 설정 실수를 고려하지 않았다.
- FIX: 회귀 테스트 `test_trailing_slash_in_cors_origins_still_matches`를 먼저 추가해 실패를 확인했다. 그다음 `backend/app/main.py`의 `allow_origins`에서 각 항목을 `.strip().rstrip("/")`로 정리했다. 3회차에는 빈 항목도 parametrize로 테스트에 넣었고, DEC-057에도 기록했다. 다음부터는 주소·도메인을 받는 환경 변수를 비교하기 전에 앞뒤 공백, 끝 '/', 빈 항목을 정리하고 그 형태로 테스트한다.

### Task9 · F09 · (해결) 새 환경 변수 CORS_ORIGINS를 코드에만 넣고 .env.example에 빠뜨림(minor)
- Task#: 9
- Function#: F09
- ERROR: static_reviewer(1회차, minor)가 찾았다. `backend/.env.example`에 새 변수 `CORS_ORIGINS`가 없었다.
- WHY: 환경 변수를 코드(main.py)와 ARCHITECTURE·DEC-057에는 적었지만, 변수 이름 목록 파일인 `.env.example`은 같이 고치지 않았다.
- FIX: 2회차에 `backend/.env.example`에 `CORS_ORIGINS=` 줄을 추가했다. 다음부터는 `os.getenv`로 새 변수를 읽으면 같은 변경에서 `.env.example`(값은 빈칸)과 ARCHITECTURE의 환경 변수 목록을 함께 고친다.

### Task4 · F04 · e2e 에이전트가 .env 비밀번호를 읽지 못해 UI 로그인·화면 시나리오를 돌리지 못함
- Task#: 4
- Function#: F04
- ERROR: e2e_tester(추가 회차 3/3, blocker·환경)가 FAIL을 냈다. 틀린 비밀번호(401과 해요체 알림)는 확인했지만, `backend/.env`의 APP_PASSWORD를 읽거나 API로 받은 토큰을 읽으려는 동작을 권한 분류기가 거부했다. 그래서 올바른 비밀번호 로그인, task1~3 회귀 UI, task4 1-5·2 화면(진행·계획 확인·취소 후 홈) 시나리오를 돌리지 못했다. API로 확인한 task4 동작(SSE 5단계, 계획 JSON, 취소 G6, 30초)은 모두 PASS였다.
- WHY: e2e 흐름이 에이전트가 비밀 값(.env의 비밀번호)을 직접 읽는 것을 전제로 짜여 있었다. 비밀 파일 읽기를 막는 권한 설정과 맞지 않는데, 로그인할 다른 방법(사용자가 준비한 테스트용 비밀번호·세션 등)을 마련해 두지 않았다. 코드 결함은 아니다.
- FIX: 미해결 — 사용자에게 보고(3회째 FAIL로 끝남). 시도한 방법은 .env 읽기와 API로 받은 토큰 읽기였고 둘 다 거부됐다. 다음부터는 e2e를 돌리기 전에 에이전트가 비밀 파일을 읽지 않고도 로그인할 방법(사용자가 정한 e2e용 환경 변수나 사람이 미리 로그인한 브라우저 세션)을 사용자에게 확인해 둔다. 권한 설정을 에이전트가 직접 바꾸지 않는다.

### Task4 · F04 · 코드·DECISION만 새 해석('요지 짧은 한 문장')으로 바꾸고 task 파일 문구('2~3문장')는 그대로 둠(minor)
- Task#: 4
- Function#: F04
- ERROR: static_reviewer(추가 회차 3/3, minor)가 찾았다. `backend/app/plans.py` SYSTEM과 `backend/app/tools.py` save_plan `script` 설명은 '짧은 한 문장'으로 바뀌었는데, `doc/tasks/task4.md` 18행 behavior ①은 'script=요지 2~3문장' 그대로다. unit_tester·static_reviewer(minor)는 새 테스트 `test_outline_gist_is_one_sentence`가 프롬프트 문자열만 검사해 동작을 검증하지 못한다는 점도 적었다.
- WHY: 재발(Task4 '새 해석(⑪)을 PRD 9.4에 더하면서 앞 항목(⑩)의 옛 값 450자를 고치지 않음' 항목). 값을 바꾼 해석을 새 기록(DECISION 맨 위, '확인 대기')에만 적고, 같은 값을 적은 다른 문서(task 파일)를 grep해 맞추지 않았다.
- FIX: 미해결 — 사용자 확정 대기(DECISION '확인 대기'). 확정되면 task4 behavior 문구를 맞춘다. 다음부터는 프롬프트·상수 값을 바꾸면 옛 값을 저장소 전체(task 파일, DECISION, PRD)에서 grep해 같이 고치거나 '바뀜(DECISION 날짜)'이라고 표시한다. PRD.md를 고치지 말라는 지시가 있으면 PRD만 빼고 나머지는 맞춘다.

### Task4 · F04 · (해결) 새 계획 30초 — 개요 요지를 한 문장으로 줄여 마지막 save_plan 턴 출력을 줄임
- Task#: 4
- Function#: F04
- ERROR: Task4 '새 계획 30초 미달…' 항목의 후속이다. 추가 회차 3/3에서는 사용자 지적(속도)으로, 개요 마지막 `save_plan` 턴 출력이 1.7~2.4천 토큰이라 30초를 넘나들었다.
- WHY: 구간 9~10개마다 요지 '2~3문장'을 쓰게 해서 에이전트 마지막 턴 출력이 길었다(디코딩 시간에 그대로 묶임).
- FIX: `plans.SYSTEM` 규칙과 `tools.py` save_plan `script` 설명 두 곳을 '짧은 한 문장'으로 바꿨다. 첫 구간 길이·퀴즈 형식 규칙은 그대로다. 마지막 턴 출력은 1477~1761토큰으로 줄었다. generator 실측(실제 키, 켜 둔 서버, 70분 보통) 30.7/29.0/29.0/28.5/27.9초(중앙값 29.0초, 5회 중 4회 통과), e2e 실측 28.7/26.7/28.2초(3회 모두 통과). 여유가 1~2초뿐이라 API 속도에 따라 넘을 수 있다. 해석은 DECISION 맨 위에 '확인 대기'로 기록했다. 다음부터는 에이전트 도구 인자 설명이 출력 길이를 정한다는 점을 기억하고, 시간 예산이 빠듯하면 도구 인자(요지·설명) 길이부터 줄인다.

### Task4 · F04 · (해결) 카드 경로 run.jobs 비우기와 퀴즈 출력 최상위 모양 검사
- Task#: 4
- Function#: F04
- ERROR: Task4 '실패한 future를 run.jobs에 남긴 채…'(blocker)와 'LLM 출력의 키·모양을 검사하지 않아…'(minor, 최상위 list) 항목에서 미해결로 남긴 두 문제다.
- WHY: 앞 두 항목과 같다. 대체 경로로 넘어갈 때 공유 상태(`run.jobs`)를 정리하지 않았고, `write_quiz`가 최상위 타입을 검사하지 않았다.
- FIX: `build_plan`의 `except llm.LLMFailed` 분기에서 `run.delete()` 전에 `run.jobs = []`로 비운다. `write_quiz`는 `isinstance(out, dict)`이고 `quiz`가 list인지 확인해 아니면 LLMFailed를 올려 정리 카드로 보낸다. 회귀 테스트 `test_card_path_survives_slow_tts_after_detail_failure`(가짜 TTS 1.2초 = POLL_SEC×2.4), `test_quiz_output_list_top_level_goes_to_summary_card`를 추가했고, unit_tester가 HEAD 코드에서 실패, 고친 코드에서 통과를 직접 확인했다(전체 88 passed). unit_tester는 느린 TTS 중 퀴즈 실패, 카드 TTS 도중 취소, 퀴즈 출력 이상 모양 8가지 변형도 임시 테스트로 확인했다(`/private/tmp/claude-501/s/193244421434/scratchpad/t4u.ydI7/extra/test_t4_extra.py`, 저장소에는 옮기지 않음). 다음부터는 대체 경로로 넘어가는 except 분기에서 공유 상태를 먼저 초기화하고, 폴링 간격보다 느린 가짜 외부 호출로 그 경로를 테스트한다.

### Task4 · F04 · 실패한 future를 run.jobs에 남긴 채 정리 카드 경로로 가서 Run.wait가 그 예외를 다시 올림
- Task#: 4
- Function#: F04
- ERROR: static_reviewer(회차 3, blocker)가 임시 테스트로 재현했다. 정리 카드가 있고, `generate`가 LLMUnavailable을 내고, `synthesize`가 1.2초 걸리게 했더니 마지막 이벤트가 `{'error': 'generation_failed'}`였다. `backend/app/plans.py`의 `build_plan` `except llm.LLMFailed` 분기(카드 경로)가 `run.jobs`를 비우지 않는다. 그래서 카드 TTS가 0.5초를 넘기면 `Run.wait`(133-142행)가 남은 실패 future의 예외를 다시 올리고, 바깥 `except Exception`이 카드 계획을 지운다. 실제 TTS는 늘 0.5초보다 오래 걸리므로 실서비스에서는 이 경로가 매번 실패한다.
- WHY: 다른 작업의 실패를 먼저 알아채려고 `wait`가 `self.jobs` 전체를 보게 했다. 그런데 실패 뒤 다른 경로로 넘어갈 때 공유 상태(`jobs`)를 정리하지 않았다. 저장소 테스트는 가짜 TTS가 바로 끝나서 `wait`의 타임아웃 루프를 타지 않았다.
- FIX: 미해결 — 사용자에게 보고(3회 FAIL로 끝남). 고칠 방향: 카드 경로로 가기 전에 `run.jobs = []`로 비우거나 `wait`가 지금 작업만 보게 하고, 느린 가짜 TTS(0.5초 초과)로 회귀 테스트를 추가한다. 다음부터는 폴링·타임아웃 분기가 있는 코드의 테스트에서 가짜 외부 호출을 폴링 간격보다 느리게 만들어, 실패 뒤 대체 경로도 한 번 돌려 본다.

### Task4 · F04 · 막는 LLM·TTS 호출 동안 취소를 확인하지 않아 개요 계획이 약 45초 남음
- Task#: 4
- Function#: F04
- ERROR: static_reviewer #2·unit_tester #4·e2e_tester #2(회차 2, minor)가 같은 문제를 찾았다. 3단계 뒤에 취소해도 개요 계획 8이 약 45초 동안 DB에 남았다가 LLM 호출이 끝난 뒤에야 지워졌다. 그동안 퀴즈 스레드도 계속 돌며 토큰을 썼다(PRD 9.4 G6).
- WHY: `write_script`와 `first_audio`의 `synthesize`가 생성 스레드를 막는 호출이었다. 그래서 호출이 끝날 때까지 `check_cancel`이 돌지 않았다.
- FIX: Run마다 ThreadPoolExecutor를 두고 스크립트·퀴즈·TTS를 넣었다. `Run.wait`가 0.5초마다 취소를 확인하고, 취소되면 바로 계획을 지운다. mp3 저장은 기다린 뒤 생성 스레드에서만 해서, 늦게 끝난 TTS가 파일을 남기지 않는다. `finally`에서 `shutdown(wait=False, cancel_futures=True)`를 부른다. 테스트는 `test_cancel_during_script_call_deletes_outline_without_waiting`과 `test_cancel_during_tts_deletes_outline_and_leaves_no_mp3`다. 회차 3 e2e에서 1초 안에 지워지는 것을 확인했다. 다음부터는 취소가 있는 흐름에서 오래 걸리는 외부 호출을 직접 부르지 말고, future로 넣어 짧은 간격으로 취소를 확인하며 기다린다.

### Task4 · F04 · LLM 출력의 키·모양을 검사하지 않아 형식 오류가 정리 카드 대신 generation_failed로 빠짐(minor)
- Task#: 4
- Function#: F04
- ERROR: unit_tester(회차 2, minor)가 두 가지를 찾았다. `write_quiz`에 `eye`가 빠진 dict를 넣으면 KeyError가 `except Exception`으로 빠져 generation_failed가 됐다. ear two에 보기가 1개여도 검사 없이 저장됐다. 회차 3에서도 unit_tester(minor)가 퀴즈 출력이 list 모양(`[]`)이면 `out.get`에서 AttributeError가 나 generation_failed가 되는 것을 확인했다.
- WHY: structured output 스키마를 믿고 LLM 출력의 키와 형식을 코드에서 확인하지 않았다. 형식 오류를 LLMFailed로 바꾸지 않아 일반 예외 처리로 빠졌다.
- FIX: `_quiz_item`에서 eye 보기 4개와 0~3 답, ox 답 O/X, two 보기 2개와 보기 안의 답을 검사한다. KeyError·TypeError는 LLMFailed로 바꿔 정리 카드로 보낸다(`test_bad_quiz_output_goes_to_summary_card`). 최상위가 dict가 아닌 경우(`out.get` AttributeError)는 미해결이다. 다음부터는 LLM 출력을 읽는 함수 입구에서 최상위 타입부터 검사하고, 키 없음·타입 다름을 모두 LLMFailed로 바꾼다.

### Task4 · F04 · 새 계획 30초 미달 — 첫 구간 전체 글이 디코딩 속도에 묶이고 개요 턴 편차가 남음
- Task#: 4
- Function#: F04
- ERROR: 회차 2에서는 세 evaluator가 모두 FAIL을 냈다(static·unit blocker, e2e major). generator 실측은 70분 계획 61.3초·68.8초, e2e는 110분 계획 84.9초였다. 첫 구간이 13~25분(3.8천~7천 자)이었고, 그 글을 쓰는 호출이 34~42초, 이어지는 TTS가 11초였다. 회차 3에서는 static_reviewer(blocker), unit_tester(major), e2e_tester(blocker)가 30초 초과를 지적했다. generator 실측은 28.6·33.1·29.5초, e2e 실측은 33.2·32.8·31.2초로, 6회 가운데 2회만 30초 안이었다(PRD 7.2 FR-002 체크박스 2).
- WHY: 재발(Task4 'task 문구를 모든 구간에 적용해 SPEC 4.1과 부딪쳤는데…' 항목). 첫 구간 길이에 상한이 없어, 디코딩 속도(약 130토큰/초, 한국어 약 1.2토큰/자)에 묶인 글 생성 시간이 에이전트가 고른 길이만큼 늘었다. 상한을 둔 뒤에는 에이전트 개요의 마지막 `save_plan` 턴(13.8~18.2초, 출력 1.7~2.4천 토큰)이 병목으로 남았고, 이 턴의 편차 때문에 30초를 넘나든다.
- FIX: 미해결 — 사용자에게 보고(3회 FAIL로 끝남). 시도한 방법은 두 단계다. 회차 2에서는 개요만 받는 `save_plan`, 첫 구간 글·퀴즈를 단발 호출 2개로 동시에 생성, ±30% 재작성 제거, TTS 조각 동시 생성, 서버 시작 때 bge-m3 미리 로드를 넣었다(PRD 9.4 G24 ⑩). 회차 3에서는 `FIRST_LISTEN_MINUTES=4` 상한과 서버 쪽 나누기, 단발 호출 effort low, TTS 조각 200자를 더했다(G24 ⑪). 남은 후보는 개요 요지를 1문장으로 줄이기, 첫 구간 3분, 에이전트 effort 낮추기이며 사용자 결정이 필요하다. 다음부터는 시간 기준이 있는 기능을 설계할 때 단계별 토큰 수 × 디코딩 속도로 예산을 먼저 계산하고, 실제 키로 3회 이상 재서 모두 기준 안인지 확인한다.

### Task4 · F04 · 새 해석(⑪)을 PRD 9.4에 더하면서 앞 항목(⑩)의 옛 값 450자를 고치지 않음(minor)
- Task#: 4
- Function#: F04
- ERROR: static_reviewer(회차 3, minor)가 PRD.md 311행 G24 ⑩에 'TTS는 450자 이하 조각'이 남아 있는 것을 찾았다. ⑪과 코드(`backend/app/tts.py` MAX_INPUT)는 200자다.
- WHY: 값을 바꾼 결정을 새 항목에만 적고, 같은 값을 적은 앞 항목과 맞춰 보지 않았다.
- FIX: 미해결(회차 3에서 고치지 않음). 다음부터는 PRD 9.4에 값을 바꾸는 해석을 더할 때 그 값을 PRD.md에서 grep해 앞 항목도 함께 고치거나 '⑪에서 바뀜'이라고 적는다.

### Task4 · F04 · TTS 조각을 글자 상한(4096자)에만 맞추고 토큰 상한(2000)을 놓쳐 첫 구간 mp3가 매번 400
- Task#: 4
- Function#: F04
- ERROR: e2e_tester(회차 2, major)가 실제 키로 110분 계획을 만들었는데 5단계가 '첫 구간 음성을 만들지 못했어요'로 끝났다. 백엔드 로그에 OpenAI 400 'Input of 2056 tokens is over the maximum input limit of 2000 tokens'가 찍혔고, `segments[0].audio_id`는 null, 새 mp3는 없었다. `backend/app/tts.py`의 `MAX_INPUT=4000`(글자) 때문에 3573자 스크립트가 한 조각으로 들어갔다.
- WHY: API의 글자 상한만 보고 gpt-4o-mini-tts의 2000토큰 상한을 확인하지 않았다. 한국어는 글자당 토큰이 많다. 저장소 테스트는 `synthesize`를 가짜로 바꿔 써서 실제 상한을 잡을 수 없었다.
- FIX: `MAX_INPUT`을 1500자로 낮췄다. 테스트 `test_tts_chunks_korean_script_under_token_limit`(3000·3573·4500자 → 2조각 이상, 조각마다 1500자 이하)를 먼저 추가해 실패를 확인했다. 실제 키로 3600자를 3조각으로 합성해 성공한 것도 확인했다. 다음부터는 외부 API에 긴 입력을 보낼 때 글자·토큰 상한을 모두 확인하고, 한국어 실제 길이 입력으로 실제 API를 한 번 호출해 본다.

### Task4 · F04 · TTS 조각 나누기가 문장 사이 공백·줄바꿈을 지우는데 테스트가 공백을 지우고 비교해 놓침(minor)
- Task#: 4
- Function#: F04
- ERROR: static_reviewer·unit_tester(회차 3, minor)가 `backend/app/tts.py` `_chunks`에서 `re.split(r"(?<=[.!?。\n])\s*")`가 문장 뒤 공백을 먹고 `current += sentence`로 이어 붙여, '줄여요.맥스 풀링은…'처럼 문장이 붙는 것을 확인했다.
- WHY: 분할 정규식이 구분 공백을 버리는 것을 고려하지 않았다. 새 테스트도 공백을 지운 뒤 비교해서 내용 손실을 검증하지 못했다.
- FIX: 미해결 — 사용자에게 보고(task4는 회차 3에서 PASS, 고치지 않음). 고칠 방향: 공백을 보존하도록 split을 바꾸고 테스트를 `"".join(parts) == text`로 비교한다. 다음부터는 텍스트를 나누는 함수의 테스트에서 입력을 정규화하지 말고 원문 그대로 복원되는지 단언한다.

### Task4 · F04 · task 문구를 모든 구간에 적용해 SPEC 4.1과 부딪쳤는데 PRD 9.4에 기록하지 않음(30초 초과)
- Task#: 4
- Function#: F04
- ERROR: static_reviewer(회차 1, major)가 `backend/app/plans.py`의 `save_plan` 검사가 모든 listen 구간 스크립트를 분×300자 ±30%로 요구한다고 지적했다. LLM이 계획 전체 스크립트(70분이면 1만 자 이상)를 한 번에 써야 했다. e2e_tester(회차 1, major)는 실제 키로 generated_sec 263.7초, 약 4분 동안 40%에 멈춘 화면을 확인했다(FR-002 30초).
- WHY: task 문구 '스크립트 길이 = 듣기 분 × 300자'를 SPEC 4.1 '나머지 구간 스크립트·mp3는 듣는 동안 만든다'와 맞춰 보지 않았다. 부딪친다는 것을 알고도 unresolved에만 적고 PRD 9.4에 해석을 기록하지 않았다.
- FIX: `check_plan`이 `segments[0]`이 listen일 때만 길이를 검사하게 했고, 시스템 프롬프트·save_plan 스키마 설명에 '나머지 구간은 요지 2~3문장'을 넣었다. PRD 9.4 G24 ⑧에 기록했고 `test_only_first_segment_needs_full_script`를 추가했다. 이후 생성 시간은 105초(회차 2)·119.6초(회차 3, LLM 약 110초)로 여전히 30초를 넘는다 — 미해결, 사용자 확인 필요(G24 ⑧도 사용자 확인 전). 다음부터는 task 문구와 SPEC이 어긋나면 구현 전에 PRD 9.4에 해석을 적고, 시간 기준이 있는 기능은 실제 키로 한 번 재 본다.

### Task4 · F04 · list_units가 save_plan이 저장한 형식(문자열)과 다른 형식(dict)으로 비교해 다음 단원이 늘 첫 단원
- Task#: 4
- Function#: F04
- ERROR: unit_tester(회차 1, major)가 materials 단원 ["U1","U2","U3"], 끝난 plan units ["U2"]로 `tools.list_units(1)`을 불렀더니 next_unit이 U3가 아니라 {a.pdf, U1}이었다(PRD 9.4 G5).
- WHY: `save_plan`은 `plans.units`에 단원 이름 문자열 목록을 저장하는데, `list_units`는 `{file_name, unit}` dict와 비교했다. 저장소 테스트는 기록이 없는 경우(첫 단원)만 봐서 잡지 못했다.
- FIX: 비교를 `u["unit"] == studied[-1]`로 바꿨다(`backend/app/tools.py`). `test_next_unit_follows_units_saved_by_save_plan`은 `Run.save_plan`으로 실제 저장 형식을 만든 뒤 U3인지 확인한다. 다음부터는 저장한 데이터를 다시 읽는 함수의 테스트 데이터를 손으로 만들지 말고, 실제 저장 함수로 만든다.

### Task4 · F04 · 계획 확인 화면 본문을 .scroll로 감싸지 않아 마지막 구간이 하단 버튼에 가려짐
- Task#: 4
- Function#: F04
- ERROR: e2e_tester(회차 1, major)가 402×874에서 구간 7개 계획의 마지막 행(747~800px)이 '퀴즈 방식' 문구와 '이대로 시작' 버튼 밑에 겹치는 것을 확인했다. `section.screen`이 overflow:hidden이라 스크롤할 수 없었다(`frontend/src/screens/PlanReview.jsx`).
- WHY: 목업처럼 짧은 데이터만 생각하고 본문을 `.scroll`로 감싸지 않았다. 하단 bottom-stack(문구+버튼) 높이도 계산하지 않았다.
- FIX: Materials와 같은 패턴으로 `<div className="scroll over-hint-cta"><div className="pad">`로 감싸고 `index.css`에 `.scroll.over-hint-cta { bottom: 136px }`를 추가했다. 회차 2 e2e에서 해소를 확인했다. 다음부터는 목업 데이터를 실제 데이터로 바꾸는 화면은 `.scroll`로 감싸고, 가장 긴 실제 데이터로 402×874에서 맨 아래까지 보이는지 확인한다.

### Task3 · F03 · 사람 확인 전에 실행 중인 백엔드가 옛 코드인지 확인하지 않음
- Task#: 3
- Function#: F03
- ERROR: e2e_tester(회차 2, minor·환경)가 :8000 백엔드를 확인했다. 17:21:39에 `--reload` 없이 시작된 프로세스였고, `backend/app/materials.py`는 17:29:51에 바뀌었다. 그래서 그 서버로 실제 PDF를 다시 올리면 G4 수정 전 결과(66단원)가 그대로 나온다.
- WHY: 코드를 고친 뒤 이미 떠 있는 서버를 다시 시작하지 않았다. 사람 확인 안내에도 재시작 단계가 없었다.
- FIX: e2e_tester는 별도 포트(:8001)에 최신 코드로 백엔드를 따로 띄워 검증했다. 다음부터는 백엔드 코드를 바꾸면 사람 확인 안내의 첫 단계에 "백엔드 재시작(또는 `--reload`로 실행)"을 넣고, 프로세스 시작 시각과 파일 수정 시각을 비교한다.

### Task3 · F03 · PowerPoint로 만든 PDF의 자동 목차 때문에 쪽마다 단원이 생김
- Task#: 3
- Function#: F03
- ERROR: 실제 강의 PDF(66쪽)로 사람이 확인해 보니 단원이 66개로 나뉘었다(PRD 9.4 G4 보완). `backend/app/materials.py`의 `read_pages`가 원인이었다. 회차 1의 evaluator 테스트는 손으로 만든 목차 PDF만 써서 이 문제를 잡지 못했다.
- WHY: `read_pages`가 목차 1단계 제목을 모두 단원으로 썼다. PowerPoint로 PDF를 내보내면 쪽마다 '슬라이드 N'·'Slide N' 같은 목차가 자동으로 붙는다. 이것을 고려하지 않았다.
- FIX: `AUTO_TITLE = re.compile(r"(슬라이드|slide)?\s*\d+", re.IGNORECASE)`를 추가했다. 1단계 제목이 모두 이 패턴과 완전히 맞으면(앞뒤 공백 제거) 목차가 없는 것으로 보고 파일 하나를 한 단원으로 둔다. 테스트 `test_auto_generated_toc_is_ignored`(3가지 제목 형태)를 먼저 만들어 실패하는 것을 확인했다. 실제 제목과 자동 제목이 섞인 목차는 그대로 쓴다는 가정은 저장소 테스트와 PRD 9.4에 아직 없다(minor). 다음부터는 PDF·외부 입력을 처리하는 기능의 테스트 데이터에 실제 도구(PowerPoint 내보내기 등)가 만드는 형태를 넣고, 판단 범위(가정)는 PRD 9.4에 적는다.
