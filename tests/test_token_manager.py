import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import time


@pytest.mark.asyncio
async def test_get_client_loads_valid_token():
    from eve.token_manager import get_client

    valid_token = {
        "access_token": "valid_access",
        "refresh_token": "valid_refresh",
        "expires_at": time.time() + 600,
        "character_id": 12345,
    }

    with patch("eve.token_manager.load_token", return_value=valid_token), \
         patch("eve.token_manager.get_settings") as mock_settings:
        mock_settings.return_value.token_path = "tokens/token.json"
        mock_settings.return_value.client_id = "id"
        mock_settings.return_value.client_secret = "secret"
        mock_settings.return_value.eve_sso_url = "https://login.eveonline.com/v2/oauth"
        mock_settings.return_value.esi_base_url = "https://esi.evetech.net/latest"

        client = await get_client()
        assert client.access_token == "valid_access"
        assert client.character_id == 12345
        assert client.redis is None


@pytest.mark.asyncio
async def test_get_client_refreshes_expired_token():
    from eve.token_manager import get_client

    expired_token = {
        "access_token": "old_access",
        "refresh_token": "old_refresh",
        "expires_at": time.time() - 10,
        "character_id": 12345,
    }
    refreshed_token = {
        "access_token": "new_access",
        "refresh_token": "new_refresh",
        "expires_at": time.time() + 1199,
        "character_id": 12345,
    }

    with patch("eve.token_manager.load_token", return_value=expired_token), \
         patch("eve.token_manager.refresh_access_token", AsyncMock(return_value=refreshed_token)), \
         patch("eve.token_manager.save_token") as mock_save, \
         patch("eve.token_manager.get_settings") as mock_settings:
        mock_settings.return_value.token_path = "tokens/token.json"
        mock_settings.return_value.client_id = "id"
        mock_settings.return_value.client_secret = "secret"
        mock_settings.return_value.eve_sso_url = "https://login.eveonline.com/v2/oauth"
        mock_settings.return_value.esi_base_url = "https://esi.evetech.net/latest"

        client = await get_client()
        assert client.access_token == "new_access"
        mock_save.assert_called_once()
        assert client.redis is None


@pytest.mark.asyncio
async def test_get_client_passes_redis_to_esi_client(tmp_path, monkeypatch):
    """get_client() passes the resolver's Redis client to ESIClient."""
    import json, time, base64
    from unittest.mock import MagicMock, patch

    payload = base64.b64encode(json.dumps({"sub": "CHARACTER:EVE:999"}).encode()).decode()
    token = {
        "access_token": f"header.{payload}.sig",
        "refresh_token": "r",
        "expires_at": time.time() + 3600,
        "character_id": 999,
    }
    token_file = tmp_path / "token.json"
    token_file.write_text(json.dumps(token))

    mock_redis = MagicMock()
    mock_resolver = MagicMock()
    mock_resolver.redis = mock_redis

    monkeypatch.setenv("EVE_CLIENT_ID", "cid")
    monkeypatch.setenv("EVE_CLIENT_SECRET", "csec")

    # Patch on the source module because get_resolver is lazily imported
    # inside get_client() — it has no module-level binding in token_manager.
    with patch("eve.token_manager.get_settings") as mock_settings, \
         patch("eve.resolver.get_resolver", return_value=mock_resolver):
        settings = MagicMock()
        settings.token_path = str(token_file)
        settings.client_id = "cid"
        settings.client_secret = "csec"
        settings.esi_base_url = "https://esi.evetech.net/latest"
        mock_settings.return_value = settings

        from eve.token_manager import get_client
        client = await get_client()
        assert client.redis is mock_redis
