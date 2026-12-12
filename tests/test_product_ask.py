import uuid
import pytest
from httpx import AsyncClient


def _make_vector(x: float, y: float) -> list[float]:
    return [x, y] + [0.0] * 766


async def _fake_embed(text: str, task_type: str = "RETRIEVAL_DOCUMENT"):
    lowered = text.lower()
    if "crushed" in lowered or "shipping" in lowered:
        return _make_vector(1.0, 0.0)
    if "delayed" in lowered:
        return _make_vector(1.0, 1.0)
    return _make_vector(0.0, 1.0)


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

    reviews = [
        ("Box arrived crushed", "Damaged box", "Jaipur"),
        ("Order delayed", "Arrived late", "Jaipur"),
        ("Poor battery", "Drains fast", "Delhi"),
    ]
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
