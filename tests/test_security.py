from httpx import AsyncClient
import pytest
import uuid

from src.review_engin.config import settings
from src.review_engin.limiter import limiter


async def test_protected_route_rejects_missing_and_wrong_api_key(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "api_key", "test-secret-key")
    product_id = uuid.uuid4()
    res_missing = await client.post(
        f"/product/{product_id}/ask",
        json={"question": "How is the battery?"},
    )
    assert res_missing.status_code == 401

    res_wrong_key = await client.post(
        f"/product/{product_id}/ask",
        json={"question": "How is the battery?"},
        headers={"X-Api-Key": "Not-A-Test-key"},
    )

    assert res_wrong_key.status_code == 401


async def test_protected_route_allows_valid_api_key(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "api_key", "test-secret-key")
    product_id = uuid.uuid4()
    response = await client.post(
        f"/product/{product_id}/ask",
        json={"question": "How is the battery?"},
        headers={"X-Api-Key": "test-secret-key"},
    )

    assert response.status_code != 401


async def test_get_routes_stay_public_when_api_key_set(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "api_key", "test-secret-key")

    response = await client.get(
        "/seller/",
    )
    assert response.status_code != 401


async def test_rate_limiter_returns_429(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(limiter, "enabled", True)
    limiter._storage.reset()
    product_id = uuid.uuid4()
    status = []
    for _ in range(11):

        response = await client.post(
            f"/product/{product_id}/ask",
            json={"question": "How is the battery?"},
        )

        status.append(response.status_code)

    assert 429 not in status[:10]
    assert status[10] == 429
