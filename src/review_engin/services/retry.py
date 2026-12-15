import httpx
import logging
from collections.abc import Callable
from google.genai.errors import APIError
from tenacity import (
    retry,
    stop_after_attempt,
    retry_if_exception,
    before_sleep_log,
    wait_exponential_jitter,
    AsyncRetrying,
)

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


def _is_retryable_error(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, httpx.TransportError)):
        return True
    if isinstance(exc, APIError) and exc.code in RETRYABLE_STATUS_CODES:
        return True
    return False


gemini_retry = retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(initial=1, max=8, jitter=1),
    retry=retry_if_exception(_is_retryable_error),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)


def stream_retry(can_retry: Callable[[], bool]) -> AsyncRetrying:
    return AsyncRetrying(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=1, max=8, jitter=1),
        retry=retry_if_exception(lambda exc: can_retry or _is_retryable_error(exc)),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
