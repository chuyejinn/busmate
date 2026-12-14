"""서버 시각(KST). 모드·연속 기록이 같은 시계를 쓰고, 테스트는 now를 바꿔 시각을 고정한다."""

from datetime import datetime
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")


def now() -> datetime:
    return datetime.now(KST)
