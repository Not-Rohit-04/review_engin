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
