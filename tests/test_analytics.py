import uuid
from httpx import AsyncClient


async def _seed_analytics_data(client: AsyncClient) -> tuple[str, str, str]:
    product = await client.post(
        "/product/", json={"name": "Airpods", "category": "Earphones"}
    )

    assert product.status_code == 201

    seller_a = await client.post(
        "/seller/",
        json={"name": "Airpod House", "city": "Jaipur", "state": "Rajasthan"},
    )

    assert seller_a.status_code == 201

    seller_b = await client.post(
        "/seller/", json={"name": "Earbuds House", "city": "Kota", "state": "Rajasthan"}
    )

    assert seller_b.status_code == 201

    product_id = product.json()["id"]
    seller_a_id = seller_a.json()["id"]
    seller_b_id = seller_b.json()["id"]

    review_payload_1 = {
        "product_id": product_id,
        "seller_id": seller_a_id,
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
            },
            {
                "aspect": "Delivery",
                "rating": 3,
                "sentiment": "neutral",
            },
        ],
    }
    review_payload_2 = {
        "product_id": product_id,
        "seller_id": seller_b_id,
        "overall_rating": 3,
        "title": "Airpods good,delivery worst",
        "body": "Balanced sound and solid build quality. but the delivery was delayed and package outer box is damaged.",
        "reviewer_city": "jaipur",
        "reviewer_state": "rajasthan",
        "aspects": [
            {
                "aspect": "sound quality",
                "rating": 4,
                "sentiment": "positive",
                "snippet": "Best sound",
            },
            {
                "aspect": "delivery",
                "rating": 1,
                "sentiment": "negative",
            },
        ],
    }
    review_payload_3 = {
        "product_id": product_id,
        "seller_id": seller_a_id,
        "overall_rating": 5,
        "title": "build quality",
        "body": "solid build quality.",
        "reviewer_city": "delhi",
        "reviewer_state": "Delhi",
        "aspects": [
            {
                "aspect": "build quality",
                "rating": 4,
                "sentiment": "positive",
                "snippet": "dropped one time not even a stratch",
            },
            {
                "aspect": "sound quality",
                "rating": 3,
                "sentiment": "neutral",
                "snippet": "not to bassys",
            },
        ],
    }

    response_1 = await client.post("/reviews/", json=review_payload_1)
    assert response_1.status_code == 201
    response_2 = await client.post("/reviews/", json=review_payload_2)
    assert response_2.status_code == 201
    response_3 = await client.post("/reviews/", json=review_payload_3)
    assert response_3.status_code == 201

    return product_id, seller_a_id, seller_b_id


async def test_product_summary(client: AsyncClient):
    product_id, seller_a, seller_b = await _seed_analytics_data(client)

    response = await client.get(f"/analytics/products/{product_id}/summary")
    assert response.status_code == 200
    data = response.json()

    assert data["product_id"] == product_id
    assert data["total_reviews"] == 3
    assert data["avg_rating"] == 4.33
    assert data["rating_distribution"] == {"1": 0, "2": 0, "3": 1, "4": 0, "5": 2}

    aspects = data["aspects"]
    assert len(aspects) == 3
    counts = [a["mention_count"] for a in aspects]
    assert counts == sorted(counts, reverse=True)

    by_name = {a["aspect"]: a for a in aspects}

    assert by_name["sound quality"] == {
        "aspect": "sound quality",
        "mention_count": 3,
        "avg_rating": 4.0,
        "positive": 2,
        "negative": 0,
        "neutral": 1,
    }
    assert by_name["delivery"] == {
        "aspect": "delivery",
        "mention_count": 2,
        "avg_rating": 2.0,
        "positive": 0,
        "negative": 1,
        "neutral": 1,
    }
    assert by_name["build quality"] == {
        "aspect": "build quality",
        "mention_count": 1,
        "avg_rating": 4.0,
        "positive": 1,
        "negative": 0,
        "neutral": 0,
    }


async def test_empty_product_summary(client: AsyncClient):
    product = await client.post(
        "/product/", json={"name": "Iphone", "category": "Smartphone"}
    )

    assert product.status_code == 201
    product_id = product.json()["id"]

    response = await client.get(f"/analytics/products/{product_id}/summary")
    assert response.status_code == 200
    data = response.json()

    assert data["product_id"] == product_id
    assert data["total_reviews"] == 0
    assert data["avg_rating"] == None
    assert data["rating_distribution"] == {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0}

    assert data["aspects"] == []


async def test_get_product_by_seller(client: AsyncClient):
    product_id, seller_a, seller_b = await _seed_analytics_data(client)

    response = await client.get(f"/analytics/products/{product_id}/by-seller")

    assert response.status_code == 200

    data = response.json()
    assert len(data) == 2

    assert data[0]["seller_id"] == seller_a
    assert data[0]["seller_name"] == "Airpod House"
    assert data[0]["review_count"] == 2
    assert data[0]["avg_rating"] == 5
    assert data[0]["is_verified"] is False

    assert data[1]["seller_id"] == seller_b
    assert data[1]["seller_name"] == "Earbuds House"
    assert data[1]["review_count"] == 1
    assert data[1]["avg_rating"] == 3
    assert data[1]["is_verified"] is False


async def test_get_product_by_location(client: AsyncClient):
    product_id, seller_a, seller_b = await _seed_analytics_data(client)

    response = await client.get(f"/analytics/products/{product_id}/by-location")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2

    assert data[0]["city"] == "Jaipur"
    assert data[0]["state"] == "Rajasthan"
    assert data[0]["review_count"] == 2
    assert data[0]["avg_rating"] == 4.0

    assert data[1]["city"] == "Delhi"
    assert data[1]["state"] == "Delhi"
    assert data[1]["review_count"] == 1
    assert data[1]["avg_rating"] == 5


async def test_non_exists_product(client: AsyncClient):
    product_id = "00000000-0000-0000-0000-000000000000"

    summary = await client.get(f"/analytics/products/{product_id}/summary")
    assert summary.status_code == 404

    seller = await client.get(f"/analytics/products/{product_id}/by-seller")
    assert seller.status_code == 404

    location = await client.get(f"/analytics/products/{product_id}/by-location")
    assert location.status_code == 404
