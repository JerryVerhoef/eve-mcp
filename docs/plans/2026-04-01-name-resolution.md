# Name Resolution Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Enrich all MCP tool and REST API responses with human-readable names alongside EVE Online numeric IDs, using Redis caching to avoid redundant ESI lookups.

**Architecture:** A new `eve/esi/names.py` module provides a `NameResolver` class (backed by Redis) and per-domain enrichment functions. ESI modules stay pure. MCP tools and REST routes call the enrichment functions after fetching raw data. The resolver is a singleton initialized at server startup.

**Tech Stack:** `redis[asyncio]` for caching, `httpx` (already present) for the public ESI `/universe/names/` endpoint, `respx` (already present in dev deps) for HTTP mocking in tests.

---

### Task 1: Add Redis dependency and config setting

**Files:**
- Modify: `pyproject.toml`
- Modify: `src/eve/config.py`
- Test: `tests/test_config.py`

**Step 1: Write the failing test**

Open `tests/test_config.py` and add:

```python
def test_redis_url_default():
    from eve.config import Settings
    s = Settings(client_id="x", client_secret="y")
    assert s.redis_url == "redis://redis:6379"
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/test_config.py::test_redis_url_default -v
```
Expected: FAIL — `Settings` has no attribute `redis_url`

**Step 3: Add the setting to config.py**

In `src/eve/config.py`, add one line inside `Settings`:
```python
redis_url: str = "redis://redis:6379"
```
The env var will be `EVE_REDIS_URL` (due to `env_prefix = "EVE_"`).

**Step 4: Add `redis[asyncio]` to pyproject.toml**

In the `dependencies` list in `pyproject.toml`, add:
```
"redis[asyncio]>=5.0",
```

**Step 5: Run test to verify it passes**

```bash
pytest tests/test_config.py::test_redis_url_default -v
```
Expected: PASS

**Step 6: Commit**

```bash
git add pyproject.toml src/eve/config.py tests/test_config.py
git commit -m "feat: add Redis URL config setting and dependency"
```

---

### Task 2: Update docker-compose.yml

**Files:**
- Modify: `docker-compose.yml`

No automated tests for compose — verify manually after implementation.

**Step 1: Add the `internal` network and `redis` service, update `eve` service networks**

Replace `docker-compose.yml` with:

```yaml
services:
  eve:
    build: .
    stdin_open: true
    tty: true
    env_file: .env
    volumes:
      - ./tokens:/app/tokens
    networks:
      - traefik
      - internal
      - private-internal
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.eve.rule=Host(`eve.localhost`)"
      - "traefik.http.routers.eve.entrypoints=web"
      - "traefik.http.services.eve.loadbalancer.server.port=8000"
      - "traefik.http.middlewares.eve.redirectscheme.scheme=https"

  redis:
    image: redis:7-alpine
    networks:
      - internal
    restart: unless-stopped

networks:
  internal:
    driver: bridge
  private-internal:
    external: true
  traefik:
    external: true
    name: local-development_2solar-network
```

**Step 2: Commit**

```bash
git add docker-compose.yml
git commit -m "feat: add Redis service and internal network to docker-compose"
```

---

### Task 3: Create NameResolver with tests

**Files:**
- Create: `src/eve/esi/names.py`
- Create: `tests/esi/test_names.py`

The public ESI endpoint `POST https://esi.evetech.net/latest/universe/names/` accepts up to 1000 integer IDs and returns `[{"id": N, "name": "...", "category": "..."}]`. It does NOT support structure IDs (>= 1,000,000,000,000) — those fall back to `str(id)`.

Redis keys use the pattern `eve:name:{id}`. Values are stored as plain strings with a 24-hour TTL (86400 seconds).

**Step 1: Write failing tests**

Create `tests/esi/test_names.py`:

```python
import httpx
import pytest
import respx
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_resolve_returns_cached_names():
    """All IDs in Redis — no ESI call needed."""
    from eve.esi.names import NameResolver
    mock_redis = AsyncMock()
    mock_redis.mget = AsyncMock(return_value=[b"Tritanium", b"Jita"])
    mock_redis.pipeline = MagicMock(return_value=AsyncMock())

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
    mock_pipeline = AsyncMock()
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
    await mock_pipeline.execute()


@pytest.mark.asyncio
async def test_resolve_structure_ids_fallback_to_str():
    """Structure IDs (>= 1_000_000_000_000) are not sent to ESI — fall back to str(id)."""
    from eve.esi.names import NameResolver
    mock_redis = AsyncMock()
    mock_redis.mget = AsyncMock(return_value=[None])
    mock_redis.pipeline = MagicMock(return_value=AsyncMock())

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
    mock_redis.pipeline = MagicMock(return_value=AsyncMock())

    respx.post("https://esi.evetech.net/latest/universe/names/").mock(
        return_value=httpx.Response(200, json=[])
    )

    resolver = NameResolver(mock_redis)
    names = await resolver.resolve([99999999])

    assert names[99999999] == "99999999"
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/esi/test_names.py -v
```
Expected: FAIL — `cannot import name 'NameResolver' from 'eve.esi.names'`

**Step 3: Implement NameResolver in names.py**

Create `src/eve/esi/names.py`:

```python
import httpx
import redis.asyncio as aioredis

_ESI_NAMES_URL = "https://esi.evetech.net/latest/universe/names/"
_STRUCTURE_ID_THRESHOLD = 1_000_000_000_000
_CACHE_TTL = 86400  # 24 hours


class NameResolver:
    def __init__(self, redis_client: aioredis.Redis):
        self.redis = redis_client

    async def resolve(self, ids: list[int]) -> dict[int, str]:
        if not ids:
            return {}

        unique_ids = list(set(ids))
        keys = [f"eve:name:{id_}" for id_ in unique_ids]
        cached_values = await self.redis.mget(keys)

        names: dict[int, str] = {}
        misses: list[int] = []
        for id_, value in zip(unique_ids, cached_values):
            if value is not None:
                names[id_] = value.decode()
            else:
                misses.append(id_)

        if misses:
            normal_ids = [id_ for id_ in misses if id_ < _STRUCTURE_ID_THRESHOLD]
            structure_ids = [id_ for id_ in misses if id_ >= _STRUCTURE_ID_THRESHOLD]

            fetched: dict[int, str] = {}
            if normal_ids:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        _ESI_NAMES_URL,
                        json=normal_ids,
                        headers={"Content-Type": "application/json"},
                    )
                    if response.status_code == 200:
                        for item in response.json():
                            fetched[item["id"]] = item["name"]

            # Fall back unresolvable and structure IDs to str(id)
            for id_ in misses:
                if id_ not in fetched:
                    fetched[id_] = str(id_)

            # Cache all fetched names
            pipe = self.redis.pipeline()
            for id_, name in fetched.items():
                pipe.setex(f"eve:name:{id_}", _CACHE_TTL, name)
            await pipe.execute()

            names.update(fetched)

        return names
```

**Step 4: Run tests to verify they pass**

```bash
pytest tests/esi/test_names.py -v
```
Expected: all 5 PASS

**Step 5: Commit**

```bash
git add src/eve/esi/names.py tests/esi/test_names.py
git commit -m "feat: add NameResolver with Redis caching and ESI fallback"
```

---

### Task 4: Create enrichment functions with tests

**Files:**
- Modify: `src/eve/esi/names.py`
- Modify: `tests/esi/test_names.py`

Each enrichment function:
1. Collects all relevant IDs from the dataset in one pass
2. Calls `resolver.resolve()` once (single batch)
3. Returns a new list/dict with `*_name` fields added alongside existing `*_id` fields

**Step 1: Write failing tests**

Append to `tests/esi/test_names.py`:

```python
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
```

**Step 2: Run tests to verify they fail**

```bash
pytest tests/esi/test_names.py -k "enrich" -v
```
Expected: FAIL — import errors for each enrichment function

**Step 3: Add enrichment functions to names.py**

Append to `src/eve/esi/names.py`:

```python
async def enrich_assets(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        if "type_id" in item:
            ids.append(item["type_id"])
        if "location_id" in item:
            ids.append(item["location_id"])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "type_id" in item:
            enriched["type_name"] = names.get(item["type_id"], str(item["type_id"]))
        if "location_id" in item:
            enriched["location_name"] = names.get(item["location_id"], str(item["location_id"]))
        result.append(enriched)
    return result


async def enrich_skills(data: dict, resolver: NameResolver) -> dict:
    ids = [s["skill_id"] for s in data.get("skills", []) if "skill_id" in s]
    names = await resolver.resolve(ids)
    enriched_skills = []
    for skill in data.get("skills", []):
        s = dict(skill)
        if "skill_id" in s:
            s["skill_name"] = names.get(s["skill_id"], str(s["skill_id"]))
        enriched_skills.append(s)
    return {**data, "skills": enriched_skills}


async def enrich_skill_queue(data: list, resolver: NameResolver) -> list:
    ids = [item["skill_id"] for item in data if "skill_id" in item]
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "skill_id" in item:
            enriched["skill_name"] = names.get(item["skill_id"], str(item["skill_id"]))
        result.append(enriched)
    return result


async def enrich_wallet_transactions(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        for field in ("type_id", "location_id", "client_id"):
            if field in item:
                ids.append(item[field])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "type_id" in item:
            enriched["type_name"] = names.get(item["type_id"], str(item["type_id"]))
        if "location_id" in item:
            enriched["location_name"] = names.get(item["location_id"], str(item["location_id"]))
        if "client_id" in item:
            enriched["client_name"] = names.get(item["client_id"], str(item["client_id"]))
        result.append(enriched)
    return result


async def enrich_wallet_journal(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        for field in ("first_party_id", "second_party_id"):
            if field in item:
                ids.append(item[field])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "first_party_id" in item:
            enriched["first_party_name"] = names.get(item["first_party_id"], str(item["first_party_id"]))
        if "second_party_id" in item:
            enriched["second_party_name"] = names.get(item["second_party_id"], str(item["second_party_id"]))
        result.append(enriched)
    return result


async def enrich_market_orders(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        for field in ("type_id", "location_id"):
            if field in item:
                ids.append(item[field])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "type_id" in item:
            enriched["type_name"] = names.get(item["type_id"], str(item["type_id"]))
        if "location_id" in item:
            enriched["location_name"] = names.get(item["location_id"], str(item["location_id"]))
        result.append(enriched)
    return result


async def enrich_mail_list(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        if "from" in item:
            ids.append(item["from"])
        for r in item.get("recipients", []):
            if "recipient_id" in r:
                ids.append(r["recipient_id"])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "from" in item:
            enriched["from_name"] = names.get(item["from"], str(item["from"]))
        enriched["recipients"] = [
            {**r, "recipient_name": names.get(r["recipient_id"], str(r["recipient_id"]))}
            if "recipient_id" in r else r
            for r in item.get("recipients", [])
        ]
        result.append(enriched)
    return result


async def enrich_notifications(data: list, resolver: NameResolver) -> list:
    ids = [item["sender_id"] for item in data if "sender_id" in item]
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "sender_id" in item:
            enriched["sender_name"] = names.get(item["sender_id"], str(item["sender_id"]))
        result.append(enriched)
    return result
```

**Step 4: Run all names tests**

```bash
pytest tests/esi/test_names.py -v
```
Expected: all PASS

**Step 5: Commit**

```bash
git add src/eve/esi/names.py tests/esi/test_names.py
git commit -m "feat: add enrichment functions for all ESI domains"
```

---

### Task 5: Initialize NameResolver singleton in server.py

**Files:**
- Modify: `src/eve/server.py`

**Step 1: Update the lifespan and add get_resolver()**

In `src/eve/server.py`, add the following imports at the top:

```python
import redis.asyncio as aioredis
from eve.esi.names import NameResolver
```

Add the singleton variable after `_pending_auth`:
```python
_resolver: NameResolver | None = None


def get_resolver() -> NameResolver:
    assert _resolver is not None, "NameResolver not initialized"
    return _resolver
```

Replace the `lifespan` function with:

```python
@asynccontextmanager
async def lifespan(app):
    global _resolver
    from eve.auth import load_token, build_auth_url
    from eve.config import get_settings
    settings = get_settings()

    redis_client = aioredis.from_url(settings.redis_url)
    _resolver = NameResolver(redis_client)

    if load_token(settings.token_path) is None:
        url, verifier, state = build_auth_url(
            settings.client_id, settings.callback_url, settings.scope_list, settings.eve_sso_url
        )
        _pending_auth["verifier"] = verifier
        _pending_auth["state"] = state
        print(f"\nOpen this URL in your browser to log in:\n\n  {url}\n")
        webbrowser.open(url)
    else:
        _auth_done.set()
    yield
    await redis_client.aclose()
```

**Step 2: Verify the server still imports cleanly**

```bash
python -c "from eve.server import get_resolver; print('ok')"
```
Expected: `ok`

**Step 3: Commit**

```bash
git add src/eve/server.py
git commit -m "feat: initialize NameResolver singleton in server lifespan"
```

---

### Task 6: Wire enrichment into MCP tools (server.py)

**Files:**
- Modify: `src/eve/server.py`

Update each MCP tool to call the appropriate enrichment function. Write operations (`send_mail`, `place_market_order`, `cancel_market_order`) are unchanged.

**Step 1: Add enrichment imports to server.py**

Add to the imports block in `src/eve/server.py`:

```python
from eve.esi.names import (
    enrich_assets,
    enrich_skills,
    enrich_skill_queue,
    enrich_wallet_transactions,
    enrich_wallet_journal,
    enrich_market_orders,
    enrich_mail_list,
    enrich_notifications,
)
```

**Step 2: Update each MCP tool**

Replace the tool bodies as follows (write operations are unchanged):

```python
@mcp.tool()
async def get_assets() -> list:
    """Get all assets owned by your character."""
    client = await get_client()
    return await enrich_assets(await assets.get_assets(client), get_resolver())


@mcp.tool()
async def get_skills() -> dict:
    """Get all trained skills and total skill points."""
    client = await get_client()
    return await enrich_skills(await skills.get_skills(client), get_resolver())


@mcp.tool()
async def get_skill_queue() -> list:
    """Get the current skill training queue."""
    client = await get_client()
    return await enrich_skill_queue(await skills.get_skill_queue(client), get_resolver())


@mcp.tool()
async def get_wallet_transactions() -> list:
    """Get recent market transaction history."""
    client = await get_client()
    return await enrich_wallet_transactions(await wallet.get_wallet_transactions(client), get_resolver())


@mcp.tool()
async def get_wallet_journal() -> list:
    """Get wallet journal entries."""
    client = await get_client()
    return await enrich_wallet_journal(await wallet.get_wallet_journal(client), get_resolver())


@mcp.tool()
async def get_mail_list() -> list:
    """Get inbox mail list."""
    client = await get_client()
    return await enrich_mail_list(await mail.get_mail_list(client), get_resolver())


@mcp.tool()
async def get_notifications() -> list:
    """Get character notifications."""
    client = await get_client()
    return await enrich_notifications(await mail.get_notifications(client), get_resolver())


@mcp.tool()
async def get_market_orders() -> list:
    """Get active buy and sell market orders."""
    client = await get_client()
    return await enrich_market_orders(await market.get_market_orders(client), get_resolver())
```

`get_wallet_balance`, `get_asset_locations`, `get_mail`, `send_mail`, `place_market_order`, `cancel_market_order` are **unchanged**.

**Step 3: Run existing tests to check nothing broke**

```bash
pytest tests/ -v
```
Expected: all previously passing tests still PASS

**Step 4: Commit**

```bash
git add src/eve/server.py
git commit -m "feat: enrich MCP tool responses with ESI names"
```

---

### Task 7: Wire enrichment into REST routes (routes.py)

**Files:**
- Modify: `src/eve/routes.py`

**Step 1: Add imports to routes.py**

Add at the top of `src/eve/routes.py`:

```python
from eve.esi.names import (
    enrich_assets,
    enrich_skills,
    enrich_skill_queue,
    enrich_wallet_transactions,
    enrich_wallet_journal,
    enrich_market_orders,
    enrich_mail_list,
    enrich_notifications,
)
from eve.server import get_resolver
```

**Step 2: Update each route handler**

Replace read-route bodies as follows:

```python
async def get_assets(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_assets(await assets.get_assets(client), get_resolver()))


async def get_skills(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_skills(await skills.get_skills(client), get_resolver()))


async def get_skill_queue(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_skill_queue(await skills.get_skill_queue(client), get_resolver()))


async def get_wallet_transactions(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_wallet_transactions(await wallet.get_wallet_transactions(client), get_resolver()))


async def get_wallet_journal(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_wallet_journal(await wallet.get_wallet_journal(client), get_resolver()))


async def get_mail_list(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_mail_list(await mail.get_mail_list(client), get_resolver()))


async def get_notifications(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_notifications(await mail.get_notifications(client), get_resolver()))


async def get_market_orders(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_market_orders(await market.get_market_orders(client), get_resolver()))
```

`status`, `post_asset_locations`, `get_wallet_balance`, `get_mail`, `post_send_mail`, `post_place_market_order`, `delete_cancel_market_order` are **unchanged**.

**Step 3: Run all tests**

```bash
pytest tests/ -v
```
Expected: all PASS

**Step 4: Commit**

```bash
git add src/eve/routes.py
git commit -m "feat: enrich REST API responses with ESI names"
```

---

### Task 8: Install dependencies and smoke-test locally

**Step 1: Rebuild the Docker image and start services**

```bash
docker compose build && docker compose up
```

**Step 2: Verify Redis is reachable from the eve container**

```bash
docker compose exec eve python -c "
import asyncio, redis.asyncio as r
async def check():
    client = r.from_url('redis://redis:6379')
    await client.ping()
    print('Redis OK')
    await client.aclose()
asyncio.run(check())
"
```
Expected: `Redis OK`

**Step 3: Verify name resolution works end-to-end**

Hit any read endpoint and confirm `*_name` fields appear:

```bash
curl http://eve.localhost/api/skills | python -m json.tool | grep skill_name
```
Expected: lines like `"skill_name": "Spaceship Command"`

**Step 4: Commit is not needed — this was a verification step only.**
