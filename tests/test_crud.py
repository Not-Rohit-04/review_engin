from httpx import AsyncClient
import pytest

@pytest.mark.asyncio
async def test_create_product(client : AsyncClient):
    user_data = {
        'name' : 'Airpods',
        'category' : 'Earphones',
    }
    
    response = await client.post('/product/',json=user_data)
    response_data = response.json()
    
    assert response.status_code == 201
    assert response_data['name'] == user_data['name']
    assert response_data['category'] == user_data['category']
    
    assert 'id' in response_data
    assert 'sku' in response_data
    assert 'created_at' in response_data