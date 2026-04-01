# ESI Response Caching Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Cache all ESI GET responses in Redis using TTLs derived from ESI's own `Expires` response headers, reducing redundant calls to the EVE Online API.

**Architecture:** `ESIClient` gains a `_fetch()` internal method (returns raw `httpx.Response`) and a `get_cached()` public method (Redis-first, ESI fallback, writes back with TTL from `Expires` header). Each ESI module function explicitly opts in by calling `get_cached()` instead of `get()`. `get_client()` in `token_manager.py` passes the shared Redis client to `ESIClient` at construction.

**Tech Stack:** `httpx` (already present), `redis.asyncio` (already present), `email.utils.parsedate_to_datetime` (stdlib), `json` (stdlib).

---

### Task 1: Add `_fetch()` and `get_cached()` to ESIClient

**Files:**
- Modify: `src/eve/esi/client.py`
- Modify: `tests/esi/test_client.py`

The existing `get()` method currently makes the HTTP call and immediately unwraps `.json()`. We need to split this into two layers:
- `_fetch(path, params)` — makes the HTTP GET, calls `raise_for_status()`, returns the raw `httpx.Response`
- `get(path, params)` — thin wrapper: `return (await self._fetch(path, params)).json()`
- `get_cached(path, params)` — checks Redis, calls `_fetch()` on miss, caches with TTL from `Expires` header

Cache key format: `esi:{path}` — e.g. `esi:/characters/12345/assets/`.
TTL is computed as `int((parsedate_to_datetime(expires_header) - datetime.now(UTC)).total_seconds())`.
If Expires header is absent, malformed, or TTL ≤ 0: return data without caching.
If `self.redis` is None: `get_cached()` falls back to plain `_fetch()` with no caching.

**Step 1: Write failing tests**

Append to `tests/esi/test_client.py`:

```python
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
    """Expired Expires header — TTL ≤ 0, must not cache."""
    from eve.esi.client import ESIClient
    mock_redis = AsyncMock()
    mock_redis.get = AsyncMock(return_value=None)

    expires = make_expires(-60)  # already expired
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
```

**Step 2: Run tests to verify they fail**

```bash
cd /home/jerry/Development/personal/eve && python3 -m pytest tests/esi/test_client.py -k "cached" -v
```
Expected: FAIL — `ESIClient.__init__() got an unexpected keyword argument 'redis_client'`

**Step 3: Implement the changes in client.py**

Replace `src/eve/esi/client.py` entirely with:

```python
import json
import httpx
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


class ESIClient:
    def __init__(
        self,
        access_token: str,
        character_id: int,
        base_url: str = "https://esi.evetech.net/latest",
        redis_client=None,
    ):
        self.access_token = access_token
        self.character_id = character_id
        self.base_url = base_url.rstrip("/")
        self.redis = redis_client

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _fetch(self, path: str, params: dict | None = None) -> httpx.Response:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}{path}",
                headers=self._headers(),
                params=params or {},
            )
            response.raise_for_status()
            return response

    async def get(self, path: str, params: dict | None = None) -> dict | list:
        return (await self._fetch(path, params)).json()

    async def get_cached(self, path: str, params: dict | None = None) -> dict | list:
        key = f"esi:{path}"

        if self.redis is not None:
            cached = await self.redis.get(key)
            if cached is not None:
                return json.loads(cached)

        response = await self._fetch(path, params)
        data = response.json()

        if self.redis is not None:
            expires_header = response.headers.get("Expires")
            if expires_header:
                try:
                    ttl = int(
                        (parsedate_to_datetime(expires_header) - datetime.now(timezone.utc))
                        .total_seconds()
                    )
                    if ttl > 0:
                        await self.redis.setex(key, ttl, json.dumps(data))
                except Exception:
                    pass  # malformed header — skip caching

        return data

    async def post(self, path: str, body: dict) -> dict | list | None:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}{path}",
                headers=self._headers(),
                json=body,
            )
            response.raise_for_status()
            if response.content:
                return response.json()
            return None

    async def delete(self, path: str) -> None:
        async with httpx.AsyncClient() as client:
            response = await client.delete(
                f"{self.base_url}{path}",
                headers=self._headers(),
            )
            response.raise_for_status()
```

**Step 4: Run all client tests**

```bash
python3 -m pytest tests/esi/test_client.py -v
```
Expected: all PASS (existing tests + 5 new)

**Step 5: Run full suite to check no regressions**

```bash
python3 -m pytest tests/ -v 2>&1 | tail -5
```
Expected: all 44 existing tests + 5 new = 49 PASS

**Step 6: Commit**

```bash
git add src/eve/esi/client.py tests/esi/test_client.py
git commit -m "feat: add get_cached() to ESIClient with Redis caching and Expires TTL"
```

---

### Task 2: Pass Redis client to ESIClient via get_client()

**Files:**
- Modify: `src/eve/token_manager.py`
- Modify: `tests/test_token_manager.py`

`get_client()` constructs `ESIClient` at the end. We need it to also pass the shared Redis client. The Redis client lives on the `NameResolver` singleton in `eve.resolver`. We import `get_resolver` lazily (inside the function) to avoid module-level circular imports. If the resolver isn't initialized yet (shouldn't happen in normal flow), we catch `RuntimeError` and pass `redis_client=None`.

**Step 1: Write failing test**

Open `tests/test_token_manager.py` and append:

```python
@pytest.mark.asyncio
async def test_get_client_passes_redis_to_esi_client(tmp_path, monkeypatch):
    """get_client() passes the resolver's Redis client to ESIClient."""
    from unittest.mock import MagicMock, patch, AsyncMock
    import time

    token = {
        "access_token": "header." + __import__('base64').b64encode(
            __import__('json').dumps({"sub": "CHARACTER:EVE:999"}).encode()
        ).decode() + ".sig",
        "refresh_token": "r",
        "expires_at": time.time() + 3600,
        "character_id": 999,
    }
    token_file = tmp_path / "token.json"
    token_file.write_text(__import__('json').dumps(token))

    mock_redis = MagicMock()
    mock_resolver = MagicMock()
    mock_resolver.redis = mock_redis

    monkeypatch.setenv("EVE_CLIENT_ID", "cid")
    monkeypatch.setenv("EVE_CLIENT_SECRET", "csec")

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
```

**Step 2: Run test to verify it fails**

```bash
python3 -m pytest tests/test_token_manager.py::test_get_client_passes_redis_to_esi_client -v
```
Expected: FAIL — `assert client.redis is mock_redis` (redis is None)

**Step 3: Update get_client() in token_manager.py**

At the bottom of `get_client()`, just before `return ESIClient(...)`, add:

```python
    try:
        from eve.resolver import get_resolver
        redis = get_resolver().redis
    except RuntimeError:
        redis = None

    return ESIClient(
        access_token=token["access_token"],
        character_id=character_id,
        base_url=settings.esi_base_url,
        redis_client=redis,
    )
```

Remove the old bare `return ESIClient(...)` line.

**Step 4: Run test to verify it passes**

```bash
python3 -m pytest tests/test_token_manager.py::test_get_client_passes_redis_to_esi_client -v
```
Expected: PASS

**Step 5: Run full suite**

```bash
python3 -m pytest tests/ -v 2>&1 | tail -5
```
Expected: all 50 tests PASS

**Step 6: Commit**

```bash
git add src/eve/token_manager.py tests/test_token_manager.py
git commit -m "feat: pass Redis client to ESIClient in get_client()"
```

---

### Task 3: Switch all ESI module GET functions to get_cached()

**Files:**
- Modify: `src/eve/esi/assets.py`
- Modify: `src/eve/esi/skills.py`
- Modify: `src/eve/esi/wallet.py`
- Modify: `src/eve/esi/mail.py`
- Modify: `src/eve/esi/market.py`
- Modify: `tests/esi/test_assets.py`
- Modify: `tests/esi/test_skills.py`
- Modify: `tests/esi/test_wallet.py`
- Modify: `tests/esi/test_mail.py`
- Modify: `tests/esi/test_market.py`

10 functions change from `client.get(...)` to `client.get_cached(...)`. The existing tests assert `mock_client.get.assert_called_once_with(...)` — update each to assert `mock_client.get_cached.assert_called_once_with(...)` instead.

Functions that do NOT change (POST/DELETE): `get_asset_locations`, `send_mail`, `place_market_order`, `cancel_market_order`.

**Step 1: Update all 10 tests first (TDD)**

In each test file, find assertions like:
```python
mock_client.get.assert_called_once_with("/characters/12345/assets/")
```
Change `get` → `get_cached`:
```python
mock_client.get_cached.assert_called_once_with("/characters/12345/assets/")
```

Do this for every GET-based function test. Full list of changes:

`tests/esi/test_assets.py`: `test_get_assets_calls_esi` — change `.get` → `.get_cached`

`tests/esi/test_skills.py`: all GET tests — change `.get` → `.get_cached`

`tests/esi/test_wallet.py`: all GET tests — change `.get` → `.get_cached`

`tests/esi/test_mail.py`: `test_get_mail_list`, `test_get_mail`, `test_get_notifications` — change `.get` → `.get_cached`. Leave `test_send_mail` using `.post`.

`tests/esi/test_market.py`: `test_get_market_orders` — change `.get` → `.get_cached`. Leave `test_place_market_order` and `test_cancel_market_order` unchanged.

**Step 2: Run tests to verify they fail**

```bash
python3 -m pytest tests/esi/test_assets.py tests/esi/test_skills.py tests/esi/test_wallet.py tests/esi/test_mail.py tests/esi/test_market.py -v 2>&1 | grep FAILED
```
Expected: the updated GET tests fail (modules still call `.get`), POST/DELETE tests still pass.

**Step 3: Update all 5 ESI module files**

In each file, change every `client.get(` to `client.get_cached(` for GET-only functions.

`src/eve/esi/assets.py`:
```python
from eve.esi.client import ESIClient


async def get_assets(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/assets/")


async def get_asset_locations(client: ESIClient, item_ids: list[int]) -> list:
    return await client.post(f"/characters/{client.character_id}/assets/locations/", item_ids)
```

`src/eve/esi/skills.py`:
```python
from eve.esi.client import ESIClient


async def get_skills(client: ESIClient) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/skills/")


async def get_skill_queue(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/skillqueue/")
```

`src/eve/esi/wallet.py`:
```python
from eve.esi.client import ESIClient


async def get_wallet_balance(client: ESIClient) -> float:
    return await client.get_cached(f"/characters/{client.character_id}/wallet/")


async def get_wallet_transactions(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/wallet/transactions/")


async def get_wallet_journal(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/wallet/journal/")
```

`src/eve/esi/mail.py`:
```python
from eve.esi.client import ESIClient


async def get_mail_list(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/mail/")


async def get_mail(client: ESIClient, mail_id: int) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/mail/{mail_id}/")


async def send_mail(client: ESIClient, mail: dict) -> dict:
    return await client.post(f"/characters/{client.character_id}/mail/", mail)


async def get_notifications(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/notifications/")
```

`src/eve/esi/market.py`:
```python
from eve.esi.client import ESIClient


async def get_market_orders(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/orders/")


async def place_market_order(client: ESIClient, order: dict) -> dict:
    return await client.post(f"/characters/{client.character_id}/orders/", order)


async def cancel_market_order(client: ESIClient, order_id: int) -> None:
    await client.delete(f"/characters/{client.character_id}/orders/{order_id}/")
```

**Step 4: Run all ESI module tests**

```bash
python3 -m pytest tests/esi/ -v 2>&1 | tail -10
```
Expected: all PASS

**Step 5: Run full suite**

```bash
python3 -m pytest tests/ -v 2>&1 | tail -5
```
Expected: all tests PASS

**Step 6: Commit**

```bash
git add src/eve/esi/assets.py src/eve/esi/skills.py src/eve/esi/wallet.py \
        src/eve/esi/mail.py src/eve/esi/market.py \
        tests/esi/test_assets.py tests/esi/test_skills.py tests/esi/test_wallet.py \
        tests/esi/test_mail.py tests/esi/test_market.py
git commit -m "feat: use get_cached() in all ESI GET functions"
```
