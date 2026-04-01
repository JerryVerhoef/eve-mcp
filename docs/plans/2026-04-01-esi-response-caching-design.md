# ESI Response Caching Design

**Date:** 2026-04-01

## Goal

Cache all ESI API GET responses in Redis using TTLs derived from the ESI `Expires` response header, reducing redundant calls to the EVE ESI API.

## Architecture

Caching is **explicit** — each ESI module function opts in by calling `client.get_cached()` instead of `client.get()`. Functions that should not be cached (or where the caller wants to override) continue using `client.get()` unchanged.

The `ESIClient` owns the cache logic because it already owns the HTTP response and has natural access to response headers.

## ESIClient Changes (`src/eve/esi/client.py`)

**Constructor:** gains optional `redis_client: Redis | None = None`, stored as `self.redis`.

**New internal method `_fetch(path, params)`:** makes the raw `httpx` GET request and returns the `httpx.Response` object. Both `get()` and `get_cached()` delegate to this.

**New method `get_cached(path, params)`:**
1. If Redis available: check `esi:{path}` key — return `json.loads(cached)` on hit
2. On miss: call `_fetch()`, extract JSON
3. Parse `Expires` response header with `email.utils.parsedate_to_datetime` (stdlib)
4. Compute `ttl = int((expires_dt - datetime.now(UTC)).total_seconds())`
5. If `ttl > 0` and Redis available: `setex(f"esi:{path}", ttl, json.dumps(data))`
6. Return data

If `Expires` header is absent, malformed, or TTL ≤ 0: return data without caching.

**Cache key format:** `esi:{path}` — e.g. `esi:/characters/12345/assets/`. Character ID is embedded in the ESI path, so keys are naturally per-character.

## token_manager Changes (`src/eve/token_manager.py`)

`get_client()` lazily imports `get_resolver()` to pass the shared Redis client to `ESIClient`:

```python
try:
    from eve.resolver import get_resolver
    redis = get_resolver().redis
except RuntimeError:
    redis = None
return ESIClient(..., redis_client=redis)
```

No circular imports — `eve.resolver` does not import `eve.token_manager`.

## ESI Module Changes

Each `client.get(...)` call becomes `client.get_cached(...)` in these 10 functions:

| File | Functions |
|---|---|
| `assets.py` | `get_assets` |
| `skills.py` | `get_skills`, `get_skill_queue` |
| `wallet.py` | `get_wallet_balance`, `get_wallet_transactions`, `get_wallet_journal` |
| `mail.py` | `get_mail_list`, `get_mail`, `get_notifications` |
| `market.py` | `get_market_orders` |

Write operations (`get_asset_locations`, `send_mail`, `place_market_order`, `cancel_market_order`) remain on `client.post()`/`client.delete()` — unchanged.

## Overriding Caching

To skip caching for a specific call: use `client.get(path)` instead of `client.get_cached(path)`. No other changes needed.

## Dependencies

No new dependencies — `json` and `email.utils.parsedate_to_datetime` are stdlib.
