import uuid
from httpx import AsyncClient


async def test_404_non_exist_id(client: AsyncClient):
    product_id = uuid.uuid4()
    seller_id = uuid.uuid4()
    review_id = uuid.uuid4()

    product = await client.get(f"/product/{product_id}")

    assert product.status_code == 404

    seller = await client.get(f"/seller/{seller_id}")

    assert seller.status_code == 404

    seller_verified = await client.patch(f"/seller/{seller_id}/verify")

    assert seller_verified.status_code == 404

    review = await client.get(f"/reviews/{review_id}")

    assert review.status_code == 404


async def test_422_error(client: AsyncClient):
    BAD_UUID = "00000000-0000-000000000000"
    product = await client.post("/product/", json={})
    assert product.status_code == 422
    seller = await client.post("/seller/", json={})
    assert seller.status_code == 422

    product_id = await client.get(f"/product/{BAD_UUID}")
    assert product_id.status_code == 422
    seller_id = await client.get(f"/seller/{BAD_UUID}")
    assert seller_id.status_code == 422

    review = await client.post("/reviews/", json={})

    assert review.status_code == 422


async def test_review_overall_rating_out_of_bounds(client: AsyncClient):
    for bad_rating in (0, 6):
        payload = {
            "product_id": str(uuid.uuid4()),
            "seller_id": str(uuid.uuid4()),
            "overall_rating": bad_rating,
            "title": "Test title",
            "body": "Test body",
            "reviewer_city": "Jaipur",
            "reviewer_state": "Rajasthan",
        }
        response = await client.post("/reviews/", json=payload)
        assert response.status_code == 422
        assert any("overall_rating" in err["loc"] for err in response.json()["detail"])


async def test_review_invalid_aspect_values(client: AsyncClient):
    bad_aspects = [
        {"aspect": "delivery", "rating": 0, "sentiment": "negative"},
        {"aspect": "delivery", "rating": 6, "sentiment": "positive"},
        {"aspect": "delivery", "rating": 3, "sentiment": "angry"},
    ]

    for aspect in bad_aspects:
        payload = {
            "product_id": str(uuid.uuid4()),
            "seller_id": str(uuid.uuid4()),
            "overall_rating": 4,
            "title": "Test title",
            "body": "Test body",
            "reviewer_city": "Jaipur",
            "reviewer_state": "Rajasthan",
            "aspects": [aspect],
        }
        response = await client.post("/reviews/", json=payload)
        assert response.status_code == 422
