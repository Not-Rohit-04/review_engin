from httpx import AsyncClient
import pytest

INVALID_UUID = "00000000-0000-0000-0000-000000000000"


async def test_create_product(client: AsyncClient):
    user_data = {
        "name": "Airpods",
        "category": "Earphones",
    }

    response = await client.post("/product/", json=user_data)
    response_data = response.json()

    assert response.status_code == 201
    assert response_data["name"] == user_data["name"]
    assert response_data["category"] == user_data["category"]

    assert "id" in response_data
    assert "sku" in response_data
    assert "created_at" in response_data

    response_get = await client.get(f"/product/{response_data['id']}")
    assert response_get.status_code == 200

    response_get_data = response_get.json()

    assert response_get_data["name"] == response_data["name"]
    assert response_get_data["category"] == response_data["category"]

    response_get_invalid = await client.get(f"product/{INVALID_UUID}")

    assert response_get_invalid.status_code == 404


async def test_create_and_get_seller(client: AsyncClient):
    user_data = {"name": "Apple", "city": "Mumbai", "state": "Maharashtra"}

    response = await client.post("/seller/", json=user_data)
    assert response.status_code == 201

    response_data = response.json()

    assert "id" in response_data
    assert "created_at" in response_data
    assert "is_verified" in response_data

    response_get = await client.get(f"/seller/{response_data['id']}")
    assert response_get.status_code == 200

    response_get_data = response_get.json()

    assert response_get_data["name"] == response_data["name"]
    assert response_get_data["city"] == response_data["city"]
    assert response_get_data["state"] == response_data["state"]
    assert response_get_data["is_verified"] is False

    response_patch = await client.patch(f"/seller/{response_data['id']}/verify")
    assert response_patch.status_code == 200

    response_patch_data = response_patch.json()
    assert response_patch_data["is_verified"] is True

    response_patch_invalid = await client.patch(f"/seller/{INVALID_UUID}/verify")
    assert response_patch_invalid.status_code == 404


async def test_create_review(client: AsyncClient):
    product = await client.post(
        "/product/",
        json={
            "name": "Airpods",
            "category": "Earphones",
        },
    )

    assert product.status_code == 201
    product_data = product.json()
    assert "id" in product_data

    seller = await client.post(
        "/seller/", json={"name": "Apple", "city": "Mumbai", "state": "Maharashtra"}
    )

    assert seller.status_code == 201
    seller_data = seller.json()
    assert "id" in seller_data

    review_payload = {
        "product_id": product_data["id"],
        "seller_id": seller_data["id"],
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
            }
        ],
    }

    response = await client.post("/reviews/", json=review_payload)
    assert response.status_code == 201

    response_data = response.json()

    assert "id" in response_data
    assert "created_at" in response_data

    assert response_data["overall_rating"] == review_payload["overall_rating"]
    assert response_data["title"] == review_payload["title"]
    assert response_data["body"] == review_payload["body"]
    assert response_data["reviewer_city"] == review_payload["reviewer_city"]
    assert response_data["reviewer_state"] == review_payload["reviewer_state"]
    assert len(response_data["aspects"]) == 1
    assert response_data["aspects"][0]["aspect"] == "sound_quality"


async def test_missing_product_and_seller_id(client: AsyncClient):
    product = await client.post(
        "/product/",
        json={
            "name": "Airpods",
            "category": "Earphones",
        },
    )

    assert product.status_code == 201
    product_data = product.json()
    assert "id" in product_data

    seller = await client.post(
        "/seller/", json={"name": "Apple", "city": "Mumbai", "state": "Maharashtra"}
    )

    assert seller.status_code == 201
    seller_data = seller.json()
    assert "id" in seller_data

    review_payload = {
        "product_id": product_data["id"],
        "seller_id": INVALID_UUID,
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
            }
        ],
    }

    response = await client.post("/reviews/", json=review_payload)
    assert response.status_code == 404

    review_payload = {
        "product_id": INVALID_UUID,
        "seller_id": seller_data["id"],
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
            }
        ],
    }

    response = await client.post("/reviews/", json=review_payload)
    assert response.status_code == 404


async def test_reject_duplicate_aspects(client: AsyncClient):
    product = await client.post(
        "/product/",
        json={
            "name": "Airpods",
            "category": "Earphones",
        },
    )

    assert product.status_code == 201
    product_data = product.json()
    assert "id" in product_data

    seller = await client.post(
        "/seller/", json={"name": "Apple", "city": "Mumbai", "state": "Maharashtra"}
    )

    assert seller.status_code == 201
    seller_data = seller.json()
    assert "id" in seller_data

    review_payload = {
        "product_id": product_data["id"],
        "seller_id": seller_data["id"],
        "overall_rating": 5,
        "title": "Clean vocals",
        "body": "Balanced sound and solid build quality.",
        "reviewer_city": "Jaipur",
        "reviewer_state": "Rajasthan",
        "aspects": [
            {
                "aspect": "delivery",
                "rating": 5,
                "sentiment": "positive",
                "snippet": "packaging  was too good.",
            },
            {
                "aspect": "delivery",
                "rating": 1,
                "sentiment": "negative",
                "snippet": "too slow delivery",
            },
        ],
    }

    response = await client.post("/reviews/", json=review_payload)
    assert response.status_code == 409


async def test_invalid_rating(client: AsyncClient):
    product = await client.post(
        "/product/",
        json={
            "name": "Airpods",
            "category": "Earphones",
        },
    )

    assert product.status_code == 201
    product_data = product.json()
    assert "id" in product_data

    seller = await client.post(
        "/seller/", json={"name": "Apple", "city": "Mumbai", "state": "Maharashtra"}
    )

    assert seller.status_code == 201
    seller_data = seller.json()
    assert "id" in seller_data

    review_payload = {
        "product_id": product_data["id"],
        "seller_id": seller_data["id"],
        "overall_rating": 6,
        "title": "Clean vocals",
        "body": "Balanced sound and solid build quality.",
        "reviewer_city": "Jaipur",
        "reviewer_state": "Rajasthan",
        "aspects": [
            {
                "aspect": "delivery",
                "rating": 5,
                "sentiment": "positive",
                "snippet": "packaging  was too good.",
            },
            {
                "aspect": "delivery",
                "rating": 1,
                "sentiment": "negative",
                "snippet": "too slow delivery",
            },
        ],
    }

    response = await client.post("/reviews/", json=review_payload)
    assert response.status_code == 422
