import json
import logging
import os
import re
import secrets
import threading
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from dotenv import load_dotenv

load_dotenv()  # db.DB_PATH가 .env 값을 읽도록 먼저 불러온다

from fastapi import FastAPI, Query, Request, Response, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse  # noqa: E402
from pydantic import BaseModel, Field, StrictInt, StrictStr  # noqa: E402

from app import (  # noqa: E402
    bus_api,
    clock,
    db,
    materials,
    missions,
    notion,
    plans,
    prefetch,
    push,
    quiz,
    review,
    routes,
    scheduler,
    stats,
    summary,
    trip,
    tts,
)
from app import settings as user_settings  # noqa: E402
from app.constants import BUS_CITIES, MODE_NAMES, PLAYBACK_RATES, ROUTE_DIRECTIONS, TIME_ONLY_MINUTES, VOICES  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    # bge-m3는 처음 쓸 때 수 초가 걸린다. 첫 계획 요청이 기다리지 않게 서버 시작 때 불러 둔다(PRD 9.4 G24).
    # OpenAI 임베딩(EMBED_PROVIDER=openai, DEC-097)은 미리 불러 둘 모델이 없다.
    if materials.provider() == "local":
        materials.embed(["warm up"])
    # 앱이 꺼져 있어도 하차·저녁 알림이 가도록 1분마다 확인한다(SPEC 5.1, 3.5)
    if os.getenv("SCHEDULER", "on") != "off":
        scheduler.start([USER_ID])
    yield
    scheduler.stop()


app = FastAPI(lifespan=lifespan)

USER_ID = 1  # 지금은 사용자 1명(FR-016 전까지)
PUBLIC_PATHS = {"/auth/login"}


def bearer_token(request: Request) -> str:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    return token if scheme == "Bearer" else ""


def unauthorized(text: str) -> JSONResponse:
    return JSONResponse({"detail": text}, status_code=401)


@app.middleware("http")
async def require_login(request: Request, call_next):
    # /auth/login 외 모든 경로는 토큰이 필요하다(SPEC 2.1, 9).
    if request.url.path not in PUBLIC_PATHS:
        token = bearer_token(request)
        with db.connect() as conn:
            found = token and conn.execute("SELECT 1 FROM sessions WHERE token = ?", (token,)).fetchone()
        if not found:
            return unauthorized("로그인이 필요해요")
    return await call_next(request)


# 프론트(Vercel)와 백엔드(Railway) 도메인이 달라 프론트 도메인만 허용한다. 토큰 방식이라 쿠키는 쓰지 않는다.
# 로그인 검사보다 나중에 붙여 바깥에서 돌게 한다: 사전 요청(OPTIONS)은 토큰 없이 통과하고 401에도 CORS 헤더가 붙는다.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)


class LoginIn(BaseModel):
    password: str


@app.post("/auth/login")
def login(body: LoginIn):
    expected = os.getenv("APP_PASSWORD", "")
    if not expected or not secrets.compare_digest(body.password.encode(), expected.encode()):
        return unauthorized("비밀번호가 맞지 않아요")
    token = secrets.token_urlsafe(32)
    with db.connect() as conn:
        conn.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, USER_ID))
    return {"token": token}


@app.post("/auth/logout", status_code=204)
def logout(request: Request):
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (bearer_token(request),))
    return Response(status_code=204)


@app.post("/materials")
def upload_material(file: UploadFile, overwrite: bool = False):
    file_name = file.filename
    with db.connect() as conn:
        found = conn.execute(
            "SELECT id FROM materials WHERE user_id = ? AND file_name = ?", (USER_ID, file_name)
        ).fetchone()
    if found and not overwrite:
        # 같은 파일명이면 같은 파일. 앱이 덮어쓸지 묻는다(SPEC 2.2).
        return JSONResponse({"material_id": found[0], "file_name": file_name}, status_code=409)
    materials.start(USER_ID, file_name)  # 진행 조회(GET /materials/progress)용, task20
    try:
        pages_total, units, pages = materials.read_pages(file.file.read(), file_name)
    except ValueError:
        materials.finish(USER_ID, "failed")
        return JSONResponse({"detail": "PDF 파일을 열 수 없어요"}, status_code=400)
    return _store_material(file_name, pages_total, units, pages, found)


def _store_material(file_name: str, pages_total: int, units: list[str], pages: list, found) -> dict:
    """교재 한 개를 저장한다. 새 청크를 다 저장한 뒤 옛 것을 지운다. 중간에 실패하면 기록은 되돌아가고 옛 교재가 남는다."""
    try:
        with db.connect() as conn:
            if found:
                conn.execute("DELETE FROM materials WHERE id = ?", (found[0],))
            material_id = conn.execute(
                "INSERT INTO materials (user_id, file_name, pages_total, units) VALUES (?, ?, ?, ?)",
                (USER_ID, file_name, pages_total, json.dumps(units, ensure_ascii=False)),
            ).lastrowid
            materials.add(USER_ID, material_id, file_name, pages)
            if found:
                materials.remove(found[0])
    except Exception:
        materials.finish(USER_ID, "failed")
        raise
    materials.finish(USER_ID, "done")
    saved = {no for no, _, _ in pages}
    return {
        "material_id": material_id,
        "file_name": file_name,
        "pages_total": pages_total,
        "pages_saved": len(saved),
        "pages_skipped": [no for no in range(1, pages_total + 1) if no not in saved],
    }


class NotionIn(BaseModel):
    link: str = Field(min_length=1, max_length=4000)  # 한글 제목이 든 주소는 아주 길다


def _spawn(work) -> None:
    """오래 걸리는 일을 뒤에서 돌린다(테스트는 바로 돌리도록 바꿔 끼운다)."""
    threading.Thread(target=work, daemon=True).start()


@app.post("/materials/notion", status_code=202)
def import_notion(body: NotionIn):
    """노션 페이지를 교재로 가져온다(DEC-099). 하위 페이지까지 읽느라 몇 분 걸릴 수 있어 뒤에서 돌리고 바로 답한다.
    진행과 결과는 GET /materials/progress(state, blocks, pages_done, error, pages_saved, truncated)로 본다.
    같은 제목의 교재가 있으면 새 내용으로 바꾼다(다시 가져오기)."""
    if materials.busy(USER_ID):
        return JSONResponse({"detail": "busy"}, status_code=409)
    try:
        _, title = notion.page_title(body.link)  # 열쇠·주소·권한 문제는 바로 알려 준다
    except notion.NotionError as e:
        return JSONResponse({"detail": e.code}, status_code=502 if e.code.startswith("failed") else 400)
    materials.start(USER_ID, title, "notion")

    def work():
        try:
            _, units, pages, truncated = notion.read_page(body.link, lambda n: materials.reading(USER_ID, n))
            if not pages:
                return materials.finish(USER_ID, "failed", error="empty")
            with db.connect() as conn:
                found = conn.execute(
                    "SELECT id FROM materials WHERE user_id = ? AND file_name = ?", (USER_ID, title)
                ).fetchone()
            out = _store_material(title, len(pages), units, pages, found)
            materials.finish(USER_ID, "done", pages_saved=out["pages_saved"], truncated=truncated)
        except notion.NotionError as e:
            materials.finish(USER_ID, "failed", error=e.code)
        except Exception as e:  # 저장(임베딩) 실패도 까닭을 화면에 보여 준다
            logging.getLogger(__name__).exception("노션 교재 저장 실패")
            materials.finish(USER_ID, "failed", error=f"failed:save:{type(e).__name__}")

    _spawn(work)
    return {"started": True, "file_name": title}


@app.get("/materials")
def list_materials():
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, file_name, pages_total, units FROM materials WHERE user_id = ? ORDER BY id", (USER_ID,)
        ).fetchall()
    return [
        {"material_id": id_, "file_name": name, "pages_total": total, "units": json.loads(units)}
        for id_, name, total, units in rows
    ]


@app.get("/materials/progress")
def material_progress():
    # 올리는 중 진행: {state, file_name, pages_done, pages_total}, 올리는 중이 아니면 {state: "idle"} (task20, DEC-085)
    return materials.progress(USER_ID)


@app.get("/materials/search")
def search_materials(q: str, k: int = Query(3, ge=1)):
    return materials.search(USER_ID, q, k)


@app.delete("/materials/{material_id}", status_code=204)
def delete_material(material_id: int):
    with db.connect() as conn:
        deleted = conn.execute(
            "DELETE FROM materials WHERE id = ? AND user_id = ?", (material_id, USER_ID)
        ).rowcount
        if deleted:
            materials.remove(material_id)  # 청크·임베딩도 함께. 실패하면 기록 삭제도 되돌린다
    if not deleted:
        return JSONResponse({"detail": "교재를 찾지 못했어요"}, status_code=404)
    return Response(status_code=204)


class PlanIn(BaseModel):
    minutes: int = Field(gt=0)
    condition: Literal["fresh", "normal", "tired"]
    topic: str | None = None
    route_id: int | None = None


@app.post("/plans")
async def create_plan(body: PlanIn, request: Request):
    # SSE: 단계 이벤트 {step, text, detail} → 마지막 {plan_id} 또는 {error, text}(SPEC 4.1, 9)
    # 같은 조건으로 미리 만든 계획이 30분 안에 있으면 그것을 쓴다(SPEC 4.1, DEC-020)
    events = prefetch.plan_events(USER_ID, body.model_dump(), request.is_disconnected)
    return StreamingResponse(events, media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


class PrefetchIn(BaseModel):
    route_id: int | None = None  # 노선(task13) 전에는 없어도 된다(DEC-020)
    condition: Literal["fresh", "normal", "tired"] = "normal"


@app.post("/plans/prefetch")
def prefetch_plan(body: PrefetchIn):
    # 홈 진입 때 뒤에서 미리 만들기 → {plan_id, ready}(SPEC 4.1, 9)
    return prefetch.start(USER_ID, body.route_id, body.condition)


@app.get("/plans/prefetch")  # /plans/{plan_id}보다 먼저 둬야 한다
def prefetch_status(condition: Literal["fresh", "normal", "tired"] = "normal", route_id: int | None = None):
    # 홈 표시용 재조회: 미리 만드는 중·준비됨. 새로 만들지 않는다(DEC-083)
    return prefetch.status(USER_ID, route_id, condition)


@app.get("/plans/{plan_id}")
def get_plan(plan_id: int):
    with db.connect() as conn:
        row = conn.execute(
            "SELECT plan, llm_provider, generated_sec, summary FROM plans WHERE id = ? AND user_id = ?",
            (plan_id, USER_ID),
        ).fetchone()
    if not row:
        return JSONResponse({"detail": "계획을 찾지 못했어요"}, status_code=404)
    plan, provider, generated_sec, summary = row
    if not summary:
        plans.start_filling(USER_ID, plan_id)  # 나머지 구간 글·mp3는 듣는 동안 뒤에서 만든다(SPEC 4.1)
    out = {"plan_id": plan_id, **json.loads(plan), "llm_provider": provider, "generated_sec": generated_sec}
    for i, ids in quiz.quiz_groups(out["segments"], len(out["quiz"])).items():
        out["segments"][i]["quiz_ids"] = ids  # 이 퀴즈 구간에서 낼 문제(DEC-064)
    out["unanswered"] = quiz.unanswered(USER_ID, plan_id, len(out["quiz"]))  # 건너뛰었거나 아직 안 푼 문제(DEC-101)
    if summary:
        out["summary"] = json.loads(summary)
    return out


AUDIO_ID = re.compile(r"[0-9a-f]{32}")  # tts.save가 만드는 이름(uuid4 hex)


@app.get("/audio/{audio_id}")
def get_audio(audio_id: str):
    # <audio src>는 인증 헤더를 못 보내 앱이 fetch → Blob URL로 재생한다(SPEC 5.4)
    path = tts.AUDIO_PATH / f"{audio_id}.mp3"
    if not AUDIO_ID.fullmatch(audio_id) or not path.is_file():
        return JSONResponse({"detail": "음성 파일을 찾지 못했어요"}, status_code=404)
    # 로그아웃 뒤 브라우저 캐시로 재생되지 않게 저장하지 않는다
    return FileResponse(path, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


@app.get("/voices")
def list_voices():
    # 미리 듣기 mp3는 목소리별로 한 번 만들어 재사용한다. 만들지 못하면 sample_url은 null(SPEC 9, G7)
    ids = tts.samples()
    return [{**v, "sample_url": ids[v["id"]] and f"/audio/{ids[v['id']]}"} for v in VOICES]


class SettingsIn(BaseModel):
    # 보낸 칸만 바꾼다(화면마다 자기 칸만 보낸다)
    voice_id: Literal[tuple(v["id"] for v in VOICES)] | None = None  # type: ignore[valid-type]
    quiz_mode_default: Literal["ear", "eye"] | None = None
    alert_method: Literal["sound", "vibrate", "both"] | None = None
    playback_rate: Literal[tuple(PLAYBACK_RATES)] | None = None  # type: ignore[valid-type]
    study_days: list[Annotated[int, Field(ge=1, le=7)]] | None = None  # 1=월 … 7=일
    holidays_off: bool | None = None
    evening_reminder: Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")] | None = None  # "18:30", 끄려면 null


@app.get("/settings")
def get_settings():
    return user_settings.get(USER_ID)


@app.put("/settings")
def put_settings(body: SettingsIn):
    # evening_reminder는 null(끔)도 값이라 보낸 칸(model_fields_set)으로 가린다
    changes = {k: v for k, v in body.model_dump().items() if k in body.model_fields_set and (v is not None or k == "evening_reminder")}
    return user_settings.put(USER_ID, changes)


class AnswerIn(BaseModel):
    quiz_id: int
    mode: Literal["ear", "eye"]
    answer: StrictStr | StrictInt | None  # 귀 'O'/'X'(2지선다 1번 = O), 눈 보기 번호 0~3, null = 건너뜀(SPEC 6.1, 6.3)
    input: Literal["lock_screen", "earbud", "tap", "shortcut", "voice"]


@app.post("/plans/{plan_id}/answers")
def post_answer(plan_id: int, body: AnswerIn):
    with db.connect() as conn:
        row = conn.execute("SELECT plan FROM plans WHERE id = ? AND user_id = ?", (plan_id, USER_ID)).fetchone()
    items = json.loads(row[0])["quiz"] if row else []
    if not 0 <= body.quiz_id < len(items):
        return JSONResponse({"detail": "문제를 찾지 못했어요"}, status_code=404)
    if not quiz.valid_answer(body.mode, body.answer):
        return JSONResponse({"detail": "답 형식이 맞지 않아요"}, status_code=422)
    return quiz.record(USER_ID, plan_id, body.quiz_id, items[body.quiz_id], body.mode, body.answer, body.input)


class FinishIn(BaseModel):
    # 끝낼 때 있던 구간 번호(그 앞 구간까지 끝냄). 없으면 마지막 구간까지 끝냈다
    segment_index: StrictInt | None = Field(None, ge=0)
    # 그 구간에서 들은 초(DEC-076). segment_index가 없으면 쓰지 않는다
    played_sec: StrictInt = Field(0, ge=0)


@app.post("/plans/{plan_id}/finish")
def finish_plan(plan_id: int, body: FinishIn):
    # 진행 저장 + 정리 카드 생성, 응답은 정리 카드(SPEC 7, 9)
    try:
        card = summary.finish(USER_ID, plan_id, body.segment_index, body.played_sec)
    except ValueError:
        return JSONResponse({"detail": "구간 번호가 맞지 않아요"}, status_code=422)
    if card is None:
        return JSONResponse({"detail": "계획을 찾지 못했어요"}, status_code=404)
    return card


@app.get("/wrong-concepts")
def wrong_concepts():
    # 아직 못 맞힌 개념, 최근 틀린 순(SPEC 8.2). 두 번 연속 맞히면(correct_streak 2) 빠진다
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, concept, source_pages, wrong_at, correct_streak FROM wrong_concepts "
            "WHERE user_id = ? AND correct_streak < 2 ORDER BY wrong_at DESC, id DESC",
            (USER_ID,),
        ).fetchall()
    return [
        {
            "id": id_,
            "concept": concept,
            "source_pages": json.loads(pages),
            "wrong_at": wrong_at.replace(" ", "T") + "Z",  # SQLite CURRENT_TIMESTAMP는 UTC
            "correct_streak": streak,
        }
        for id_, concept, pages, wrong_at, streak in rows
    ]


@app.get("/wrong-concepts/review")  # /wrong-concepts/{concept_id}보다 먼저 둔다
def wrong_review():
    # 한 번에 다시 풀기: {count, minutes, items: [{id, concept, item}]}(SPEC 8.2, DEC-094)
    return review.all_items(USER_ID)


@app.get("/wrong-concepts/{concept_id}")
def wrong_detail(concept_id: int):
    # 개념 시트: 해설·내가 틀린 문제·교재 쪽(SPEC 8.2, DEC-094)
    out = review.detail(USER_ID, concept_id)
    if out is None:
        return JSONResponse({"detail": "개념을 찾지 못했어요"}, status_code=404)
    return out


class RetryIn(BaseModel):
    mode: Literal["ear", "eye"]
    answer: StrictStr | StrictInt | None
    input: Literal["lock_screen", "earbud", "tap", "shortcut", "voice"] = "tap"


@app.post("/wrong-concepts/{concept_id}/answers")
def wrong_retry(concept_id: int, body: RetryIn):
    # 지금 다시 풀기: 맞히면 연속 맞힘 +1(SPEC 8.2)
    if not quiz.valid_answer(body.mode, body.answer):
        return JSONResponse({"detail": "답 형식이 맞지 않아요"}, status_code=422)
    out = review.retry(USER_ID, concept_id, body.mode, body.answer, body.input)
    if out is None:
        return JSONResponse({"detail": "다시 풀 문제를 찾지 못했어요"}, status_code=404)
    return out


@app.get("/stats")
def get_stats():
    # 날짜별 공부, 연속 기록, 이번 주, 최근 공부, 오늘 미션(SPEC 9)
    now = clock.now()
    mode = plans._mode(now)
    return {**stats.stats(USER_ID), "missions": missions.today(USER_ID), "mode": mode, "mode_name": MODE_NAMES[mode], "now": now.strftime("%H:%M")}


class StopIn(BaseModel):
    name: Annotated[str, Field(min_length=1)]
    minutes_from_prev: int = Field(0, ge=0)
    transfer: bool | None = None
    # 아래는 SPEC 2.3 "공공 API용 노선 ID·정류장 ID"를 담는 칸(DEC-089). 타는 정류장에 bus_no·city_code·route_id를 둔다
    bus_no: str | None = None
    city_code: int | None = None
    route_id: str | None = None
    stop_id: str | None = None
    stop_ord: int | None = None
    stops_from_prev: int | None = Field(None, ge=1)
    wait_minutes: int | None = Field(None, ge=0)


class RouteIn(BaseModel):
    name: Annotated[str, Field(min_length=1)]
    type: Literal["bus", "subway"] = "bus"
    direction: Literal[tuple(ROUTE_DIRECTIONS)] = "other"  # type: ignore[valid-type]
    stops: Annotated[list[StopIn], Field(min_length=2)]


def _route_body(body: RouteIn) -> dict:
    return {**body.model_dump(exclude={"stops"}), "stops": [s.model_dump(exclude_none=True) for s in body.stops]}


@app.post("/routes")
def create_route(body: RouteIn):
    return routes.create(USER_ID, _route_body(body))


@app.get("/routes")
def list_routes():
    # 내 노선. 지금 시각에 맞는 노선에 default, 노선 없이 시간만 고를 분도 함께(SPEC 3.2)
    return {"routes": routes.list_routes(USER_ID, clock.now()), "time_only": TIME_ONLY_MINUTES}


@app.put("/routes/{route_id}")
def update_route(route_id: int, body: RouteIn):
    out = routes.update(USER_ID, route_id, _route_body(body))
    if out is None:
        return JSONResponse({"detail": "노선을 찾지 못했어요"}, status_code=404)
    return out


@app.delete("/routes/{route_id}", status_code=204)
def delete_route(route_id: int):
    if not routes.delete(USER_ID, route_id):
        return JSONResponse({"detail": "노선을 찾지 못했어요"}, status_code=404)
    return Response(status_code=204)


BUS_ERROR = "버스 정보를 받지 못했어요. 정류장 이름을 직접 적어 주세요"


@app.get("/bus/search")
def bus_search(q: str, city_code: int | None = None):
    # 버스 번호 검색(노선 추가용). 공공 API가 안 되면 502 → 앱은 직접 입력으로
    try:
        return {"routes": bus_api.search_routes(q, city_code), "cities": BUS_CITIES}
    except bus_api.BusApiError:
        return JSONResponse({"detail": BUS_ERROR}, status_code=502)


@app.get("/bus/{route_id}/stops")
def bus_stops(route_id: str, city_code: int):
    try:
        return bus_api.route_stops(city_code, route_id)
    except bus_api.BusApiError:
        return JSONResponse({"detail": BUS_ERROR}, status_code=502)


class PushKeys(BaseModel):
    p256dh: str
    auth: str


class PushIn(BaseModel):
    endpoint: Annotated[str, Field(pattern=r"^https://")]
    keys: PushKeys


@app.get("/push/key")
def push_key():
    # 앱이 구독할 때 쓰는 서버 공개 키. 없으면 푸시를 쓰지 않는다(DEC-091)
    return {"public_key": push.public_key() if push.enabled() else None}


@app.post("/push/subscribe", status_code=204)
def push_subscribe(body: PushIn):
    push.subscribe(USER_ID, body.endpoint, body.keys.model_dump())
    return Response(status_code=204)


NO_TRIP = "계획을 찾지 못했어요"


class BoardIn(BaseModel):
    route_no: str | None = None  # 탄 버스 번호(확인용)
    stop_id: str | None = None  # 탄 정류장(확인용). 실제 값은 저장한 노선에서 읽는다
    leg: StrictInt | None = Field(None, ge=0)  # 몇 번째 버스인지. 두 번 눌러도 한 번만 넘어가게
    segment_index: StrictInt | None = Field(None, ge=0)  # 지금 듣는 구간(환승 재계획용)


@app.post("/plans/{plan_id}/board")
def board_plan(plan_id: int, body: BoardIn | None = None):
    # "탔어요" → 탄 버스 찾기, 후보 번호판 반환(SPEC 5.1, 9)
    body = body or BoardIn()
    out = trip.board(USER_ID, plan_id, body.leg, body.segment_index)
    if out is None:
        return JSONResponse({"detail": NO_TRIP}, status_code=404)
    if "error" in out:
        return JSONResponse({"detail": "버스 구간 번호가 맞지 않아요"}, status_code=422)
    return out


class ConfirmIn(BaseModel):
    plate_no: str | None  # 후보에 없거나 null이면 시간 기준으로


@app.post("/plans/{plan_id}/board/confirm")
def confirm_board(plan_id: int, body: ConfirmIn):
    out = trip.confirm(USER_ID, plan_id, body.plate_no)
    if out is None:
        return JSONResponse({"detail": NO_TRIP}, status_code=404)
    return out


@app.get("/plans/{plan_id}/position")
def plan_position(plan_id: int):
    out = trip.position(USER_ID, plan_id)
    if out is None:
        return JSONResponse({"detail": NO_TRIP}, status_code=404)
    return out


class ReplanIn(BaseModel):
    current_stop: str | None = None
    remaining_minutes: int = Field(ge=0)
    segment_index: StrictInt = Field(0, ge=0)  # 지금 듣는 구간. 그 뒤 구간만 다시 맞춘다


@app.post("/plans/{plan_id}/replan")
def replan_plan(plan_id: int, body: ReplanIn):
    out = trip.replan(USER_ID, plan_id, body.remaining_minutes, body.segment_index)
    if out is None:
        return JSONResponse({"detail": NO_TRIP}, status_code=404)
    return out


@app.get("/plans/{plan_id}/missions")
def plan_missions(plan_id: int):
    out = missions.of_plan(USER_ID, plan_id)
    if out is None:
        return JSONResponse({"detail": NO_TRIP}, status_code=404)
    return out
