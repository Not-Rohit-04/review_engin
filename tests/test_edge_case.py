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

    review = await client.post("/review", json={})

    assert review.status_code == 422
