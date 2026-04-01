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


import httpx
import json
import respx
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime


def make_expires(seconds_from_now: int) -> str:
    """Format an HTTP Expires header value."""
    dt = datetime.now(timezone.utc) + timedelta(seconds=seconds_from_now)
    return format_datetime(dt, usegmt=True)


@pytest.mark.asyncio
@respx.mock
async def test_get_cached_returns_cached_value_without_calling_esi():
    """Cache hit — ESI must not be called."""
    from eve.esi.client import ESIClient
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=json.dumps([{"item_id": 1}]))

    client = ESIClient(access_token="tok", character_id=123, redis_client=mock_redis)
    result = await client.get_cached("/characters/123/assets/")

    assert result == [{"item_id": 1}]
    mock_redis.get.assert_called_once_with("esi:/characters/123/assets/")
    assert len(respx.calls) == 0  # no HTTP call made


@pytest.mark.asyncio
@respx.mock
async def test_get_cached_fetches_and_caches_on_miss():
    """Cache miss — calls ESI, caches with TTL from Expires header."""
    from eve.esi.client import ESIClient
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)

    expires = make_expires(300)
    respx.get("https://esi.evetech.net/latest/characters/123/assets/").mock(
        return_value=httpx.Response(200, json=[{"item_id": 1}], headers={"Expires": expires})
    )

    client = ESIClient(access_token="tok", character_id=123, redis_client=mock_redis)
    result = await client.get_cached("/characters/123/assets/")

    assert result == [{"item_id": 1}]
    mock_redis.setex.assert_called_once()
    key, ttl, value = mock_redis.setex.call_args.args
    assert key == "esi:/characters/123/assets/"
    assert 290 <= ttl <= 300
    assert json.loads(value) == [{"item_id": 1}]


@pytest.mark.asyncio
@respx.mock
async def test_get_cached_skips_cache_when_no_expires_header():
    """No Expires header — data is returned but not cached."""
    from eve.esi.client import ESIClient
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)

    respx.get("https://esi.evetech.net/latest/characters/123/assets/").mock(
        return_value=httpx.Response(200, json=[{"item_id": 2}])
    )

    client = ESIClient(access_token="tok", character_id=123, redis_client=mock_redis)
    result = await client.get_cached("/characters/123/assets/")

    assert result == [{"item_id": 2}]
    mock_redis.setex.assert_not_called()


@pytest.mark.asyncio
@respx.mock
async def test_get_cached_skips_cache_when_expires_in_past():
    """Expired Expires header — TTL <= 0, must not cache."""
    from eve.esi.client import ESIClient
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)

    expires = make_expires(-60)
    respx.get("https://esi.evetech.net/latest/characters/123/assets/").mock(
        return_value=httpx.Response(200, json=[{"item_id": 3}], headers={"Expires": expires})
    )

    client = ESIClient(access_token="tok", character_id=123, redis_client=mock_redis)
    result = await client.get_cached("/characters/123/assets/")

    assert result == [{"item_id": 3}]
    mock_redis.setex.assert_not_called()


@pytest.mark.asyncio
@respx.mock
async def test_get_cached_without_redis_falls_back_to_esi():
    """No Redis client — always calls ESI, never caches."""
    from eve.esi.client import ESIClient

    respx.get("https://esi.evetech.net/latest/characters/123/assets/").mock(
        return_value=httpx.Response(200, json=[{"item_id": 4}])
    )

    client = ESIClient(access_token="tok", character_id=123)
    result = await client.get_cached("/characters/123/assets/")

    assert result == [{"item_id": 4}]
