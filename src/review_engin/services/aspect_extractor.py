from typing import Literal
from pydantic import BaseModel, Field, ValidationError
from google import genai
import time
from google.genai import types
from ..config import settings
import logging
from ..schemas import ReviewAspectCreate
import asyncio
from .retry import gemini_retry
from ..observability import log_llm_call

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCITONS = """
You extract product review aspects from e-commerce reviews.
Rules:
- Only extract aspects explicitly mentioned in the title or body.
- Use short, lowercase snake_case aspect names (e.g. delivery, sound_quality, packaging, battery_life, build_quality, seller_service).
- Each aspect name must be unique in the list.
- Rate each aspect from 1 to 5 based only on the reviewer's tone for that aspect.
- Copy a short exact snippet from the review text as evidence.
- If no specific aspects are mentioned, return an empty list.
- Do NOT extract generic nouns like "product", "item", "quality", or "overall" on their own. If no specific feature (e.g. battery, delivery, sound) is mentioned, return an empty list [].
"""


class ExtrectedAspects(BaseModel):
    aspect: str = Field(
        description="Short lowercase snake_case topic name, e.g. delivery or sound_quality"
    )

    rating: int = Field(
        ge=1, le=5, description="Inferred 1 to 5 star rating for this specific aspect"
    )

    sentiment: Literal["positive", "negative", "neutral"]

    snippet: str = Field(
        description="Short verbatim quote from the review supporting this aspect"
    )


class ExtractionResults(BaseModel):
    aspects: list[ExtrectedAspects]


@gemini_retry
async def _request_aspects_extraction(prompt: str) -> str:
    async with asyncio.timeout(15):
        async with genai.Client(api_key=settings.gemini_api_key).aio as aclinte:
            return await aclinte.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCITONS,
                    response_mime_type="application/json",
                    response_schema=ExtractionResults,
                    temperature=0.1,
                ),
            )


async def _call_gemini(title: str | None, body: str) -> str | None:
    if not settings.gemini_api_key:
        return None

    prompt = f"Title : {title or ''}\nBody : {body}"
    start = time.perf_counter()
    try:
        response = await _request_aspects_extraction(prompt=prompt)
    except Exception as exc:
        log_llm_call(
            operation="extract_aspects",
            model=settings.gemini_model,
            status="error",
            latency_ms=(time.perf_counter() - start) * 1000,
            error_type=type(exc).__name__,
        )
        logger.exception("Gemini aspect extraction failed after retries.")
        return None
    log_llm_call(
        operation="extract_aspects",
        model=settings.gemini_model,
        status="ok",
        latency_ms=(time.perf_counter() - start) * 1000,
        usage_metadata=getattr(response, "usage_metadata", None),
    )
    return response.text


async def extract_aspects(title: str | None, body: str) -> list[ReviewAspectCreate]:

    raw_json = await _call_gemini(title=title, body=body)

    if not raw_json:
        return []

    try:
        parsed = ExtractionResults.model_validate_json(raw_json)
    except ValidationError:
        logger.exception("Gemini returned invalid aspect JSON: %s", raw_json)
        return []

    seen: set[str] = set()
    cleaned: list[ReviewAspectCreate] = []

    for item in parsed.aspects:
        key = item.aspect.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        cleaned.append(
            ReviewAspectCreate(
                aspect=key,
                rating=item.rating,
                sentiment=item.sentiment,
                snippet=item.snippet.strip(),
            )
        )

    return cleaned


EmbeddingTaskType = Literal["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"]


def review_embedding_text(title: str | None, body: str) -> str:
    """combine title and body so short reviews generate full context"""
    parts = [part.strip() for part in (title, body) if part and part.strip()]
    return "\n".join(parts)


async def _request_embedding(
    cleaned_text: str,
    task_type: EmbeddingTaskType,
) -> list[float] | None:

    async with asyncio.timeout(10):
        async with genai.Client(api_key=settings.gemini_api_key).aio as aclient:
            response = await aclient.models.embed_content(
                model=settings.gemini_embedding_model,
                contents=cleaned_text,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=settings.embedding_dimensions,
                ),
            )
    if not response.embeddings or not response.embeddings[0].values:
        return None
    return list(response.embeddings[0].values)


async def generate_embedding(
    text: str, task_type: EmbeddingTaskType = "RETRIEVAL_DOCUMENT"
) -> list[float] | None:
    if not settings.gemini_api_key:
        return None

    cleaned_text = text.strip()

    if not cleaned_text:
        return None
    start = time.perf_counter()

    try:
        embedding = await _request_embedding(cleaned_text, task_type)
    except Exception as exc:
        log_llm_call(
            operation="generate_embedding",
            model=settings.gemini_model,
            status="error",
            latency_ms=(time.perf_counter() - start) * 1000,
            error_type=type(exc).__name__,
        )
        logger.exception("Gemini embedding generation failed after retries.")
        return None
    log_llm_call(
        operation="generate_embedding",
        model=settings.gemini_embedding_model,
        status="ok",
        latency_ms=(time.perf_counter() - start) * 1000,
    )
    return embedding
