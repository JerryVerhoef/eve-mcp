# Character Overview Design

**Date:** 2026-04-07

## Goal

Expose a single "character overview" endpoint in the MCP and REST API that returns public character info, corporation info, alliance info, current location, and current ship — all in one call.

## Architecture

A new `src/eve/esi/character.py` module holds five thin ESI functions. Enrichment (ID → name resolution) is added to `names.py`. A single route handler in `routes.py` and a single MCP tool in `server.py` orchestrate everything.

## ESI Calls

| Function | ESI endpoint | Auth required |
|---|---|---|
| `get_character_info(client)` | `GET /characters/{id}/` | no (public) |
| `get_corporation_info(client, corp_id)` | `GET /corporations/{corp_id}/` | no (public) |
| `get_alliance_info(client, alliance_id)` | `GET /alliances/{alliance_id}/` | no (public) |
| `get_location(client)` | `GET /characters/{id}/location/` | yes (`esi-location.read_location.v1`) |
| `get_ship(client)` | `GET /characters/{id}/ship/` | yes (`esi-location.read_ship_type.v1`) |

Both location scopes are already present in `.env`. All five functions use `get_cached()` — ESI's `Expires` header drives TTL naturally (short for location/ship, longer for corp/alliance).

## Call Sequencing

`get_character_info()` is called first to obtain `corporation_id` and `alliance_id`. Then calls 2–5 run in parallel via `asyncio.gather`. The alliance call is skipped if the character has no `alliance_id`.

## New File: `src/eve/esi/character.py`

```python
from eve.esi.client import ESIClient

async def get_character_info(client: ESIClient) -> dict: ...
async def get_corporation_info(client: ESIClient, corp_id: int) -> dict: ...
async def get_alliance_info(client: ESIClient, alliance_id: int) -> dict: ...
async def get_location(client: ESIClient) -> dict: ...
async def get_ship(client: ESIClient) -> dict: ...
```

## `names.py` Changes

New function `enrich_character_overview(raw, resolver)` resolves:
- `location.solar_system_id` → `solar_system_name`
- `location.station_id` → `station_name` (if present)
- `ship.type_id` → `type_name`

## Response Shape

```json
{
  "character": {
    "id": 12345,
    "name": "Foo Bar",
    "security_status": 1.2,
    "title": "Director"
  },
  "corporation": {
    "id": 98765,
    "name": "Some Corp",
    "ticker": "CORP",
    "member_count": 42
  },
  "alliance": {
    "id": 111,
    "name": "Some Alliance",
    "ticker": "ALLY"
  },
  "location": {
    "solar_system_id": 30000142,
    "solar_system_name": "Jita",
    "station_id": 60003760,
    "station_name": "Jita IV - Moon 4 - Caldari Navy Assembly Plant"
  },
  "ship": {
    "item_id": 123456789,
    "name": "My Rifter",
    "type_id": 587,
    "type_name": "Rifter"
  }
}
```

- `alliance` is `null` if the character has no alliance
- `station_id` / `station_name` are omitted if the character is in space (not docked)
- If docked in a player-owned structure, `structure_id` is returned instead of `station_id`. Structure names are not resolvable via the public ESI names endpoint, so `station_name` is omitted in that case. The raw `structure_id` is included in `location` as-is.

## `routes.py` Changes

New handler `get_character_overview(request)`:
1. `client = await get_client()`
2. `info = await character.get_character_info(client)`
3. Parallel: `asyncio.gather(get_corporation_info, get_alliance_info, get_location, get_ship)`
4. Return `enrich_character_overview(assembled, get_resolver())`

## `server.py` Changes

New MCP tool:
```python
@mcp.tool()
async def get_character_overview() -> dict:
    """Get character info, corporation, alliance, current location, and current ship."""
```

New REST route:
```
GET /api/character
```

Both delegate to `routes.get_character_overview`.
