# tests/test_auth_flow.py
import pytest
from unittest.mock import patch, AsyncMock, MagicMock


def test_build_auth_url_contains_required_params():
    from eve.auth import build_auth_url
    url, verifier, state = build_auth_url(
        client_id="test_id",
        callback_url="http://localhost:8234/callback",
        scopes=["esi-assets.read_assets.v1"],
        sso_url="https://login.eveonline.com/v2/oauth",
    )
    assert "client_id=test_id" in url
    assert "response_type=code" in url
    assert "code_challenge" in url
    assert "esi-assets.read_assets.v1" in url
    assert len(verifier) > 0
    assert len(state) > 0


@pytest.mark.asyncio
async def test_exchange_code_for_token():
    from eve.auth import exchange_code_for_token
    mock_response = {
        "access_token": "access",
        "refresh_token": "refresh",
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

        token = await exchange_code_for_token(
            code="auth_code",
            verifier="pkce_verifier",
            client_id="test_id",
            client_secret="test_secret",
            token_url="https://login.eveonline.com/v2/oauth/token",
            callback_url="http://localhost:8234/callback",
        )
        assert token["access_token"] == "access"
        assert "expires_at" in token
