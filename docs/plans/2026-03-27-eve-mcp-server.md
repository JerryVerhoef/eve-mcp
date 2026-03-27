# EVE MCP Server Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a fastmcp MCP server that exposes EVE Online ESI API endpoints as tools for Claude Desktop and Claude Code.

**Architecture:** A single Python service using `fastmcp` over stdio transport. OAuth2 PKCE auth with file-based token persistence. ESI domain logic split into modules (assets, skills, wallet, mail, market), each registering tools with the fastmcp app.

**Tech Stack:** Python 3.12, fastmcp, httpx, docker, docker-compose

---

### Task 1: Project Scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `tokens/.gitkeep`
- Create: `src/eve/__init__.py`
- Create: `src/eve/server.py`
- Create: `src/eve/auth.py`
- Create: `src/eve/esi/__init__.py`
- Create: `src/eve/esi/client.py`
- Create: `src/eve/esi/assets.py`
- Create: `src/eve/esi/skills.py`
- Create: `src/eve/esi/wallet.py`
- Create: `src/eve/esi/mail.py`
- Create: `src/eve/esi/market.py`
- Create: `tests/__init__.py`
- Create: `tests/test_auth.py`
- Create: `tests/esi/__init__.py`

**Step 1: Create pyproject.toml**

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "eve"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastmcp>=2.0",
    "httpx>=0.27",
    "pydantic>=2.0",
    "pydantic-settings>=2.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "respx>=0.21",
]

[project.scripts]
eve = "eve.server:main"

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.hatch.build.targets.wheel]
packages = ["src/eve"]
```

**Step 2: Create .gitignore**

```
.env
tokens/*.json
__pycache__/
*.pyc
.pytest_cache/
dist/
.venv/
```

**Step 3: Create .env.example**

```
EVE_CLIENT_ID=your_client_id_here
EVE_CLIENT_SECRET=your_client_secret_here
EVE_CALLBACK_URL=http://localhost:8080/callback
EVE_SCOPES=esi-assets.read_assets.v1 esi-skills.read_skills.v1 esi-skills.read_skillqueue.v1 esi-wallet.read_character_wallet.v1 esi-mail.read_mail.v1 esi-mail.send_mail.v1 esi-markets.read_character_orders.v1 esi-markets.manage_market.v1
```

**Step 4: Create empty stub files**

Create these as empty files (just `pass` or a docstring):
- `tokens/.gitkeep` — empty
- `src/eve/__init__.py` — empty
- `src/eve/esi/__init__.py` — empty
- `tests/__init__.py` — empty
- `tests/esi/__init__.py` — empty

**Step 5: Install dependencies**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Expected: installs fastmcp, httpx, pytest, respx

**Step 6: Commit**

```bash
git add pyproject.toml .gitignore .env.example tokens/.gitkeep src/ tests/
git commit -m "chore: scaffold project structure"
```

---

### Task 2: Configuration & Settings

**Files:**
- Create: `src/eve/config.py`
- Create: `tests/test_config.py`

**Step 1: Write failing test**

```python
# tests/test_config.py
import pytest
from unittest.mock import patch
import os

def test_config_loads_from_env():
    with patch.dict(os.environ, {
        "EVE_CLIENT_ID": "test_id",
        "EVE_CLIENT_SECRET": "test_secret",
        "EVE_CALLBACK_URL": "http://localhost:8080/callback",
        "EVE_SCOPES": "esi-assets.read_assets.v1",
    }):
        from eve.config import Settings
        s = Settings()
        assert s.client_id == "test_id"
        assert s.client_secret == "test_secret"
        assert s.callback_url == "http://localhost:8080/callback"
        assert "esi-assets.read_assets.v1" in s.scopes
```

**Step 2: Run to verify it fails**

```bash
pytest tests/test_config.py -v
```

Expected: FAIL with `ModuleNotFoundError`

**Step 3: Implement config**

```python
# src/eve/config.py
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    client_id: str
    client_secret: str
    callback_url: str = "http://localhost:8080/callback"
    scopes: str = ""
    token_path: str = "tokens/token.json"
    esi_base_url: str = "https://esi.evetech.net/latest"
    eve_sso_url: str = "https://login.eveonline.com/v2/oauth"

    model_config = {"env_prefix": "EVE_"}

    @property
    def scope_list(self) -> list[str]:
        return self.scopes.split() if self.scopes else []


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

**Step 4: Run to verify it passes**

```bash
pytest tests/test_config.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/eve/config.py tests/test_config.py
git commit -m "feat: add pydantic settings for EVE config"
```

---

### Task 3: OAuth2 Token Management

**Files:**
- Modify: `src/eve/auth.py`
- Modify: `tests/test_auth.py`

The auth module handles loading/saving tokens, checking expiry, and refreshing. The initial browser-based OAuth2 flow is handled separately in Task 4.

**Step 1: Write failing tests**

```python
# tests/test_auth.py
import pytest
import json
import time
from pathlib import Path
from unittest.mock import patch, AsyncMock
import httpx


def test_token_is_expired_when_past_expiry():
    from eve.auth import is_token_expired
    expired_token = {"expires_at": time.time() - 10}
    assert is_token_expired(expired_token) is True


def test_token_is_not_expired_when_future_expiry():
    from eve.auth import is_token_expired
    valid_token = {"expires_at": time.time() + 300}
    assert is_token_expired(valid_token) is False


def test_save_and_load_token(tmp_path):
    from eve.auth import save_token, load_token
    token = {"access_token": "abc", "refresh_token": "xyz", "expires_at": 9999999999.0}
    path = tmp_path / "token.json"
    save_token(token, str(path))
    loaded = load_token(str(path))
    assert loaded["access_token"] == "abc"


def test_load_token_returns_none_when_missing(tmp_path):
    from eve.auth import load_token
    result = load_token(str(tmp_path / "nonexistent.json"))
    assert result is None


@pytest.mark.asyncio
async def test_refresh_token_updates_access_token():
    from eve.auth import refresh_access_token
    mock_response = {
        "access_token": "new_access",
        "refresh_token": "new_refresh",
        "expires_in": 1199,
    }
    with patch("eve.auth.httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = AsyncMock(return_value=AsyncMock(
            json=lambda: mock_response,
            raise_for_status=lambda: None,
        ))
        mock_client_class.return_value = mock_client

        token = await refresh_access_token("old_refresh", "client_id", "client_secret", "https://login.eveonline.com/v2/oauth/token")
        assert token["access_token"] == "new_access"
        assert "expires_at" in token
```

**Step 2: Run to verify they fail**

```bash
pytest tests/test_auth.py -v
```

Expected: FAIL with `ImportError`

**Step 3: Implement auth module**

```python
# src/eve/auth.py
import json
import time
from pathlib import Path
import httpx


def is_token_expired(token: dict, buffer_seconds: int = 60) -> bool:
    """Returns True if token expires within buffer_seconds."""
    return time.time() >= token["expires_at"] - buffer_seconds


def save_token(token: dict, path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(token, f)


def load_token(path: str) -> dict | None:
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return None


async def refresh_access_token(
    refresh_token: str,
    client_id: str,
    client_secret: str,
    token_url: str,
) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            token_url,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
            },
        )
        response.raise_for_status()
        data = response.json()
        data["expires_at"] = time.time() + data["expires_in"]
        return data
```

**Step 4: Run to verify tests pass**

```bash
pytest tests/test_auth.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/eve/auth.py tests/test_auth.py
git commit -m "feat: add OAuth2 token load/save/refresh logic"
```

---

### Task 4: OAuth2 Initial Authorization Flow

**Files:**
- Modify: `src/eve/auth.py`
- Create: `tests/test_auth_flow.py`

This adds the one-time browser-based authorization flow that runs on first startup.

**Step 1: Write failing test**

```python
# tests/test_auth_flow.py
import pytest
from unittest.mock import patch, AsyncMock, MagicMock


def test_build_auth_url_contains_required_params():
    from eve.auth import build_auth_url
    url, verifier = build_auth_url(
        client_id="test_id",
        callback_url="http://localhost:8080/callback",
        scopes=["esi-assets.read_assets.v1"],
        sso_url="https://login.eveonline.com/v2/oauth",
    )
    assert "client_id=test_id" in url
    assert "response_type=code" in url
    assert "code_challenge" in url
    assert "esi-assets.read_assets.v1" in url
    assert len(verifier) > 0


@pytest.mark.asyncio
async def test_exchange_code_for_token():
    from eve.auth import exchange_code_for_token
    mock_response = {
        "access_token": "access",
        "refresh_token": "refresh",
        "expires_in": 1199,
    }
    with patch("eve.auth.httpx.AsyncClient") as mock_client_class:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = AsyncMock(return_value=AsyncMock(
            json=lambda: mock_response,
            raise_for_status=lambda: None,
        ))
        mock_client_class.return_value = mock_client

        token = await exchange_code_for_token(
            code="auth_code",
            verifier="pkce_verifier",
            client_id="test_id",
            client_secret="test_secret",
            token_url="https://login.eveonline.com/v2/oauth/token",
        )
        assert token["access_token"] == "access"
        assert "expires_at" in token
```

**Step 2: Run to verify they fail**

```bash
pytest tests/test_auth_flow.py -v
```

Expected: FAIL with `ImportError`

**Step 3: Append to auth.py**

Add these functions to the bottom of `src/eve/auth.py`:

```python
import base64
import hashlib
import os
import secrets
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread


def _generate_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def build_auth_url(
    client_id: str,
    callback_url: str,
    scopes: list[str],
    sso_url: str,
) -> tuple[str, str]:
    verifier, challenge = _generate_pkce_pair()
    state = secrets.token_urlsafe(16)
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": callback_url,
        "scope": " ".join(scopes),
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    url = f"{sso_url}/authorize?{urllib.parse.urlencode(params)}"
    return url, verifier


async def exchange_code_for_token(
    code: str,
    verifier: str,
    client_id: str,
    client_secret: str,
    token_url: str,
) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            token_url,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": "http://localhost:8080/callback",
                "client_id": client_id,
                "client_secret": client_secret,
                "code_verifier": verifier,
            },
        )
        response.raise_for_status()
        data = response.json()
        data["expires_at"] = time.time() + data["expires_in"]
        return data


def _run_callback_server(port: int) -> str:
    """Starts a temporary HTTP server to capture the OAuth2 callback code."""
    received_code = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(parsed.query)
            if "code" in params:
                received_code.append(params["code"][0])
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Authorization complete. You can close this window.")

        def log_message(self, format, *args):
            pass  # suppress output

    server = HTTPServer(("localhost", port), Handler)
    server.handle_request()
    server.server_close()
    return received_code[0] if received_code else ""


async def run_initial_auth_flow(
    client_id: str,
    client_secret: str,
    callback_url: str,
    scopes: list[str],
    sso_url: str,
    token_url: str,
    token_path: str,
) -> dict:
    """Full first-time OAuth2 flow. Opens browser, waits for callback, saves token."""
    port = int(urllib.parse.urlparse(callback_url).port or 8080)
    url, verifier = build_auth_url(client_id, callback_url, scopes, sso_url)

    print(f"Opening browser for EVE SSO login...")
    webbrowser.open(url)

    print(f"Waiting for callback on port {port}...")
    code = _run_callback_server(port)

    if not code:
        raise RuntimeError("No authorization code received from EVE SSO callback.")

    token = await exchange_code_for_token(code, verifier, client_id, client_secret, token_url)
    save_token(token, token_path)
    print("Authentication successful. Token saved.")
    return token
```

**Step 4: Run to verify tests pass**

```bash
pytest tests/test_auth_flow.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/eve/auth.py tests/test_auth_flow.py
git commit -m "feat: add OAuth2 PKCE initial authorization flow"
```

---

### Task 5: ESI HTTP Client

**Files:**
- Modify: `src/eve/esi/client.py`
- Create: `tests/esi/test_client.py`

**Step 1: Write failing tests**

```python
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
```

**Step 2: Run to verify they fail**

```bash
pytest tests/esi/test_client.py -v
```

Expected: FAIL with `ImportError`

**Step 3: Implement ESI client**

```python
# src/eve/esi/client.py
import httpx


class ESIClient:
    def __init__(self, access_token: str, character_id: int, base_url: str = "https://esi.evetech.net/latest"):
        self.access_token = access_token
        self.character_id = character_id
        self.base_url = base_url.rstrip("/")

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def get(self, path: str, params: dict | None = None) -> dict | list:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}{path}",
                headers=self._headers(),
                params=params or {},
            )
            response.raise_for_status()
            return response.json()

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

**Step 4: Run to verify tests pass**

```bash
pytest tests/esi/test_client.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/eve/esi/client.py tests/esi/test_client.py
git commit -m "feat: add ESI HTTP client with auth headers"
```

---

### Task 6: Assets & Skills Tools

**Files:**
- Modify: `src/eve/esi/assets.py`
- Modify: `src/eve/esi/skills.py`
- Create: `tests/esi/test_assets.py`
- Create: `tests/esi/test_skills.py`

**Step 1: Write failing tests**

```python
# tests/esi/test_assets.py
import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.asyncio
async def test_get_assets_calls_esi():
    from eve.esi.assets import get_assets
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value=[{"item_id": 1, "type_id": 34}])

    result = await get_assets(mock_client)
    mock_client.get.assert_called_once_with("/characters/12345/assets/")
    assert result[0]["item_id"] == 1


@pytest.mark.asyncio
async def test_get_asset_locations_calls_esi():
    from eve.esi.assets import get_asset_locations
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.post = AsyncMock(return_value=[{"item_id": 1, "name": "Jita"}])

    result = await get_asset_locations(mock_client, [1, 2])
    mock_client.post.assert_called_once_with(
        "/characters/12345/assets/locations/",
        [1, 2],
    )
    assert result[0]["name"] == "Jita"
```

```python
# tests/esi/test_skills.py
import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_skills_calls_esi():
    from eve.esi.skills import get_skills
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value={"total_sp": 1000000, "skills": []})

    result = await get_skills(mock_client)
    mock_client.get.assert_called_once_with("/characters/12345/skills/")
    assert result["total_sp"] == 1000000


@pytest.mark.asyncio
async def test_get_skill_queue_calls_esi():
    from eve.esi.skills import get_skill_queue
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value=[{"skill_id": 3300, "queue_position": 0}])

    result = await get_skill_queue(mock_client)
    mock_client.get.assert_called_once_with("/characters/12345/skillqueue/")
    assert result[0]["skill_id"] == 3300
```

**Step 2: Run to verify they fail**

```bash
pytest tests/esi/test_assets.py tests/esi/test_skills.py -v
```

Expected: FAIL with `ImportError`

**Step 3: Implement assets module**

```python
# src/eve/esi/assets.py
from eve.esi.client import ESIClient


async def get_assets(client: ESIClient) -> list:
    return await client.get(f"/characters/{client.character_id}/assets/")


async def get_asset_locations(client: ESIClient, item_ids: list[int]) -> list:
    return await client.post(f"/characters/{client.character_id}/assets/locations/", item_ids)
```

**Step 4: Implement skills module**

```python
# src/eve/esi/skills.py
from eve.esi.client import ESIClient


async def get_skills(client: ESIClient) -> dict:
    return await client.get(f"/characters/{client.character_id}/skills/")


async def get_skill_queue(client: ESIClient) -> list:
    return await client.get(f"/characters/{client.character_id}/skillqueue/")
```

**Step 5: Run to verify tests pass**

```bash
pytest tests/esi/test_assets.py tests/esi/test_skills.py -v
```

Expected: PASS

**Step 6: Commit**

```bash
git add src/eve/esi/assets.py src/eve/esi/skills.py tests/esi/test_assets.py tests/esi/test_skills.py
git commit -m "feat: add assets and skills ESI modules"
```

---

### Task 7: Wallet & Market Tools

**Files:**
- Modify: `src/eve/esi/wallet.py`
- Modify: `src/eve/esi/market.py`
- Create: `tests/esi/test_wallet.py`
- Create: `tests/esi/test_market.py`

**Step 1: Write failing tests**

```python
# tests/esi/test_wallet.py
import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_wallet_balance():
    from eve.esi.wallet import get_wallet_balance
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value=1000000.50)

    result = await get_wallet_balance(mock_client)
    mock_client.get.assert_called_once_with("/characters/12345/wallet/")
    assert result == 1000000.50


@pytest.mark.asyncio
async def test_get_wallet_transactions():
    from eve.esi.wallet import get_wallet_transactions
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value=[{"transaction_id": 1}])

    result = await get_wallet_transactions(mock_client)
    mock_client.get.assert_called_once_with("/characters/12345/wallet/transactions/")


@pytest.mark.asyncio
async def test_get_wallet_journal():
    from eve.esi.wallet import get_wallet_journal
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value=[{"id": 1}])

    result = await get_wallet_journal(mock_client)
    mock_client.get.assert_called_once_with("/characters/12345/wallet/journal/")
```

```python
# tests/esi/test_market.py
import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_market_orders():
    from eve.esi.market import get_market_orders
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value=[{"order_id": 1}])

    result = await get_market_orders(mock_client)
    mock_client.get.assert_called_once_with("/characters/12345/orders/")


@pytest.mark.asyncio
async def test_cancel_market_order():
    from eve.esi.market import cancel_market_order
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.delete = AsyncMock(return_value=None)

    await cancel_market_order(mock_client, order_id=999)
    mock_client.delete.assert_called_once_with("/characters/12345/orders/999/")
```

**Step 2: Run to verify they fail**

```bash
pytest tests/esi/test_wallet.py tests/esi/test_market.py -v
```

Expected: FAIL with `ImportError`

**Step 3: Implement wallet module**

```python
# src/eve/esi/wallet.py
from eve.esi.client import ESIClient


async def get_wallet_balance(client: ESIClient) -> float:
    return await client.get(f"/characters/{client.character_id}/wallet/")


async def get_wallet_transactions(client: ESIClient) -> list:
    return await client.get(f"/characters/{client.character_id}/wallet/transactions/")


async def get_wallet_journal(client: ESIClient) -> list:
    return await client.get(f"/characters/{client.character_id}/wallet/journal/")
```

**Step 4: Implement market module**

```python
# src/eve/esi/market.py
from eve.esi.client import ESIClient


async def get_market_orders(client: ESIClient) -> list:
    return await client.get(f"/characters/{client.character_id}/orders/")


async def place_market_order(client: ESIClient, order: dict) -> dict:
    """
    order dict fields: type_id, price, volume, is_buy_order, duration, station_id
    """
    return await client.post(f"/characters/{client.character_id}/orders/", order)


async def cancel_market_order(client: ESIClient, order_id: int) -> None:
    await client.delete(f"/characters/{client.character_id}/orders/{order_id}/")
```

**Step 5: Run to verify tests pass**

```bash
pytest tests/esi/test_wallet.py tests/esi/test_market.py -v
```

Expected: PASS

**Step 6: Commit**

```bash
git add src/eve/esi/wallet.py src/eve/esi/market.py tests/esi/test_wallet.py tests/esi/test_market.py
git commit -m "feat: add wallet and market ESI modules"
```

---

### Task 8: Mail Tools

**Files:**
- Modify: `src/eve/esi/mail.py`
- Create: `tests/esi/test_mail.py`

**Step 1: Write failing tests**

```python
# tests/esi/test_mail.py
import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_mail_list():
    from eve.esi.mail import get_mail_list
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value=[{"mail_id": 1, "subject": "Hello"}])

    result = await get_mail_list(mock_client)
    mock_client.get.assert_called_once_with("/characters/12345/mail/")


@pytest.mark.asyncio
async def test_get_mail():
    from eve.esi.mail import get_mail
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value={"mail_id": 42, "body": "Content"})

    result = await get_mail(mock_client, mail_id=42)
    mock_client.get.assert_called_once_with("/characters/12345/mail/42/")


@pytest.mark.asyncio
async def test_send_mail():
    from eve.esi.mail import send_mail
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.post = AsyncMock(return_value={"mail_id": 99})

    mail = {"recipients": [{"recipient_id": 999, "recipient_type": "character"}], "subject": "Hi", "body": "Hello"}
    await send_mail(mock_client, mail)
    mock_client.post.assert_called_once_with("/characters/12345/mail/", mail)


@pytest.mark.asyncio
async def test_get_notifications():
    from eve.esi.mail import get_notifications
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get = AsyncMock(return_value=[{"notification_id": 1}])

    result = await get_notifications(mock_client)
    mock_client.get.assert_called_once_with("/characters/12345/notifications/")
```

**Step 2: Run to verify they fail**

```bash
pytest tests/esi/test_mail.py -v
```

Expected: FAIL with `ImportError`

**Step 3: Implement mail module**

```python
# src/eve/esi/mail.py
from eve.esi.client import ESIClient


async def get_mail_list(client: ESIClient) -> list:
    return await client.get(f"/characters/{client.character_id}/mail/")


async def get_mail(client: ESIClient, mail_id: int) -> dict:
    return await client.get(f"/characters/{client.character_id}/mail/{mail_id}/")


async def send_mail(client: ESIClient, mail: dict) -> dict:
    """
    mail dict fields: recipients (list of {recipient_id, recipient_type}), subject, body
    """
    return await client.post(f"/characters/{client.character_id}/mail/", mail)


async def get_notifications(client: ESIClient) -> list:
    return await client.get(f"/characters/{client.character_id}/notifications/")
```

**Step 4: Run to verify tests pass**

```bash
pytest tests/esi/test_mail.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/eve/esi/mail.py tests/esi/test_mail.py
git commit -m "feat: add mail ESI module"
```

---

### Task 9: Token Manager (Wires Auth into ESI)

**Files:**
- Create: `src/eve/token_manager.py`
- Create: `tests/test_token_manager.py`

Provides a single `get_client()` function that handles the full token lifecycle and returns a ready ESI client.

**Step 1: Write failing test**

```python
# tests/test_token_manager.py
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
import time


@pytest.mark.asyncio
async def test_get_client_loads_valid_token():
    from eve.token_manager import get_client

    valid_token = {
        "access_token": "valid_access",
        "refresh_token": "valid_refresh",
        "expires_at": time.time() + 600,
        "character_id": 12345,
    }

    with patch("eve.token_manager.load_token", return_value=valid_token), \
         patch("eve.token_manager.get_settings") as mock_settings:
        mock_settings.return_value.token_path = "tokens/token.json"
        mock_settings.return_value.client_id = "id"
        mock_settings.return_value.client_secret = "secret"
        mock_settings.return_value.eve_sso_url = "https://login.eveonline.com/v2/oauth"

        client = await get_client()
        assert client.access_token == "valid_access"
        assert client.character_id == 12345


@pytest.mark.asyncio
async def test_get_client_refreshes_expired_token():
    from eve.token_manager import get_client

    expired_token = {
        "access_token": "old_access",
        "refresh_token": "old_refresh",
        "expires_at": time.time() - 10,
        "character_id": 12345,
    }
    refreshed_token = {
        "access_token": "new_access",
        "refresh_token": "new_refresh",
        "expires_at": time.time() + 1199,
        "character_id": 12345,
    }

    with patch("eve.token_manager.load_token", return_value=expired_token), \
         patch("eve.token_manager.refresh_access_token", AsyncMock(return_value=refreshed_token)), \
         patch("eve.token_manager.save_token") as mock_save, \
         patch("eve.token_manager.get_settings") as mock_settings:
        mock_settings.return_value.token_path = "tokens/token.json"
        mock_settings.return_value.client_id = "id"
        mock_settings.return_value.client_secret = "secret"
        mock_settings.return_value.eve_sso_url = "https://login.eveonline.com/v2/oauth"

        client = await get_client()
        assert client.access_token == "new_access"
        mock_save.assert_called_once()
```

**Step 2: Run to verify they fail**

```bash
pytest tests/test_token_manager.py -v
```

Expected: FAIL with `ImportError`

**Step 3: Implement token manager**

```python
# src/eve/token_manager.py
import jwt
from eve.auth import load_token, save_token, refresh_access_token, is_token_expired, run_initial_auth_flow
from eve.config import get_settings
from eve.esi.client import ESIClient


def _extract_character_id(access_token: str) -> int:
    """Decode JWT to get character ID from the 'sub' claim."""
    decoded = jwt.decode(access_token, options={"verify_signature": False})
    # sub format: "CHARACTER:EVE:1234567890"
    return int(decoded["sub"].split(":")[-1])


async def get_client() -> ESIClient:
    """Returns an authenticated ESIClient, refreshing or re-authing as needed."""
    settings = get_settings()
    token = load_token(settings.token_path)

    if token is None:
        token = await run_initial_auth_flow(
            client_id=settings.client_id,
            client_secret=settings.client_secret,
            callback_url=settings.callback_url,
            scopes=settings.scope_list,
            sso_url=settings.eve_sso_url,
            token_url=f"{settings.eve_sso_url}/token",
            token_path=settings.token_path,
        )

    if is_token_expired(token):
        token = await refresh_access_token(
            refresh_token=token["refresh_token"],
            client_id=settings.client_id,
            client_secret=settings.client_secret,
            token_url=f"{settings.eve_sso_url}/token",
        )
        # Preserve character_id if already stored
        if "character_id" not in token and "character_id" in load_token(settings.token_path) or {}:
            token["character_id"] = load_token(settings.token_path)["character_id"]
        save_token(token, settings.token_path)

    character_id = token.get("character_id") or _extract_character_id(token["access_token"])
    if "character_id" not in token:
        token["character_id"] = character_id
        save_token(token, settings.token_path)

    return ESIClient(
        access_token=token["access_token"],
        character_id=character_id,
        base_url=settings.esi_base_url,
    )
```

Note: Add `PyJWT` to `pyproject.toml` dependencies:
```toml
"PyJWT>=2.8",
```

Then run: `pip install -e ".[dev]"`

**Step 4: Run to verify tests pass**

```bash
pytest tests/test_token_manager.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/eve/token_manager.py tests/test_token_manager.py pyproject.toml
git commit -m "feat: add token manager that wires auth into ESI client"
```

---

### Task 10: fastmcp Server & Tool Registration

**Files:**
- Modify: `src/eve/server.py`
- Create: `tests/test_server.py`

**Step 1: Write failing test**

```python
# tests/test_server.py
import pytest


def test_server_has_expected_tools():
    from eve.server import mcp
    tool_names = [t.name for t in mcp._tool_manager.list_tools()]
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
    for name in expected:
        assert name in tool_names, f"Tool '{name}' not registered"
```

**Step 2: Run to verify it fails**

```bash
pytest tests/test_server.py -v
```

Expected: FAIL with `ImportError`

**Step 3: Implement server**

```python
# src/eve/server.py
import asyncio
from fastmcp import FastMCP
from eve.token_manager import get_client
from eve.esi import assets, skills, wallet, mail, market

mcp = FastMCP("eve")


@mcp.tool()
async def get_assets() -> list:
    """Get all assets owned by your character."""
    client = await get_client()
    return await assets.get_assets(client)


@mcp.tool()
async def get_asset_locations(item_ids: list[int]) -> list:
    """Resolve the names/locations of specific asset item IDs."""
    client = await get_client()
    return await assets.get_asset_locations(client, item_ids)


@mcp.tool()
async def get_skills() -> dict:
    """Get all trained skills and total skill points."""
    client = await get_client()
    return await skills.get_skills(client)


@mcp.tool()
async def get_skill_queue() -> list:
    """Get the current skill training queue."""
    client = await get_client()
    return await skills.get_skill_queue(client)


@mcp.tool()
async def get_wallet_balance() -> float:
    """Get current ISK wallet balance."""
    client = await get_client()
    return await wallet.get_wallet_balance(client)


@mcp.tool()
async def get_wallet_transactions() -> list:
    """Get recent market transaction history."""
    client = await get_client()
    return await wallet.get_wallet_transactions(client)


@mcp.tool()
async def get_wallet_journal() -> list:
    """Get wallet journal entries."""
    client = await get_client()
    return await wallet.get_wallet_journal(client)


@mcp.tool()
async def get_mail_list() -> list:
    """Get inbox mail list."""
    client = await get_client()
    return await mail.get_mail_list(client)


@mcp.tool()
async def get_mail(mail_id: int) -> dict:
    """Read a specific mail by ID."""
    client = await get_client()
    return await mail.get_mail(client, mail_id)


@mcp.tool()
async def send_mail(
    subject: str,
    body: str,
    recipient_ids: list[int],
    recipient_type: str = "character",
    confirm: bool = False,
) -> dict:
    """Send a mail to one or more recipients. confirm must be True to actually send."""
    if not confirm:
        return {"status": "not sent", "reason": "Set confirm=True to send this mail."}
    client = await get_client()
    mail_data = {
        "subject": subject,
        "body": body,
        "recipients": [{"recipient_id": rid, "recipient_type": recipient_type} for rid in recipient_ids],
    }
    return await mail.send_mail(client, mail_data)


@mcp.tool()
async def get_notifications() -> list:
    """Get character notifications."""
    client = await get_client()
    return await mail.get_notifications(client)


@mcp.tool()
async def get_market_orders() -> list:
    """Get active buy and sell market orders."""
    client = await get_client()
    return await market.get_market_orders(client)


@mcp.tool()
async def place_market_order(
    type_id: int,
    price: float,
    volume: int,
    is_buy_order: bool,
    duration: int,
    station_id: int,
    confirm: bool = False,
) -> dict:
    """Place a market order. confirm must be True to actually place the order."""
    if not confirm:
        return {"status": "not placed", "reason": "Set confirm=True to place this order."}
    client = await get_client()
    order = {
        "type_id": type_id,
        "price": price,
        "volume_remain": volume,
        "is_buy_order": is_buy_order,
        "duration": duration,
        "station_id": station_id,
    }
    return await market.place_market_order(client, order)


@mcp.tool()
async def cancel_market_order(order_id: int, confirm: bool = False) -> dict:
    """Cancel a market order by ID. confirm must be True to actually cancel."""
    if not confirm:
        return {"status": "not cancelled", "reason": "Set confirm=True to cancel this order."}
    client = await get_client()
    await market.cancel_market_order(client, order_id)
    return {"status": "cancelled", "order_id": order_id}


def main():
    mcp.run()


if __name__ == "__main__":
    main()
```

**Step 4: Run to verify test passes**

```bash
pytest tests/test_server.py -v
```

Expected: PASS

**Step 5: Commit**

```bash
git add src/eve/server.py tests/test_server.py
git commit -m "feat: register all ESI tools with fastmcp server"
```

---

### Task 11: Dockerfile & Docker Compose

**Files:**
- Create: `Dockerfile`
- Create: `docker-compose.yml`

No tests for Docker — verify manually.

**Step 1: Create Dockerfile**

```dockerfile
FROM python:3.12-slim AS builder
WORKDIR /app
COPY pyproject.toml .
COPY src/ src/
RUN pip install --no-cache-dir -e .

FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home appuser
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin/eve /usr/local/bin/eve
COPY src/ src/
RUN mkdir -p tokens && chown appuser:appuser tokens
USER appuser
ENTRYPOINT ["eve"]
```

**Step 2: Create docker-compose.yml**

```yaml
services:
  eve:
    build: .
    stdin_open: true
    tty: true
    env_file: .env
    volumes:
      - ./tokens:/app/tokens
```

**Step 3: Build and verify**

```bash
docker compose build
```

Expected: builds successfully with no errors

**Step 4: Create .env from example and test run**

```bash
cp .env.example .env
# Edit .env with your actual EVE_CLIENT_ID and EVE_CLIENT_SECRET
docker compose run --rm eve
```

Expected: server starts, opens browser for EVE SSO on first run

**Step 5: Commit**

```bash
git add Dockerfile docker-compose.yml
git commit -m "feat: add Dockerfile and docker-compose for local MCP deployment"
```

---

### Task 12: Claude Desktop & Claude Code MCP Config

**Files:**
- Create: `docs/setup.md`

No code — just config documentation.

**Step 1: Create setup doc**

```markdown
# EVE MCP Server Setup

## Prerequisites
- Docker & Docker Compose installed
- EVE developer application with OAuth2 credentials

## Environment Setup

1. Copy `.env.example` to `.env`
2. Fill in your `EVE_CLIENT_ID` and `EVE_CLIENT_SECRET`
3. Add desired ESI scopes to `EVE_SCOPES`

## First Run (OAuth2 Login)

```bash
docker compose run --rm eve
```

This opens your browser for EVE SSO. After login, your token is saved to `tokens/token.json`.

## Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS):

```json
{
  "mcpServers": {
    "eve": {
      "command": "docker",
      "args": ["compose", "-f", "/absolute/path/to/eve/docker-compose.yml", "run", "--rm", "eve"]
    }
  }
}
```

## Claude Code

Add via settings:

```bash
claude mcp add eve docker compose -f /absolute/path/to/eve/docker-compose.yml run --rm eve
```
```

**Step 2: Commit**

```bash
git add docs/setup.md
git commit -m "docs: add setup guide for Claude Desktop and Claude Code MCP config"
```

---

### Task 13: Full Test Suite Run

**Step 1: Run all tests**

```bash
pytest -v
```

Expected: all tests pass

**Step 2: If any fail, fix before proceeding**

Common issues:
- Import errors: check `__init__.py` files exist in all packages
- AsyncMock issues: ensure `pytest-asyncio` is installed and `asyncio_mode = "auto"` is set

**Step 3: Final commit if any fixes were needed**

```bash
git add -u
git commit -m "fix: resolve any test suite issues"
```
