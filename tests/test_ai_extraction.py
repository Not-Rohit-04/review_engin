from unittest.mock import AsyncMock, patch
from review_engin.schemas import ReviewAspectCreate
from httpx import AsyncClient
from src.review_engin.services.aspect_extractor import extract_aspects

patch_target = "src.review_engin.routers.review.extract_aspects"
fake_aspects = [
    ReviewAspectCreate(aspect="sound quality", rating="4", sentiment="positive")
]


async def _seed_product_and_seller(client: AsyncClient) -> tuple[str, str]:
    product = await client.post(
        "/product/", json={"name": "Airpods", "category": "Earphones"}
    )
    seller = await client.post(
        "/seller/", json={"name": "Apple", "city": "Jaipur", "state": "Rajasthan"}
    )

    assert product.status_code == 201
    assert seller.status_code == 201

    return product.json()["id"], seller.json()["id"]


async def test_auto_extraction(client: AsyncClient):
    product_id, seller_id = await _seed_product_and_seller(client)

    review_payload = {
        "product_id": product_id,
        "seller_id": seller_id,
        "overall_rating": 5,
        "title": "Clean vocals",
        "body": "Balanced sound and solid build quality.",
        "reviewer_city": "Jaipur",
        "reviewer_state": "Rajasthan",
    }

    with patch(patch_target, new_callable=AsyncMock) as mock_extract:
        mock_extract.return_value = fake_aspects

        response = await client.post("/reviews/", json=review_payload)

    assert response.status_code == 201

    response_data = response.json()
    mock_extract.assert_awaited_once()
    mock_extract.assert_awaited_once_with(
        title=review_payload["title"], body=review_payload["body"]
    )
    assert (len(response_data["aspects"])) == 1
    assert response_data["aspects"][0]["aspect"] == "sound quality"
    assert response_data["aspects"][0]["sentiment"] == "positive"


async def test_manual_aspect_bypass(client: AsyncClient):
    product_id, seller_id = await _seed_product_and_seller(client)

    review_payload = {
        "product_id": product_id,
        "seller_id": seller_id,
        "overall_rating": 5,
        "title": "Clean vocals",
        "body": "Balanced sound and solid build quality.",
        "reviewer_city": "Jaipur",
        "reviewer_state": "Rajasthan",
        "aspects": [
            {
                "aspect": "sound quality",
                "rating": 5,
                "sentiment": "positive",
                "snippet": "Balanced sound",
            }
        ],
    }

    with patch(patch_target, new_callable=AsyncMock) as mock_extract:
        response = await client.post("/reviews/", json=review_payload)

    assert response.status_code == 201
    mock_extract.assert_not_awaited()
    response_data = response.json()
    assert (len(response_data["aspects"])) == 1
    assert response_data["aspects"][0]["aspect"] == "sound quality"
    assert response_data["aspects"][0]["sentiment"] == "positive"


async def test_empty_list_aspect(client: AsyncClient):
    product_id, seller_id = await _seed_product_and_seller(client)

    review_playload = {
        "product_id": product_id,
        "seller_id": seller_id,
        "overall_rating": 5,
        "title": "Clean vocals",
        "body": "Balanced sound and solid build quality.",
        "reviewer_city": "Jaipur",
        "reviewer_state": "Rajasthan",
        "aspects": [],
    }

    with patch(patch_target, new_callable=AsyncMock) as mock_extract:
        mock_extract.return_value = fake_aspects

        response = await client.post("/reviews/", json=review_playload)

    assert response.status_code == 201
    mock_extract.assert_awaited_once()
    response_data = response.json()
    assert (len(response_data["aspects"])) == 1
    assert response_data["aspects"][0]["aspect"] == "sound quality"
    assert response_data["aspects"][0]["sentiment"] == "positive"


async def test_fallback_ai_returns_nothing(client: AsyncClient):
    product_id, seller_id = await _seed_product_and_seller(client)

    review_playload = {
        "product_id": product_id,
        "seller_id": seller_id,
        "overall_rating": 5,
        "title": "Clean vocals",
        "body": "Balanced sound and solid build quality.",
        "reviewer_city": "Jaipur",
        "reviewer_state": "Rajasthan",
        "aspects": [],
    }

    with patch(patch_target, new_callable=AsyncMock) as mock_extract:
        mock_extract.return_value = []

        response = await client.post("/reviews/", json=review_playload)

    assert response.status_code == 201
    mock_extract.assert_awaited_once()
    response_data = response.json()
    assert response_data["aspects"] == []
    assert "id" in response_data
    assert "created_at" in response_data


async def test_aspect_extract_returns_empty_on_gemini_error():
    with patch(
        "src.review_engin.services.aspect_extractor.genai.Client",
        side_effects=Exception("Gemini API down"),
    ) as mock_client:
        result = await extract_aspects(
            title="Great Mobile", body="Battery lasts more than 2 days."
        )

    assert result == []
    mock_client.assert_called_once()
