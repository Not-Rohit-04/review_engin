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


async def test_semantic_search_ranking_and_filter(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        "src.review_engin.routers.review.generate_embedding", _fake_embed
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
        response = await client.post(
            "/reviews/",
            json={
                "product_id": product_id,
                "seller_id": seller_id,
                "overall_rating": 5,
                "title": title,
                "body": body,
                "reviewer_city": city,
                "reviewer_state": "Rajasthan",
                "aspects": [
                    {
                        "aspect": "sound_quality",
                        "rating": 5,
                        "sentiment": "positive",
                        "snippet": "Balanced sound",
                    }
                ],
            },
        )

        assert response.status_code == 201

    res = await client.get(
        "/reviews/search", params={"q": "shipping problems", "min_similarity": 0.5}
    )
    assert res.status_code == 200
    data = res.json()

    assert len(data) == 2
    assert data[0]["review"]["title"] == "Box arrived crushed"
    assert data[1]["review"]["title"] == "Order delayed"

    res_delhi = await client.get(
        "/reviews/search",
        params={
            "q": "shipping problems",
            "reviewer_city": "Delhi",
            "min_similarity": 0.5,
        },
    )
    assert res_delhi.status_code == 200
    assert res_delhi.json() == []


async def test_503_ai_fails(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    async def fake_embedding(text: str, task_type: str = "RETRIEVAL_QUERY"):
        return None

    monkeypatch.setattr(
        "src.review_engin.routers.review.generate_embedding", fake_embedding
    )

    response = await client.get("/reviews/search", params={"q": "late delivery"})
    assert response.status_code == 503
