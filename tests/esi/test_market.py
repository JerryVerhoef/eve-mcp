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
