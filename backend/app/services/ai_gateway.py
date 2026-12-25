"""OpenAI-compatible calls with server-only credentials, usage and shared-key quota."""
import json
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
from sqlalchemy import func, select, text

from ..config import settings
from ..errors import fail
from ..models.search_move import AiUsageLog

_scope = ContextVar("ai_request_scope", default=None)


@contextmanager
def metered(db, household_id, feature):
    state = {"db": db, "household_id": household_id, "feature": feature, "logs": []}
    token = _scope.set(state)
    try:
        yield state
    finally:
        _scope.reset(token)


def endpoint_valid(base_url, has_key):
    url = urlparse(base_url)
    return bool(url.hostname and not (url.username or url.password or url.query or url.fragment)
                and ((url.scheme == "https" and has_key) or
                     (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"})))


def text_available():
    return bool(settings.llm_provider != "disabled" and settings.llm_model
                and endpoint_valid(settings.llm_base_url, bool(settings.llm_api_key)))


def reserve(state, model, provider):
    db = state["db"]
    # Serialize reservations across households, since they share the backend API key.
    db.execute(text("SELECT pg_advisory_xact_lock(718246901)"))
    day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    calls = db.scalar(select(func.count()).select_from(AiUsageLog).where(
        AiUsageLog.created_at >= day, AiUsageLog.provider.in_(["deepseek", "openai-compatible"]))) or 0
    if calls >= settings.ai_daily_call_limit:
        fail(429, "RATE_LIMITED", "今天的云端 AI 调用额度已用完，可以继续手动登记和核验")
    log = AiUsageLog(household_id=state["household_id"], feature=state["feature"],
                     provider=provider, model=model, status="pending")
    db.add(log); db.flush()
    state["logs"].append(log.id)
    db.commit()
    return log


def mark_failed(state, code="invalid_response"):
    if not state or not state["logs"]:
        return
    db = state["db"]
    log = db.get(AiUsageLog, state["logs"][-1])
    log.status, log.error = "failed", code
    db.commit()


def call_json(messages, *, vision=False, max_tokens=None):
    state = _scope.get()
    if state is None:
        raise RuntimeError("Cloud AI calls must run in a metered request")
    base = settings.vision_base_url if vision else settings.llm_base_url
    key = settings.vision_api_key if vision else settings.llm_api_key
    model = settings.vision_model if vision else settings.llm_model
    if not model or not endpoint_valid(base, bool(key)):
        fail(503, "AI_UNAVAILABLE", "AI 服务尚未配置，可继续使用手动功能")
    provider = "deepseek" if urlparse(base).hostname == "api.deepseek.com" else "openai-compatible"
    log = reserve(state, model, provider)
    started = time.monotonic()
    body = {"model": model, "messages": messages,
            "max_tokens": min(max_tokens or settings.ai_max_output_tokens, settings.ai_max_output_tokens),
            "response_format": {"type": "json_object"}}
    if provider == "deepseek":
        body["thinking"] = {"type": "disabled"}
    headers = {"Authorization": "Bearer " + key.get_secret_value()} if key else {}
    try:
        with httpx.Client(timeout=45, follow_redirects=False) as client:
            response = client.post(base.rstrip("/") + "/chat/completions", headers=headers, json=body)
            response.raise_for_status()
            result = response.json()
        usage = result.get("usage") or {}
        incoming = max(0, int(usage.get("prompt_tokens", 0)))
        outgoing = max(0, int(usage.get("completion_tokens", 0)))
        cached = min(incoming, max(0, int(usage.get("prompt_cache_hit_tokens", 0))))
        input_price = settings.vision_input_price if vision else settings.llm_input_price
        output_price = settings.vision_output_price if vision else settings.llm_output_price
        cache_price = settings.llm_cache_input_price if provider == "deepseek" else None
        known = input_price is not None and output_price is not None and "prompt_tokens" in usage and "completion_tokens" in usage
        log.request_tokens, log.response_tokens, log.total_tokens = incoming, outgoing, incoming + outgoing
        log.estimated_cost = ((incoming - cached) * input_price + cached * (cache_price if cache_price is not None else input_price)
                              + outgoing * output_price) / 1000000 if known else 0
        log.status = "success" if known else "unpriced"
        log.latency_ms = int((time.monotonic() - started) * 1000)
        state["db"].commit()
        content = result["choices"][0]["message"]["content"].strip()
        if content.startswith("```") and content.endswith("```"):
            content = content.split("\n", 1)[1].rsplit("```", 1)[0]
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("Expected JSON object")
        return parsed, {"request_tokens": incoming, "response_tokens": outgoing, "total_tokens": incoming + outgoing,
            "estimated_cost": float(log.estimated_cost), "status": log.status, "latency_ms": log.latency_ms}
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        mark_failed(state, "provider_or_response_error")
        fail(503, "AI_UNAVAILABLE", "AI 调用未完成，请稍后重试或使用手动功能；失败请求可能已产生费用")
