import json
import httpx
import pytest
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import select
from app.config import settings
from app.constants import DEMO_HOUSEHOLD_ID
from app.models.search_move import AiUsageLog
from app.services import ai_gateway


def setup_provider(monkeypatch, handler):
    monkeypatch.setattr(settings, "llm_provider", "deepseek")
    monkeypatch.setattr(settings, "llm_base_url", "https://api.deepseek.com")
    monkeypatch.setattr(settings, "llm_model", "deepseek-flash")
    monkeypatch.setattr(settings, "llm_api_key", SecretStr("test-key-not-a-real-credential"))
    monkeypatch.setattr(settings, "llm_input_price", 2)
    monkeypatch.setattr(settings, "llm_output_price", 8)
    monkeypatch.setattr(settings, "llm_cache_input_price", .04)
    original = httpx.Client
    monkeypatch.setattr(ai_gateway.httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(handler), **kw))


def test_meter_records_actual_usage_cache_and_disables_thinking(db, monkeypatch):
    seen = []
    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"name":"水杯"}'}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 30, "prompt_cache_hit_tokens": 20}})
    setup_provider(monkeypatch, handler)
    with ai_gateway.metered(db, DEMO_HOUSEHOLD_ID, "search_parse"):
        parsed, usage = ai_gateway.call_json([{"role": "user", "content": "喝水用的"}])
    assert parsed["name"] == "水杯" and usage["total_tokens"] == 150
    assert abs(usage["estimated_cost"] - .0004408) < .000001
    assert seen[0]["thinking"] == {"type": "disabled"}
    assert "tools" not in seen[0]
    row = db.scalar(select(AiUsageLog))
    assert row.provider == "deepseek" and row.request_tokens == 120 and row.response_tokens == 30


def test_shared_key_quota_prevents_second_provider_call(db, monkeypatch):
    calls = []
    setup_provider(monkeypatch, lambda request: calls.append(request) or httpx.Response(200, json={
        "choices": [{"message": {"content": "{}"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}))
    monkeypatch.setattr(settings, "ai_daily_call_limit", 1)
    with ai_gateway.metered(db, DEMO_HOUSEHOLD_ID, "test"):
        ai_gateway.call_json([{"role": "user", "content": "测试"}])
        with pytest.raises(HTTPException) as error:
            ai_gateway.call_json([{"role": "user", "content": "超限"}])
    assert error.value.status_code == 429 and len(calls) == 1


def test_invalid_json_keeps_usage_and_marks_failure(db, monkeypatch):
    setup_provider(monkeypatch, lambda request: httpx.Response(200, json={
        "choices": [{"message": {"content": "not-json"}}], "usage": {"prompt_tokens": 50, "completion_tokens": 10}}))
    with ai_gateway.metered(db, DEMO_HOUSEHOLD_ID, "test"):
        with pytest.raises(HTTPException):
            ai_gateway.call_json([{"role": "user", "content": "测试"}])
    row = db.scalar(select(AiUsageLog))
    assert row.total_tokens == 60 and row.status == "failed" and float(row.estimated_cost) > 0
