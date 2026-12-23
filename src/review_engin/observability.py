import json
import logging
from typing import Any

logger = logging.getLogger("review_engin.llm")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)

MODEL_PRICING_PER_1M_TOKENS: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-3.8-flash": (0.75, 3.75),
    "gemini-2.5-flash": (0.30, 2.50),
    "gemini-2.5-flash-lite": (0.10, 0.40),
}


def estimate_cost(
    model: str, input_token: int | None, output_token: int | None
) -> float | None:
    rates = MODEL_PRICING_PER_1M_TOKENS.get(model)
    if rates is None or input_token is None or output_token is None:
        return None
    input_rate, output_rate = rates
    cost = (input_token / 1_000_000) * input_rate + (
        output_token / 1_000_000
    ) * output_rate

    return round(cost, 8)


def _as_int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def log_llm_call(
    *,
    operation: str,
    model: str,
    status: str,
    latency_ms: float,
    usage_metadata: Any | None = None,
    ttft_ms: float | None = None,
    error_type: str | None = None,
) -> None:
    input_token = _as_int_or_none(getattr(usage_metadata, "prompt_token_count", None))
    output_token = _as_int_or_none(
        getattr(usage_metadata, "candidates_token_count", None)
    )

    payload: dict[str, Any] = {
        "event": "llm_call",
        "operation": operation,
        "model": model,
        "status": status,
        "latency_ms": round(latency_ms, 2),
        "ttft_ms": round(ttft_ms, 2) if ttft_ms is not None else None,
        "input_token": input_token,
        "output_token": output_token,
        "estimate_cost": estimate_cost(model, input_token, output_token),
    }

    if error_type is not None:
        payload["error_type"] = error_type

    level = logging.INFO if status == "ok" else logging.ERROR
    logger.log(level, json.dumps(payload))
