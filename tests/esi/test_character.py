import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_character_info_calls_esi():
    from eve.esi.character import get_character_info
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value={"name": "Foo Bar", "corporation_id": 98765})

    result = await get_character_info(mock_client)

    mock_client.get_cached.assert_called_once_with("/characters/12345/")
    assert result["name"] == "Foo Bar"


@pytest.mark.asyncio
async def test_get_corporation_info_calls_esi():
    from eve.esi.character import get_corporation_info
    mock_client = AsyncMock()
    mock_client.get_cached = AsyncMock(return_value={"name": "Some Corp", "ticker": "CORP", "member_count": 42})

    result = await get_corporation_info(mock_client, 98765)

    mock_client.get_cached.assert_called_once_with("/corporations/98765/")
    assert result["ticker"] == "CORP"


@pytest.mark.asyncio
async def test_get_alliance_info_calls_esi():
    from eve.esi.character import get_alliance_info
    mock_client = AsyncMock()
    mock_client.get_cached = AsyncMock(return_value={"name": "Some Alliance", "ticker": "ALLY"})

    result = await get_alliance_info(mock_client, 111)

    mock_client.get_cached.assert_called_once_with("/alliances/111/")
    assert result["ticker"] == "ALLY"


@pytest.mark.asyncio
async def test_get_location_calls_esi():
    from eve.esi.character import get_location
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value={"solar_system_id": 30000142, "station_id": 60003760})

    result = await get_location(mock_client)

    mock_client.get_cached.assert_called_once_with("/characters/12345/location/")
    assert result["solar_system_id"] == 30000142


@pytest.mark.asyncio
async def test_get_ship_calls_esi():
    from eve.esi.character import get_ship
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value={"ship_item_id": 123456789, "ship_name": "My Rifter", "ship_type_id": 587})

    result = await get_ship(mock_client)

    mock_client.get_cached.assert_called_once_with("/characters/12345/ship/")
    assert result["ship_type_id"] == 587
