import uuid
import pytest
from httpx import AsyncClient
import json


def _make_vector(x: float, y: float) -> list[float]:
    return [x, y] + [0.0] * 766


def _parse_sse(body: str) -> list[dict | str]:
    events = []
    for block in body.strip().split("\n\n"):
        if block.startswith("data: "):
            raw = block.removeprefix("data: ")
            events.append(raw if raw == "[DONE]" else json.loads(raw))
    return events


async def _fake_embed(text: str, task_type: str = "RETRIEVAL_DOCUMENT"):
    lowered = text.lower()
    if "crushed" in lowered or "shipping" in lowered:
        return _make_vector(1.0, 0.0)
    if "delayed" in lowered:
        return _make_vector(1.0, 1.0)
    return _make_vector(0.0, 1.0)


async def _seed_product_with_reviews(
    client: AsyncClient, reviews: list[tuple[str, str, str]]
):
    product_id = (
        await client.post(
            "/product/", json={"name": "airpods", "category": "earphones"}
        )
    ).json()["id"]
    seller_id = (
        await client.post(
            "/seller/",
            json={"name": "demo-seller", "city": "jaipur", "state": "rajasthan"},
        )
    ).json()["id"]

    for title, body, city in reviews:
        resp = await client.post(
            "/reviews/",
            json={
                "product_id": product_id,
                "seller_id": seller_id,
                "overall_rating": 2,
                "title": title,
                "body": body,
                "reviewer_city": city,
                "reviewer_state": "Rajasthan",
                "aspects": [
                    {
                        "aspect": "general",
                        "rating": 2,
                        "sentiment": "negative",
                        "snippet": body,
                    }
                ],
            },
        )
        assert resp.status_code == 201

    return product_id


async def test_ask_product_grounded_with_sources(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    # Patch BOTH routers: review.py embeds on POST, products.py embeds on /ask
    monkeypatch.setattr(
        "src.review_engin.routers.review.generate_embedding", _fake_embed
    )
    monkeypatch.setattr(
        "src.review_engin.routers.products.generate_embedding", _fake_embed
    )

    captured_reviews = []

    async def fake_answer(question: str, reviews: list):
        captured_reviews.extend(reviews)
        return "Buyers reported damaged packaging [Review 1] and delivery delays [Review 2]."

    monkeypatch.setattr(
        "src.review_engin.routers.products.answer_product_question", fake_answer
    )

    product_id = await _seed_product_with_reviews(
        client,
        reviews=[
            ("Box arrived crushed", "Damaged box", "Jaipur"),
            ("Order delayed", "Arrived late", "Jaipur"),
            ("Poor battery", "Drains fast", "Delhi"),
        ],
    )
    res = await client.post(
        f"/product/{product_id}/ask",
        json={"question": "Any shipping problems?", "min_similarity": 0.5},
    )
    assert res.status_code == 200
    data = res.json()

    assert "damaged packaging" in data["answer"]
    assert len(data["sources"]) == 2
    assert data["sources"][0]["title"] == "Box arrived crushed"
    assert data["sources"][1]["title"] == "Order delayed"
    assert len(captured_reviews) == 2


async def test_ask_product_no_matches_skips_gemini(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        "src.review_engin.routers.products.generate_embedding", _fake_embed
    )

    called = False

    async def fail_if_called(question: str, reviews: list):
        nonlocal called
        called = True
        return "Should not happen"

    monkeypatch.setattr(
        "src.review_engin.routers.products.answer_product_question", fail_if_called
    )

    product_id = (
        await client.post(
            "/product/", json={"name": "mouse", "category": "peripherals"}
        )
    ).json()["id"]

    res = await client.post(
        f"/product/{product_id}/ask",
        json={"question": "Any shipping problems?"},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["sources"] == []
    assert "Not enough matching reviews" in data["answer"]
    assert called is False


async def test_ask_product_not_found(client: AsyncClient):
    res = await client.post(
        f"/product/{uuid.uuid4()}/ask",
        json={"question": "Is the build quality good?"},
    )
    assert res.status_code == 404


async def test_ask_product_stream(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        "src.review_engin.routers.review.generate_embedding", _fake_embed
    )
    monkeypatch.setattr(
        "src.review_engin.routers.products.generate_embedding", _fake_embed
    )

    captured_reviews = []

    async def fake_stream(question: str, reviews: list):
        captured_reviews.extend(reviews)
        yield "Buyers reported damaged packaging "
        yield "and delivery delays."

    monkeypatch.setattr(
        "src.review_engin.routers.products.stream_product_question", fake_stream
    )

    product_id = await _seed_product_with_reviews(
        client,
        reviews=[
            ("Box arrived crushed", "Damaged box", "Jaipur"),
            ("Order delayed", "Arrived late", "Jaipur"),
            ("Poor battery", "Drains fast", "Delhi"),
        ],
    )

    res = await client.post(
        f"/product/{product_id}/ask/stream",
        json={"question": "Any shipping problems?", "min_similarity": 0.5},
    )

    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse(res.text)
    assert events[0]["type"] == "sources"
    assert len(events[0]["sources"]) == 2
    assert events[0]["sources"][0]["title"] == "Box arrived crushed"
    assert events[0]["sources"][1]["title"] == "Order delayed"
    assert events[1] == {"type": "chunk", "text": "Buyers reported damaged packaging "}
    assert events[2] == {"type": "chunk", "text": "and delivery delays."}
    assert events[-1] == "[DONE]"
    assert len(captured_reviews) == 2


async def test_ask_product_stream_no_matches_skips_gemini(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        "src.review_engin.routers.review.generate_embedding", _fake_embed
    )
    monkeypatch.setattr(
        "src.review_engin.routers.products.generate_embedding", _fake_embed
    )

    gemini_called = False

    async def fake_stream(question: str, reviews: list):
        nonlocal gemini_called
        gemini_called = True
        yield "Should not run."

    monkeypatch.setattr(
        "src.review_engin.routers.products.stream_product_question", fake_stream
    )

    product_id = await _seed_product_with_reviews(
        client,
        reviews=[("Box arrived crushed", "Damaged box", "Jaipur")],
    )

    res = await client.post(
        f"/product/{product_id}/ask/stream",
        json={"question": "Is Battey long lasting?", "min_similarity": 0.5},
    )

    assert res.status_code == 200
    assert gemini_called is False

    events = _parse_sse(res.text)
    assert events[0] == {"type": "sources", "sources": []}
    assert events[1]["type"] == "chunk"
    assert "Not enough matching reviews" in events[1]["text"]
    assert events[-1] == "[DONE]"


async def test_ask_product_stream_midstream_error(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(
        "src.review_engin.routers.review.generate_embedding", _fake_embed
    )
    monkeypatch.setattr(
        "src.review_engin.routers.products.generate_embedding", _fake_embed
    )

    async def broken_stream(question: str, reviews: list):

        yield "Partial answer ..."
        raise RuntimeError("Gemini dropped connection")

    monkeypatch.setattr(
        "src.review_engin.routers.products.stream_product_question", broken_stream
    )

    product_id = await _seed_product_with_reviews(
        client,
        reviews=[("Box arrived crushed", "Damaged box", "Jaipur")],
    )

    res = await client.post(
        f"/product/{product_id}/ask/stream",
        json={"question": "Any shipping problems?", "min_similarity": 0.5},
    )

    assert res.status_code == 200

    events = _parse_sse(res.text)
    assert events[0]["type"] == "sources"
    assert events[1] == {"type": "chunk", "text": "Partial answer ..."}
    assert events[-1] == {"type": "error", "detail": "AI streaming interrupted."}
    assert "[DONE]" not in events
