# Character Overview Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a single `/api/character` REST endpoint and `get_character_overview` MCP tool that returns character info, corporation info, alliance info, current location, and current ship in one call.

**Architecture:** New `src/eve/esi/character.py` module holds five thin ESI functions following the existing pattern. `names.py` gains `enrich_character_overview()`. A route handler in `routes.py` orchestrates the calls (fetching character info first, then parallelizing the rest), and `server.py` wires up the MCP tool and REST route.

**Tech Stack:** Python asyncio, httpx (via ESIClient), FastMCP, pytest, respx

---

## File Map

| Action | File | What changes |
|---|---|---|
| Create | `src/eve/esi/character.py` | Five ESI functions |
| Modify | `src/eve/esi/names.py` | Add `enrich_character_overview()` |
| Modify | `src/eve/routes.py` | Add `get_character_overview()` handler |
| Modify | `src/eve/server.py` | Add MCP tool + REST route |
| Create | `tests/esi/test_character.py` | Tests for character.py |
| Modify | `tests/esi/test_names.py` | Test for `enrich_character_overview` |
| Modify | `tests/test_server.py` | Assert `get_character_overview` tool registered |

---

## Task 1: ESI character module

**Files:**
- Create: `src/eve/esi/character.py`
- Create: `tests/esi/test_character.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/esi/test_character.py`:

```python
import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_character_info_calls_esi():
    from eve.esi.character import get_character_info
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value={"name": "Foo Bar", "corporation_id": 98765})

    result = await get_character_info(mock_client)

    mock_client.get_cached.assert_called_once_with("/characters/12345/")
    assert result["name"] == "Foo Bar"


@pytest.mark.asyncio
async def test_get_corporation_info_calls_esi():
    from eve.esi.character import get_corporation_info
    mock_client = AsyncMock()
    mock_client.get_cached = AsyncMock(return_value={"name": "Some Corp", "ticker": "CORP", "member_count": 42})

    result = await get_corporation_info(mock_client, 98765)

    mock_client.get_cached.assert_called_once_with("/corporations/98765/")
    assert result["ticker"] == "CORP"


@pytest.mark.asyncio
async def test_get_alliance_info_calls_esi():
    from eve.esi.character import get_alliance_info
    mock_client = AsyncMock()
    mock_client.get_cached = AsyncMock(return_value={"name": "Some Alliance", "ticker": "ALLY"})

    result = await get_alliance_info(mock_client, 111)

    mock_client.get_cached.assert_called_once_with("/alliances/111/")
    assert result["ticker"] == "ALLY"


@pytest.mark.asyncio
async def test_get_location_calls_esi():
    from eve.esi.character import get_location
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value={"solar_system_id": 30000142, "station_id": 60003760})

    result = await get_location(mock_client)

    mock_client.get_cached.assert_called_once_with("/characters/12345/location/")
    assert result["solar_system_id"] == 30000142


@pytest.mark.asyncio
async def test_get_ship_calls_esi():
    from eve.esi.character import get_ship
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value={"ship_item_id": 123456789, "ship_name": "My Rifter", "ship_type_id": 587})

    result = await get_ship(mock_client)

    mock_client.get_cached.assert_called_once_with("/characters/12345/ship/")
    assert result["ship_type_id"] == 587
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/esi/test_character.py -v
```

Expected: `ModuleNotFoundError: No module named 'eve.esi.character'`

- [ ] **Step 3: Implement `src/eve/esi/character.py`**

```python
from eve.esi.client import ESIClient


async def get_character_info(client: ESIClient) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/")


async def get_corporation_info(client: ESIClient, corp_id: int) -> dict:
    return await client.get_cached(f"/corporations/{corp_id}/")


async def get_alliance_info(client: ESIClient, alliance_id: int) -> dict:
    return await client.get_cached(f"/alliances/{alliance_id}/")


async def get_location(client: ESIClient) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/location/")


async def get_ship(client: ESIClient) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/ship/")
```

- [ ] **Step 4: Run tests to verify they pass**

```
pytest tests/esi/test_character.py -v
```

Expected: 5 PASSED

- [ ] **Step 5: Commit**

```bash
git add src/eve/esi/character.py tests/esi/test_character.py
git commit -m "feat: add character ESI module"
```

---

## Task 2: `enrich_character_overview` in names.py

**Files:**
- Modify: `src/eve/esi/names.py` (append function)
- Modify: `tests/esi/test_names.py` (append test)

- [ ] **Step 1: Write the failing test**

Append to `tests/esi/test_names.py`. The `make_resolver` helper is already defined at the top of that file — reuse it:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```
pytest tests/esi/test_names.py::test_enrich_character_overview tests/esi/test_names.py::test_enrich_character_overview_no_station -v
```

Expected: `ImportError: cannot import name 'enrich_character_overview'`

- [ ] **Step 3: Implement `enrich_character_overview` in `src/eve/esi/names.py`**

Append to the end of `src/eve/esi/names.py`:

```python
async def enrich_character_overview(data: dict, resolver: NameResolver) -> dict:
    ids = [data["location"]["solar_system_id"], data["ship"]["type_id"]]
    station_id = data["location"].get("station_id")
    if station_id is not None:
        ids.append(station_id)

    names = await resolver.resolve(ids)

    result = {**data}
    result["location"] = {**data["location"]}
    result["location"]["solar_system_name"] = names.get(
        data["location"]["solar_system_id"], str(data["location"]["solar_system_id"])
    )
    if station_id is not None:
        result["location"]["station_name"] = names.get(station_id, str(station_id))
    result["ship"] = {**data["ship"]}
    result["ship"]["type_name"] = names.get(data["ship"]["type_id"], str(data["ship"]["type_id"]))
    return result
```

- [ ] **Step 4: Run tests to verify they pass**

```
pytest tests/esi/test_names.py -v
```

Expected: all PASSED (existing tests + 2 new ones)

- [ ] **Step 5: Commit**

```bash
git add src/eve/esi/names.py tests/esi/test_names.py
git commit -m "feat: add enrich_character_overview to names"
```

---

## Task 3: Route handler in routes.py

**Files:**
- Modify: `src/eve/routes.py`

No dedicated route unit tests exist in this codebase — route logic is covered via the server integration test. No test file changes needed for this task.

- [ ] **Step 1: Add imports to `src/eve/routes.py`**

At the top of `src/eve/routes.py`, add `character` to the ESI imports and `enrich_character_overview` to the names imports, and add `asyncio`:

Find this block:
```python
import time

from starlette.requests import Request
from starlette.responses import JSONResponse

from eve.auth import load_token
from eve.config import get_settings
from eve.esi import assets, skills, wallet, mail, market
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

Replace with:
```python
import asyncio
import time

from starlette.requests import Request
from starlette.responses import JSONResponse

from eve.auth import load_token
from eve.config import get_settings
from eve.esi import assets, character, skills, wallet, mail, market
from eve.esi.names import (
    enrich_assets,
    enrich_character_overview,
    enrich_skills,
    enrich_skill_queue,
    enrich_wallet_transactions,
    enrich_wallet_journal,
    enrich_market_orders,
    enrich_mail_list,
    enrich_notifications,
)
```

- [ ] **Step 2: Add `get_character_overview` handler to `src/eve/routes.py`**

Append after the `status` function (before `get_assets`):

```python
async def get_character_overview(request: Request) -> JSONResponse:
    client = await get_client()
    info = await character.get_character_info(client)
    corp_id = info["corporation_id"]
    alliance_id = info.get("alliance_id")

    tasks = [
        character.get_corporation_info(client, corp_id),
        character.get_location(client),
        character.get_ship(client),
    ]
    if alliance_id:
        tasks.append(character.get_alliance_info(client, alliance_id))

    results = await asyncio.gather(*tasks)
    corp, location, ship = results[0], results[1], results[2]
    alliance = results[3] if alliance_id else None

    loc: dict = {"solar_system_id": location["solar_system_id"]}
    if "station_id" in location:
        loc["station_id"] = location["station_id"]
    if "structure_id" in location:
        loc["structure_id"] = location["structure_id"]

    assembled = {
        "character": {
            "id": client.character_id,
            "name": info["name"],
            "security_status": info.get("security_status", 0.0),
            "title": info.get("title"),
        },
        "corporation": {
            "id": corp_id,
            "name": corp["name"],
            "ticker": corp["ticker"],
            "member_count": corp["member_count"],
        },
        "alliance": {
            "id": alliance_id,
            "name": alliance["name"],
            "ticker": alliance["ticker"],
        } if alliance else None,
        "location": loc,
        "ship": {
            "item_id": ship["ship_item_id"],
            "name": ship["ship_name"],
            "type_id": ship["ship_type_id"],
        },
    }
    return JSONResponse(await enrich_character_overview(assembled, get_resolver()))
```

- [ ] **Step 3: Run full test suite to confirm nothing is broken**

```
pytest -v
```

Expected: all existing tests PASSED

- [ ] **Step 4: Commit**

```bash
git add src/eve/routes.py
git commit -m "feat: add get_character_overview route handler"
```

---

## Task 4: MCP tool and REST route in server.py

**Files:**
- Modify: `src/eve/server.py`
- Modify: `tests/test_server.py`

- [ ] **Step 1: Write the failing test**

In `tests/test_server.py`, add `"get_character_overview"` to the `expected` list:

Find:
```python
    expected = [
        "get_assets",
        "get_asset_locations",
        "get_skills",
        "get_skill_queue",
        "get_wallet_balance",
        "get_wallet_transactions",
        "get_wallet_journal",
        "get_mail_list",
        "get_mail",
        "send_mail",
        "get_notifications",
        "get_market_orders",
        "place_market_order",
        "cancel_market_order",
    ]
```

Replace with:
```python
    expected = [
        "get_character_overview",
        "get_assets",
        "get_asset_locations",
        "get_skills",
        "get_skill_queue",
        "get_wallet_balance",
        "get_wallet_transactions",
        "get_wallet_journal",
        "get_mail_list",
        "get_mail",
        "send_mail",
        "get_notifications",
        "get_market_orders",
        "place_market_order",
        "cancel_market_order",
    ]
```

- [ ] **Step 2: Run test to verify it fails**

```
pytest tests/test_server.py -v
```

Expected: FAIL — `AssertionError: Tool 'get_character_overview' not registered`

- [ ] **Step 3: Add imports to `src/eve/server.py`**

Find:
```python
from eve.esi import assets, skills, wallet, mail, market
from eve.esi.names import (
    NameResolver,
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

Replace with:
```python
from eve.esi import assets, character, skills, wallet, mail, market
from eve.esi.names import (
    NameResolver,
    enrich_assets,
    enrich_character_overview,
    enrich_skills,
    enrich_skill_queue,
    enrich_wallet_transactions,
    enrich_wallet_journal,
    enrich_market_orders,
    enrich_mail_list,
    enrich_notifications,
)
```

- [ ] **Step 4: Add `import asyncio` to the top-level imports in `src/eve/server.py`**

Find the first import line in `src/eve/server.py`:
```python
import webbrowser
```

Replace with:
```python
import asyncio
import webbrowser
```

- [ ] **Step 5: Add the MCP tool to `src/eve/server.py`**

MCP tools in this codebase call ESI functions and enrichment directly (same as the route handler) rather than delegating to `routes`. Insert before the `get_assets` MCP tool (after `# ── MCP Tools ───...` comment):

```python
@mcp.tool()
async def get_character_overview() -> dict:
    """Get character info, corporation, alliance, current location, and current ship."""
    client = await get_client()
    info = await character.get_character_info(client)
    corp_id = info["corporation_id"]
    alliance_id = info.get("alliance_id")

    tasks = [
        character.get_corporation_info(client, corp_id),
        character.get_location(client),
        character.get_ship(client),
    ]
    if alliance_id:
        tasks.append(character.get_alliance_info(client, alliance_id))

    results = await asyncio.gather(*tasks)
    corp, location, ship = results[0], results[1], results[2]
    alliance = results[3] if alliance_id else None

    loc: dict = {"solar_system_id": location["solar_system_id"]}
    if "station_id" in location:
        loc["station_id"] = location["station_id"]
    if "structure_id" in location:
        loc["structure_id"] = location["structure_id"]

    assembled = {
        "character": {
            "id": client.character_id,
            "name": info["name"],
            "security_status": info.get("security_status", 0.0),
            "title": info.get("title"),
        },
        "corporation": {
            "id": corp_id,
            "name": corp["name"],
            "ticker": corp["ticker"],
            "member_count": corp["member_count"],
        },
        "alliance": {
            "id": alliance_id,
            "name": alliance["name"],
            "ticker": alliance["ticker"],
        } if alliance else None,
        "location": loc,
        "ship": {
            "item_id": ship["ship_item_id"],
            "name": ship["ship_name"],
            "type_id": ship["ship_type_id"],
        },
    }
    return await enrich_character_overview(assembled, get_resolver())
```

- [ ] **Step 6: Add the REST route to `src/eve/server.py`**

In the `# ── REST API ───` section, insert before `@mcp.custom_route("/api/assets", ...)`:

```python
@mcp.custom_route("/api/character", methods=["GET"])
async def api_character_overview(request: Request) -> JSONResponse:
    return await routes.get_character_overview(request)
```

- [ ] **Step 7: Run test to verify it passes**

```
pytest tests/test_server.py -v
```

Expected: PASSED

- [ ] **Step 8: Run full test suite**

```
pytest -v
```

Expected: all PASSED

- [ ] **Step 9: Commit**

```bash
git add src/eve/server.py tests/test_server.py
git commit -m "feat: expose get_character_overview as MCP tool and REST endpoint"
```
