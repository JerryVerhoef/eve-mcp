import httpx
import pytest
import respx
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_resolve_returns_cached_names():
    """All IDs in Redis — no ESI call needed."""
    from eve.esi.names import NameResolver
    mock_redis = AsyncMock()
    mock_redis.mget = AsyncMock(return_value=[b"Tritanium"])
    mock_pipeline = MagicMock()
    mock_pipeline.execute = AsyncMock()
    mock_redis.pipeline = MagicMock(return_value=mock_pipeline)

    resolver = NameResolver(mock_redis)
    names = await resolver.resolve([34])

    assert names[34] == "Tritanium"


@pytest.mark.asyncio
async def test_resolve_empty_returns_empty():
    from eve.esi.names import NameResolver
    mock_redis = AsyncMock()
    resolver = NameResolver(mock_redis)
    assert await resolver.resolve([]) == {}


@pytest.mark.asyncio
@respx.mock
async def test_resolve_fetches_cache_misses_from_esi():
    """Cache miss → ESI fetch → write back to Redis."""
    from eve.esi.names import NameResolver
    mock_redis = AsyncMock()
    mock_redis.mget = AsyncMock(return_value=[None])
    mock_pipeline = MagicMock()
    mock_pipeline.execute = AsyncMock()
    mock_redis.pipeline = MagicMock(return_value=mock_pipeline)

    respx.post("https://esi.evetech.net/latest/universe/names/").mock(
        return_value=httpx.Response(
            200, json=[{"id": 34, "name": "Tritanium", "category": "inventory_type"}]
        )
    )

    resolver = NameResolver(mock_redis)
    names = await resolver.resolve([34])

    assert names[34] == "Tritanium"
    mock_pipeline.setex.assert_called_once_with("eve:name:34", 86400, "Tritanium")
    mock_pipeline.execute.assert_called_once()


@pytest.mark.asyncio
async def test_resolve_structure_ids_fallback_to_str():
    """Structure IDs (>= 1_000_000_000_000) are not sent to ESI — fall back to str(id)."""
    from eve.esi.names import NameResolver
    mock_redis = AsyncMock()
    mock_redis.mget = AsyncMock(return_value=[None])
    mock_pipeline = MagicMock()
    mock_pipeline.execute = AsyncMock()
    mock_redis.pipeline = MagicMock(return_value=mock_pipeline)

    resolver = NameResolver(mock_redis)
    names = await resolver.resolve([1_000_000_000_001])

    assert names[1_000_000_000_001] == "1000000000001"


@pytest.mark.asyncio
@respx.mock
async def test_resolve_unresolvable_id_falls_back_to_str():
    """IDs not returned by ESI fall back to str(id)."""
    from eve.esi.names import NameResolver
    mock_redis = AsyncMock()
    mock_redis.mget = AsyncMock(return_value=[None])
    mock_pipeline = MagicMock()
    mock_pipeline.execute = AsyncMock()
    mock_redis.pipeline = MagicMock(return_value=mock_pipeline)

    respx.post("https://esi.evetech.net/latest/universe/names/").mock(
        return_value=httpx.Response(200, json=[])
    )

    resolver = NameResolver(mock_redis)
    names = await resolver.resolve([99999999])

    assert names[99999999] == "99999999"
