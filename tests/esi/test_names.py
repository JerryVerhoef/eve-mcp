import httpx
import pytest
import respx
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_resolve_returns_cached_names():
    """All IDs in Redis — no ESI call needed."""
    from eve.esi.names import NameResolver
    mock_redis = AsyncMock()

    cache = {
        "eve:name:34": "Tritanium",
        "eve:name:30000142": "Jita",
    }

    async def mock_mget(keys):
        return [cache.get(k) for k in keys]

    mock_redis.mget = mock_mget
    mock_redis.pipeline = MagicMock(return_value=MagicMock(execute=AsyncMock()))

    resolver = NameResolver(mock_redis)
    names = await resolver.resolve([34, 30000142])

    assert names[34] == "Tritanium"
    assert names[30000142] == "Jita"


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
    mock_pipeline.__aenter__ = AsyncMock(return_value=mock_pipeline)
    mock_pipeline.__aexit__ = AsyncMock(return_value=False)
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

    respx.post("https://esi.evetech.net/latest/universe/names/").mock(
        return_value=httpx.Response(200, json=[])
    )

    resolver = NameResolver(mock_redis)
    names = await resolver.resolve([99999999])

    assert names[99999999] == "99999999"


# ── Enrichment tests ───────────────────────────────────────────────────────────

def make_resolver(id_name_map: dict[int, str]) -> AsyncMock:
    mock = AsyncMock()
    mock.resolve = AsyncMock(return_value=id_name_map)
    return mock


@pytest.mark.asyncio
async def test_enrich_assets():
    from eve.esi.names import enrich_assets
    resolver = make_resolver({34: "Tritanium", 60003760: "Jita IV"})
    raw = [{"item_id": 1, "type_id": 34, "location_id": 60003760, "quantity": 100}]
    result = await enrich_assets(raw, resolver)
    assert result[0]["type_name"] == "Tritanium"
    assert result[0]["location_name"] == "Jita IV"
    assert result[0]["type_id"] == 34  # original preserved


@pytest.mark.asyncio
async def test_enrich_skills():
    from eve.esi.names import enrich_skills
    resolver = make_resolver({3300: "Spaceship Command"})
    raw = {
        "skills": [{"skill_id": 3300, "trained_skill_level": 5, "skillpoints_in_skill": 256000}],
        "total_sp": 256000,
        "unallocated_sp": 0,
    }
    result = await enrich_skills(raw, resolver)
    assert result["skills"][0]["skill_name"] == "Spaceship Command"
    assert result["total_sp"] == 256000  # top-level keys preserved


@pytest.mark.asyncio
async def test_enrich_skill_queue():
    from eve.esi.names import enrich_skill_queue
    resolver = make_resolver({3300: "Spaceship Command"})
    raw = [{"queue_position": 0, "skill_id": 3300, "finished_level": 4}]
    result = await enrich_skill_queue(raw, resolver)
    assert result[0]["skill_name"] == "Spaceship Command"


@pytest.mark.asyncio
async def test_enrich_wallet_transactions():
    from eve.esi.names import enrich_wallet_transactions
    resolver = make_resolver({34: "Tritanium", 60003760: "Jita IV", 90000001: "Some Buyer"})
    raw = [{"type_id": 34, "location_id": 60003760, "client_id": 90000001, "quantity": 1}]
    result = await enrich_wallet_transactions(raw, resolver)
    assert result[0]["type_name"] == "Tritanium"
    assert result[0]["location_name"] == "Jita IV"
    assert result[0]["client_name"] == "Some Buyer"


@pytest.mark.asyncio
async def test_enrich_wallet_journal():
    from eve.esi.names import enrich_wallet_journal
    resolver = make_resolver({111: "Alice", 222: "Bob"})
    raw = [{"first_party_id": 111, "second_party_id": 222, "amount": 1000.0, "ref_type": "market_transaction"}]
    result = await enrich_wallet_journal(raw, resolver)
    assert result[0]["first_party_name"] == "Alice"
    assert result[0]["second_party_name"] == "Bob"


@pytest.mark.asyncio
async def test_enrich_market_orders():
    from eve.esi.names import enrich_market_orders
    resolver = make_resolver({34: "Tritanium", 60003760: "Jita IV"})
    raw = [{"order_id": 1, "type_id": 34, "location_id": 60003760, "price": 5.5}]
    result = await enrich_market_orders(raw, resolver)
    assert result[0]["type_name"] == "Tritanium"
    assert result[0]["location_name"] == "Jita IV"


@pytest.mark.asyncio
async def test_enrich_mail_list():
    from eve.esi.names import enrich_mail_list
    resolver = make_resolver({90000001: "Alice", 90000002: "Bob"})
    raw = [
        {
            "mail_id": 1,
            "from": 90000001,
            "recipients": [{"recipient_id": 90000002, "recipient_type": "character"}],
            "subject": "Hello",
        }
    ]
    result = await enrich_mail_list(raw, resolver)
    assert result[0]["from_name"] == "Alice"
    assert result[0]["recipients"][0]["recipient_name"] == "Bob"


@pytest.mark.asyncio
async def test_enrich_notifications():
    from eve.esi.names import enrich_notifications
    resolver = make_resolver({90000001: "Alice"})
    raw = [{"notification_id": 1, "sender_id": 90000001, "type": "StructureUnderAttack"}]
    result = await enrich_notifications(raw, resolver)
    assert result[0]["sender_name"] == "Alice"


@pytest.mark.asyncio
async def test_enrich_assets_missing_fields():
    from eve.esi.names import enrich_assets
    resolver = make_resolver({})
    raw = [{"item_id": 1, "quantity": 5}]
    result = await enrich_assets(raw, resolver)
    assert "type_name" not in result[0]
    assert "location_name" not in result[0]
    assert result[0]["item_id"] == 1


@pytest.mark.asyncio
async def test_enrich_skills_empty():
    from eve.esi.names import enrich_skills
    resolver = make_resolver({})
    raw = {"skills": [], "total_sp": 0}
    result = await enrich_skills(raw, resolver)
    assert result["skills"] == []
    assert result["total_sp"] == 0


@pytest.mark.asyncio
async def test_enrich_wallet_transactions_missing_fields():
    from eve.esi.names import enrich_wallet_transactions
    resolver = make_resolver({})
    raw = [{"transaction_id": 1, "date": "2026-01-01"}]
    result = await enrich_wallet_transactions(raw, resolver)
    assert "type_name" not in result[0]
    assert "location_name" not in result[0]
    assert "client_name" not in result[0]


@pytest.mark.asyncio
async def test_enrich_mail_list_no_recipients_key():
    from eve.esi.names import enrich_mail_list
    resolver = make_resolver({90000001: "Alice"})
    raw = [{"mail_id": 1, "from": 90000001, "subject": "Hi"}]  # no recipients key
    result = await enrich_mail_list(raw, resolver)
    assert result[0]["from_name"] == "Alice"
    assert "recipients" not in result[0]  # must not add key that wasn't there


@pytest.mark.asyncio
async def test_enrich_character_overview():
    from eve.esi.names import enrich_character_overview
    resolver = make_resolver({
        30000142: "Jita",
        60003760: "Jita IV - Moon 4 - Caldari Navy Assembly Plant",
        587: "Rifter",
    })
    raw = {
        "character": {"id": 12345, "name": "Foo Bar", "security_status": 1.2, "title": None},
        "corporation": {"id": 98765, "name": "Some Corp", "ticker": "CORP", "member_count": 42},
        "alliance": None,
        "location": {"solar_system_id": 30000142, "station_id": 60003760},
        "ship": {"item_id": 123456789, "name": "My Rifter", "type_id": 587},
    }
    result = await enrich_character_overview(raw, resolver)
    assert result["location"]["solar_system_name"] == "Jita"
    assert result["location"]["station_name"] == "Jita IV - Moon 4 - Caldari Navy Assembly Plant"
    assert result["ship"]["type_name"] == "Rifter"
    assert result["character"]["name"] == "Foo Bar"  # unchanged


@pytest.mark.asyncio
async def test_enrich_character_overview_no_station():
    from eve.esi.names import enrich_character_overview
    resolver = make_resolver({30000142: "Jita", 587: "Rifter"})
    raw = {
        "character": {"id": 12345, "name": "Foo Bar", "security_status": 1.2, "title": None},
        "corporation": {"id": 98765, "name": "Some Corp", "ticker": "CORP", "member_count": 42},
        "alliance": None,
        "location": {"solar_system_id": 30000142},
        "ship": {"item_id": 123456789, "name": "My Rifter", "type_id": 587},
    }
    result = await enrich_character_overview(raw, resolver)
    assert result["location"]["solar_system_name"] == "Jita"
    assert "station_name" not in result["location"]
    assert result["ship"]["type_name"] == "Rifter"
