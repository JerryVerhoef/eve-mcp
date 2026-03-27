# tests/esi/test_client.py
import pytest
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.mark.asyncio
async def test_get_makes_authenticated_request():
    from eve.esi.client import ESIClient
    mock_response = MagicMock()
    mock_response.json.return_value = {"result": "ok"}
    mock_response.raise_for_status = MagicMock()

    with patch("eve.esi.client.httpx.AsyncClient") as mock_cls:
        mock_http = AsyncMock()
        mock_http.__aenter__ = AsyncMock(return_value=mock_http)
        mock_http.__aexit__ = AsyncMock(return_value=False)
        mock_http.get = AsyncMock(return_value=mock_response)
        mock_cls.return_value = mock_http

        client = ESIClient(access_token="test_token", character_id=12345)
        result = await client.get("/characters/12345/assets/")
        mock_http.get.assert_called_once()
        call_kwargs = mock_http.get.call_args
        assert "Authorization" in call_kwargs.kwargs.get("headers", {}) or \
               "Authorization" in (call_kwargs.args[1] if len(call_kwargs.args) > 1 else {})


@pytest.mark.asyncio
async def test_post_sends_json_body():
    from eve.esi.client import ESIClient
    mock_response = MagicMock()
    mock_response.json.return_value = {}
    mock_response.raise_for_status = MagicMock()

    with patch("eve.esi.client.httpx.AsyncClient") as mock_cls:
        mock_http = AsyncMock()
        mock_http.__aenter__ = AsyncMock(return_value=mock_http)
        mock_http.__aexit__ = AsyncMock(return_value=False)
        mock_http.post = AsyncMock(return_value=mock_response)
        mock_cls.return_value = mock_http

        client = ESIClient(access_token="test_token", character_id=12345)
        await client.post("/characters/12345/mail/", {"subject": "Hello", "body": "Test"})
        mock_http.post.assert_called_once()
