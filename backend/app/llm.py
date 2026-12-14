"""LLM 호출. Claude가 먼저, Claude 호출이 실패하면 OpenAI로 같은 도구·같은 계획 스키마(PRD 9.4 Q8)."""

import json
import logging
import os
from collections.abc import Callable

import anthropic
import openai

from app.constants import CLAUDE_MODEL, OPENAI_FALLBACK_MODEL
from app.tools import TOOLS

log = logging.getLogger(__name__)

MAX_TURNS = 10  # 도구 왕복 상한. 넘으면 실패로 본다
TIMEOUT = 120.0  # 초. 시간 초과도 대체 사유(SPEC 4.3)
MAX_RETRIES = 1  # SDK가 한 번 다시 시도한다(PRD FR-002 "한 번 재시도")

Execute = Callable[[str, dict], dict]


class LLMFailed(Exception):
    """계획을 만들지 못함. 최근 정리 카드로 넘어간다."""


class LLMUnavailable(LLMFailed):
    """크레딧·인증·과부하·한도·시간 초과 등 호출 실패. Claude면 OpenAI로 넘어간다."""


class LLMRefused(LLMFailed):
    """안전 사유 거절. 다른 공급자로 넘어가지 않는다."""


def claude_client():
    # 키가 비어 있으면 SDK가 AnthropicError가 아닌 TypeError를 내서 OpenAI로 넘어가지 못했다. 호출 실패로 본다
    if not (os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")):
        raise LLMUnavailable("claude: no api key")
    return anthropic.Anthropic(max_retries=MAX_RETRIES, timeout=TIMEOUT)


def openai_client():
    return openai.OpenAI(max_retries=MAX_RETRIES, timeout=TIMEOUT)


def _run_tools(calls: list[tuple[str, str, dict]], execute: Execute) -> tuple[list[tuple[str, dict]], bool]:
    """[(id, 이름, 인자)] 실행 → [(id, 결과)], save_plan 성공 여부."""
    results = [(call_id, execute(name, args)) for call_id, name, args in calls]
    return results, any(out.get("saved") for _, out in results)


def run_claude(system: str, prompt: str, execute: Execute) -> None:
    tools = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in TOOLS]
    messages = [{"role": "user", "content": prompt}]
    for _ in range(MAX_TURNS):
        try:
            # 계획 JSON이 길어 스트리밍으로 받는다(HTTP 시간 초과 방지)
            with claude_client().messages.stream(
                model=CLAUDE_MODEL, max_tokens=64000, system=system, tools=tools, messages=messages
            ) as stream:
                resp = stream.get_final_message()
        except anthropic.AnthropicError as e:
            raise LLMUnavailable(f"claude: {e}") from e
        if resp.stop_reason == "refusal":
            raise LLMRefused("claude refusal")
        # thinking 블록이 앞에 오므로 위치로 꺼내지 않고 종류로 고른다
        calls = [(b.id, b.name, b.input) for b in resp.content if b.type == "tool_use"]
        if not calls:
            text = "".join(b.text for b in resp.content if b.type == "text")
            raise LLMFailed(f"claude ended without save_plan: {text[:200]}")
        results, saved = _run_tools(calls, execute)
        if saved:
            return
        messages.append({"role": "assistant", "content": resp.content})
        messages.append({
            "role": "user",
            "content": [
                {"type": "tool_result", "tool_use_id": i, "content": json.dumps(out, ensure_ascii=False), "is_error": "error" in out}
                for i, out in results
            ],
        })
    raise LLMFailed("claude: too many turns")


def run_openai(system: str, prompt: str, execute: Execute) -> None:
    tools = [{"type": "function", "function": t} for t in TOOLS]
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    for _ in range(MAX_TURNS):
        try:
            resp = openai_client().chat.completions.create(model=OPENAI_FALLBACK_MODEL, messages=messages, tools=tools)
        except openai.OpenAIError as e:
            raise LLMUnavailable(f"openai: {e}") from e
        msg = resp.choices[0].message
        if msg.refusal:
            raise LLMRefused("openai refusal")
        if not msg.tool_calls:
            raise LLMFailed(f"openai ended without save_plan: {(msg.content or '')[:200]}")
        calls = []
        for tc in msg.tool_calls:
            try:
                args = json.loads(tc.function.arguments)
            except json.JSONDecodeError:
                args = None
            calls.append((tc.id, tc.function.name, args))
        results, saved = _run_tools(
            [(i, n, a) for i, n, a in calls if a is not None], execute
        )
        results += [(i, {"error": "인자가 올바른 JSON이 아니에요"}) for i, _, a in calls if a is None]
        if saved:
            return
        messages.append(msg.model_dump(exclude_none=True))
        messages += [{"role": "tool", "tool_call_id": i, "content": json.dumps(out, ensure_ascii=False)} for i, out in results]
    raise LLMFailed("openai: too many turns")


def claude_generate(system: str, prompt: str, schema: dict | None):
    """도구 없이 한 번 부른다. schema가 있으면 구조화된 출력(JSON)으로 받아 dict, 없으면 글."""
    # 글쓰기·문제 만들기라 생각을 줄여 30초 안에 들게 한다(PRD 9.4 G24 ⑪)
    output_config = {"effort": "low"}
    if schema:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    try:
        with claude_client().messages.stream(
            model=CLAUDE_MODEL,
            max_tokens=64000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config=output_config,
        ) as stream:
            resp = stream.get_final_message()
    except anthropic.AnthropicError as e:
        raise LLMUnavailable(f"claude: {e}") from e
    if resp.stop_reason == "refusal":
        raise LLMRefused("claude refusal")
    text = "".join(b.text for b in resp.content if b.type == "text")
    return _parse(text, schema, "claude")


def openai_generate(system: str, prompt: str, schema: dict | None):
    extra = {"response_format": {"type": "json_schema", "json_schema": {"name": "result", "schema": schema, "strict": True}}} if schema else {}
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    try:
        resp = openai_client().chat.completions.create(model=OPENAI_FALLBACK_MODEL, messages=messages, **extra)
    except openai.OpenAIError as e:
        raise LLMUnavailable(f"openai: {e}") from e
    msg = resp.choices[0].message
    if msg.refusal:
        raise LLMRefused("openai refusal")
    return _parse(msg.content or "", schema, "openai")


def _parse(text: str, schema: dict | None, provider: str):
    if not schema:
        if not text.strip():
            raise LLMFailed(f"{provider}: empty text")
        return text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise LLMFailed(f"{provider}: invalid json") from e


def _with_fallback(claude_call: Callable, openai_call: Callable) -> tuple:
    """대체 규칙 한 곳(PRD 9.4 Q8): Claude 호출 실패면 OpenAI, refusal 등 다른 실패는 그대로 올린다.
    (결과, 공급자 이름)을 돌려준다."""
    try:
        return claude_call(), "claude"
    except LLMUnavailable as e:
        log.warning("Claude 실패, OpenAI로 대체: %s", e)
    return openai_call(), "openai"


def generate(system: str, prompt: str, schema: dict | None = None) -> tuple:
    """계획 개요 뒤의 단발 호출(첫 구간 스크립트·퀴즈 내용). (결과, 공급자 이름)을 돌려준다."""
    return _with_fallback(
        lambda: claude_generate(system, prompt, schema), lambda: openai_generate(system, prompt, schema)
    )


def run_agent(system: str, prompt: str, execute: Execute) -> str:
    """LLM 호출을 감싸는 하나의 함수. 계획을 저장한 공급자 이름을 돌려준다."""
    _, provider = _with_fallback(lambda: run_claude(system, prompt, execute), lambda: run_openai(system, prompt, execute))
    return provider
