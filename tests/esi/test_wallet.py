import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_wallet_balance():
    from eve.esi.wallet import get_wallet_balance
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value=1000000.50)

    result = await get_wallet_balance(mock_client)
    mock_client.get_cached.assert_called_once_with("/characters/12345/wallet/")
    assert result == 1000000.50


@pytest.mark.asyncio
async def test_get_wallet_transactions():
    from eve.esi.wallet import get_wallet_transactions
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value=[{"transaction_id": 1}])

    result = await get_wallet_transactions(mock_client)
    mock_client.get_cached.assert_called_once_with("/characters/12345/wallet/transactions/")


@pytest.mark.asyncio
async def test_get_wallet_journal():
    from eve.esi.wallet import get_wallet_journal
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value=[{"id": 1}])

    result = await get_wallet_journal(mock_client)
    mock_client.get_cached.assert_called_once_with("/characters/12345/wallet/journal/")
