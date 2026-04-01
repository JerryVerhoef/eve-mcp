# Name Resolution Design

**Date:** 2026-04-01

## Goal

All MCP tools and REST API endpoints should return human-readable names alongside EVE Online IDs (item types, skills, locations, characters, etc.) rather than raw numeric IDs alone.

## Architecture

### Approach

ESI modules remain pure data-fetching layers. Name resolution and enrichment live in a new `eve/esi/names.py` module. MCP tools and REST routes call ESI modules to get raw data, then pass it through the appropriate enrichment function before returning.

### Components

**`eve/esi/names.py`**
- `NameResolver` class: holds an async Redis client, resolves IDs with Redis-first caching
- Per-domain enrichment functions: `enrich_assets`, `enrich_skills`, `enrich_wallet_transactions`, `enrich_wallet_journal`, `enrich_market_orders`, `enrich_mail_list`, `enrich_notifications`

**`NameResolver.resolve(ids) -> dict[int, str]`**
1. Batch-fetch all IDs from Redis (`MGET`)
2. For cache misses, call public `POST /universe/names/` on ESI
3. For structure IDs (> 1,000,000,000,000) not resolved by step 2, fall back to authenticated `GET /universe/structures/{id}/`
4. Write resolved names to Redis with 24h TTL
5. Return `{id: name}` — unresolvable IDs fall back to `str(id)`

**Enrichment functions**
Each function collects all relevant IDs from the dataset, calls `resolver.resolve()` once as a single batch, then annotates each record with `*_name` fields alongside the existing `*_id` fields.

| Function | Fields resolved |
|---|---|
| `enrich_assets` | `type_id` → `type_name`, `location_id` → `location_name` |
| `enrich_skills` | `skill_id` → `skill_name` (skills list + queue) |
| `enrich_wallet_transactions` | `type_id` → `type_name`, `location_id` → `location_name`, `client_id` → `client_name` |
| `enrich_wallet_journal` | `first_party_id` → `first_party_name`, `second_party_id` → `second_party_name` |
| `enrich_market_orders` | `type_id` → `type_name`, `location_id` → `location_name` |
| `enrich_mail_list` | `from` → `from_name`, recipient IDs → names |
| `enrich_notifications` | `sender_id` → `sender_name` |

Write operations (`send_mail`, `place_market_order`, `cancel_market_order`) are not enriched.
`get_asset_locations` returns coordinate data, not ID records — not enriched.

### Singleton pattern

`get_resolver()` in `server.py` follows the same pattern as `get_client()` — a module-level singleton initialized at lifespan startup.

## Redis

- Service: `redis:7-alpine`, no exposed ports
- Network: new `internal` bridge network (local to this compose stack)
- `eve` service joins: `traefik`, `internal`, `private-internal`
- Redis only joins: `internal`
- Config: `REDIS_URL` setting, default `redis://redis:6379`
- Cache TTL: 24 hours

## Dependencies

- Add `redis[asyncio]` to `pyproject.toml`

## Config changes

- `config.py`: add `REDIS_URL: str = "redis://redis:6379"`
