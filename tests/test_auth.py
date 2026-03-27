# tests/test_auth.py
import pytest
import json
import time
from pathlib import Path
from unittest.mock import patch, AsyncMock
import httpx


def test_token_is_expired_when_past_expiry():
    from eve.auth import is_token_expired
    expired_token = {"expires_at": time.time() - 10}
    assert is_token_expired(expired_token) is True


def test_token_is_not_expired_when_future_expiry():
    from eve.auth import is_token_expired
    valid_token = {"expires_at": time.time() + 300}
    assert is_token_expired(valid_token) is False


def test_save_and_load_token(tmp_path):
    from eve.auth import save_token, load_token
    token = {"access_token": "abc", "refresh_token": "xyz", "expires_at": 9999999999.0}
    path = tmp_path / "token.json"
    save_token(token, str(path))
    loaded = load_token(str(path))
    assert loaded["access_token"] == "abc"


def test_load_token_returns_none_when_missing(tmp_path):
    from eve.auth import load_token
    result = load_token(str(tmp_path / "nonexistent.json"))
    assert result is None


@pytest.mark.asyncio
async def test_refresh_token_updates_access_token():
    from eve.auth import refresh_access_token
    mock_response = {
        "access_token": "new_access",
        "refresh_token": "new_refresh",
        "expires_in": 1199,
    }
    with patch("eve.auth.httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = AsyncMock(return_value=AsyncMock(
            json=lambda: mock_response,
            raise_for_status=lambda: None,
        ))
        mock_client_class.return_value = mock_client

        token = await refresh_access_token("old_refresh", "client_id", "client_secret", "https://login.eveonline.com/v2/oauth/token")
        assert token["access_token"] == "new_access"
        assert "expires_at" in token
