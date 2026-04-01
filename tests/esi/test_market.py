import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_market_orders():
    from eve.esi.market import get_market_orders
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value=[{"order_id": 1}])

    result = await get_market_orders(mock_client)
    mock_client.get_cached.assert_called_once_with("/characters/12345/orders/")


@pytest.mark.asyncio
async def test_cancel_market_order():
    from eve.esi.market import cancel_market_order
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.delete = AsyncMock(return_value=None)

    await cancel_market_order(mock_client, order_id=999)
    mock_client.delete.assert_called_once_with("/characters/12345/orders/999/")


@pytest.mark.asyncio
async def test_place_market_order_calls_esi():
    from eve.esi.market import place_market_order
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.post = AsyncMock(return_value={"order_id": 99})

    order = {"type_id": 34, "price": 5.5, "volume_remain": 100, "is_buy_order": False, "duration": 90, "station_id": 60003760}
    result = await place_market_order(mock_client, order)

    mock_client.post.assert_called_once_with("/characters/12345/orders/", order)
    assert result == {"order_id": 99}
