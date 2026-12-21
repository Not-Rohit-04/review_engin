import json
import logging
from types import SimpleNamespace

import pytest

from src.review_engin.observability import estimate_cost, log_llm_call


def test_estimate_cost_known_model():
    cost = estimate_cost("gemini-3.5-flash-lite", 1_000_000, 1_000_000)
    assert cost == 2.8


def test_estimate_cost_unknown_or_missing_return_none():
    assert estimate_cost("unknown-model", 100, 50) is None
    assert estimate_cost("gemini-3.5-flash-lite", 100, None) is None
    assert estimate_cost("gemini-3.5-flash-lite", None, 50) is None


def test_log_llm_call_emits_valid_json_with_tokens_and_ttft(
    caplog: pytest.LogCaptureFixture,
):
    usage = SimpleNamespace(prompt_token_count=500, candidates_token_count=100)

    with caplog.at_level(level=logging.INFO, logger="review_engin.llm"):
        log_llm_call(
            operation="rag_stream",
            model="gemini-3.5-flash-lite",
            status="ok",
            latency_ms=812.345,
            ttft_ms=215.678,
            usage_metadata=usage,
        )

    assert len(caplog.records) == 1
    assert caplog.records[0].levelno == logging.INFO

    payload = json.loads(caplog.records[0].message)

    assert payload["event"] == "llm_call"
    assert payload["operation"] == "rag_stream"
    assert payload["status"] == "ok"
    assert payload["latency_ms"] == 812.35
    assert payload["ttft_ms"] == 215.68
    assert payload["input_token"] == 500
    assert payload["output_token"] == 100
    assert payload["estimate_cost"] == 0.0004
    assert "error_type" not in payload


def test_log_llm_call_logs_error_level_on_failure(
    caplog: pytest.LogCaptureFixture,
):
    with caplog.at_level(logging.INFO, logger="review_engin.llm"):
        log_llm_call(
            operation="extract_aspects",
            model="gemini-3.5-flash-lite",
            status="error",
            latency_ms=15000.0,
            error_type="TimeoutError",
        )

    assert len(caplog.records) == 1
    assert caplog.records[0].levelno == logging.ERROR

    payload = json.loads(caplog.records[0].message)
    assert payload["status"] == "error"
    assert payload["error_type"] == "TimeoutError"
    assert payload["input_token"] is None
    assert payload["estimate_cost"] is None
