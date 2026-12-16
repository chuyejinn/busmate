"""모델·목소리·문구 상수. 하드코딩하지 않고 여기서 읽는다(AGENTS.md 코드 규칙)."""

CLAUDE_MODEL = "claude-sonnet-5-5"  # PRD 9.4 Q7
OPENAI_FALLBACK_MODEL = "gpt-5.4-mini"  # PRD 9.4 Q8. 2026-12-14: 의뢰인 OpenAI 계정에 gpt-6.2-sol 권한이 없어, 도구 호출이 되는 모델로 바꿈
TTS_MODEL = "gpt-4o-mini-tts"  # PRD 9.4 Q3. 2026-12-14: 날짜가 붙은 버전은 의뢰인 계정에 권한이 없어 기본 이름으로
OPENAI_EMBED_MODEL = "text-embedding-3-small"  # EMBED_PROVIDER=openai일 때 교재 임베딩(DEC-097)

# 목소리 3종(PRD 9.4 Q3). 첫 번째가 기본.
VOICES = [
    {"id": "marin", "name": "따뜻한 안내형"},
    {"id": "onyx", "name": "차분한 낮은 목소리"},
    {"id": "nova", "name": "친근한 밝은 목소리"},
]
DEFAULT_VOICE = VOICES[0]
# 설정 › 미리 듣기 고정 문장. 목소리별로 한 번 만들어 재사용한다(SPEC 5.4, PRD 9.4 G7)
VOICE_SAMPLE_TEXT = "안녕하세요. 오늘 출근길도 제가 함께 공부할게요."

FILL_TRIES = 3  # 구간·퀴즈 음성 만들기를 이만큼 해 보고 안 되면 기기 음성(DEC-100)
FILL_RETRY_SEC = 2  # 다시 만들기 전에 쉬는 초 × 실패 횟수
CHARS_PER_MINUTE = 300  # 스크립트 길이 = 듣기 분 × 분당 글자 수(SPEC 4.3, 초기값)
# 새 계획 첫 듣기 구간 상한(분). 30초 안에 첫 음성까지 만들기 위해(PRD 9.4 G24 ⑪)
FIRST_LISTEN_MINUTES = 4
NOT_IN_BOOK = "교재에 없음"

# 자동 모드(FR-007, SPEC 3.3): 오후 3시 전 출근 확인, 이후 퇴근 정리. 배분은 구간 종류(segments[].kind)별 %
EVENING_FROM_HOUR = 15
MODE_SPLITS = {
    "morning": {"quiz": 50, "listen": 40, "summary": 10},
    "evening": {"listen": 70, "quiz": 20, "summary": 10},
}
SPLIT_TOLERANCE = 10  # 배분 허용 오차(%포인트, task11). 짧은 이동은 1분까지 봐준다
MODE_NAMES = {"morning": "출근 확인", "evening": "퇴근 정리"}

# 계획 만드는 중(1-5) SSE 문구. 실제 결과로 채운다(SPEC 4.1).
VOICE_COPY = {
    "steps": {
        "wrong_found": lambda n: f"아직 못 맞힌 개념 {n}개를 찾았어요",
        "wrong_none": "다시 볼 오답이 없어요",
        "wrong_none_detail": "교재 단원부터 시작해요",
        "easy_found": lambda n: f"이미 맞힌 쉬운 개념 {n}개를 골랐어요",
        "easy_none": "아직 맞힌 개념이 없어요",
        "easy_none_detail": "쉬운 내용 하나만 가볍게 들어요",
        "pages_found": lambda n: f"교재에서 관련 페이지 {n}쪽을 찾았어요",
        "pages_none": "교재에서 관련 페이지를 찾지 못했어요",
        "pages_none_detail": f"{NOT_IN_BOOK}으로 표시해요",
        "quiz_placed": lambda n: f"퀴즈 {n}문제를 넣었어요",
        "quiz_none": "퀴즈는 넣지 않았어요",
        "listen_placed": lambda n: f"듣기 구간 {n}개를 배치했어요",
        "card_used": "최근 정리 카드로 대신했어요",
        "card_used_detail": "계획을 만들지 못했어요",
        "card_placed": lambda n: f"정리 카드 {n}가지를 듣기로 넣었어요",
        "audio_ready": "첫 구간 음성을 준비했어요",
        "audio_ready_detail": lambda name: f"{name} 목소리",
        "audio_failed": "첫 구간 음성을 만들지 못했어요",
        "audio_failed_detail": "기기 음성으로 읽어요",
        "more": " 외",
    },
    "errors": {
        "no_materials": "교재가 아직 없어요. 교재 PDF를 먼저 올려 주세요",
        "generation_failed": "계획을 만들지 못했어요. 다시 만들어 주세요",
    },
    "one_more_title": "딱 한 문제만?",
    "card_title": "최근 정리 카드 다시 듣기",
    "card_reason": "계획을 만들지 못해 최근 정리 카드를 다시 들어요",
}

# 설정 기본값과 고를 수 있는 값(SPEC 9 /settings, 8.3)
PLAYBACK_RATES = [0.85, 1.0, 1.2, 1.5]
DEFAULT_STUDY_DAYS = [1, 2, 3, 4, 5]  # 1=월 … 7=일
DEFAULT_EVENING_REMINDER = "18:30"

# 피곤 모드(FR-008, SPEC 3.4)
TIRED_PERCENT = 30  # 이동 분의 약 30%만
TIRED_CONCEPTS = 3  # 이미 맞힌 쉬운 개념 3개
TIRED_RATE = 0.85  # 재생 0.85배
TIRED_CHARS_RATIO = 0.85  # 긴 쉼: 같은 분에 글자를 덜 넣는다
TIRED_SUGGEST_HOUR = 22  # 밤 10시 이후면 피곤 모드를 먼저 권한다
TIRED_SUGGEST_STOPS = 2  # 이틀 연속 중간에 그만두면 권한다

# 연속 기록(FR-010, SPEC 3.5)
STREAK_LISTEN_MINUTES = 5  # 듣기 5분 이상이면 그날 공부한 것으로
STREAK_FREEZES = 2  # 보호권: 매달 1일에 2개(이월 없음)

# 이동·알림(FR-009·011, SPEC 5.1·5.5)
ALERT_STOPS = 2  # 내릴 곳 2정거장 전에 알림
MINUTES_PER_STOP = 2  # 정류장 수를 모를 때 한 정거장 = 약 2분
BUS_FAIL_LIMIT = 3  # 버스 위치 호출이 3번 연속 실패하면 시간 기준으로
REPLAN_GAP_MINUTES = 3  # 예상과 이만큼 벌어지면 남은 구간을 다시 맞춘다
PACE_MIN_STOPS = 3  # 이만큼 지나면 오늘 실제 속도로 남은 시간을 잰다(DEC-098)
FIND_BUS_MINUTES = 10  # 탈 때 버스를 못 찾으면 이 시간 동안 다시 찾는다
LEARN_RIDES = 5  # 노선 시간은 최근 이만큼 탄 기록의 평균으로
NOTION_VERSION = "2026-03-11"  # 노션 API 버전(DEC-099)
NOTION_CHUNK_CHARS = 1200  # 노션 글을 이만큼씩 한 쪽으로 묶는다
NOTION_MAX_BLOCKS = 10000  # 한 번에 읽는 블록 상한(하위 페이지 포함)
TRANSFER_WAIT_MINUTES = 5  # 환승 대기 기본값
TIME_ONLY_MINUTES = [20, 40, 60, 90]  # 노선 없이 시간만

PUSH_COPY = {
    "alight_title": "곧 내려요",
    "alight_body": lambda stop, n: f"{stop}까지 {n}정거장 남았어요",
    "transfer_body": lambda stop, n, bus: f"{stop}까지 {n}정거장 남았어요. 내려서 {bus}번으로 갈아타요",
    "reminder_title": "오늘 공부가 아직이에요",
    "reminder_body": lambda n: f"퇴근길 10분이면 D+{n}가 돼요",
}

# 노선 미션(FR-015, SPEC 8.1). 미션은 계획에서 규칙으로 만든다(DEC-092)
MISSION_COPY = {
    "quiz_all": lambda n: f"퀴즈 {n}문제 풀기",
    "quiz_right": lambda n, k: f"퀴즈 {n}문제 중 {k}개 맞히기",
    "wrong_again": lambda n: f"어제 오답 {n}개 다시 풀기",
    "listen_all": "듣기 구간 끝까지 듣기",
    "easy_listen": lambda n: f"쉬운 개념 {n}개 듣기",
    "wait_summary": "기다리는 동안 요약 듣기",
    "save_card": "내리기 전 정리 카드 저장",
}
MISSION_RIGHT_PERCENT = 70

# 버스 위치(FR-011): 국토교통부 TAGO 버스위치정보·도착정보·노선정보(DEC-090). 도시 코드는 TAGO 도시코드 목록 기준
BUS_CITIES = [
    {"city_code": 23, "name": "인천"},
    {"city_code": 31050, "name": "부천"},
    {"city_code": 31020, "name": "성남"},
]
ROUTE_DIRECTIONS = ["work", "home", "other"]  # 출근 / 퇴근 / 다른 노선
