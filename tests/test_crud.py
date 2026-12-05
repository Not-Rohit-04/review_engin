from httpx import AsyncClient
import pytest

INVALID_UUID = "00000000-0000-0000-0000-000000000000"


@pytest.mark.asyncio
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


@pytest.mark.asyncio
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
