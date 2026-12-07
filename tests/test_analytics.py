import uuid
from httpx import AsyncClient


async def _seed_analytics_data(client: AsyncClient) -> tuple[str, str, str]:
    product = await client.post(
        "/products/", json={"name": "Airpods", "category": "Earphones"}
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
                "aspect": "sound_quality",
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
                "aspect": "sound_quality",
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
            }
        ],
    }

    response_1 = await client.post("/reviews/", json=review_payload_1)
    assert response_1.status_code == 201
    response_2 = await client.post("/reviews/", json=review_payload_2)
    assert response_2.status_code == 201
    response_3 = await client.post("/reviews/", json=review_payload_3)
    assert response_3.status_code == 201

    return product_id, seller_a_id, seller_b_id

