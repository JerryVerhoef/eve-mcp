import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_get_assets_calls_esi():
    from eve.esi.assets import get_assets
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value=[{"item_id": 1, "type_id": 34}])

    result = await get_assets(mock_client)
    mock_client.get_cached.assert_called_once_with("/characters/12345/assets/")
    assert result[0]["item_id"] == 1


@pytest.mark.asyncio
async def test_get_asset_locations_calls_esi():
    from eve.esi.assets import get_asset_locations
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.post = AsyncMock(return_value=[{"item_id": 1, "name": "Jita"}])

    result = await get_asset_locations(mock_client, [1, 2])
    mock_client.post.assert_called_once_with(
        "/characters/12345/assets/locations/",
        [1, 2],
    )
    assert result[0]["name"] == "Jita"
