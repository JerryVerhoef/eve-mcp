# EVE MCP Server — Design Document

**Date:** 2026-03-27
**Status:** Approved

## Overview

An MCP server that exposes EVE Online ESI API endpoints as tools for use with Claude Desktop and Claude Code. Built for personal use with a single character. Supports both read and write operations across assets, skills, wallet, mail, and market domains.

## Architecture

A single Python service built with `fastmcp`, communicating over `stdio` transport. The server authenticates with EVE ESI via OAuth2 and exposes ESI endpoints as MCP tools grouped by domain.

```
Claude Desktop / Claude Code
        │ stdio
        ▼
   eve MCP Server (fastmcp)
        │ HTTP + Bearer token
        ▼
   EVE ESI API (esi.evetech.net)
```

**Future consideration:** Switch from `stdio` to `sse` or `streamable-http` transport when moving to a remote server deployment. The Docker Compose structure is designed to support this transition — it will require exposing a port and adding a reverse proxy (nginx/caddy).

## Project Structure

```
eve/
├── src/
│   └── eve/
│       ├── __init__.py
│       ├── server.py          # fastmcp app, tool registration
│       ├── auth.py            # OAuth2 flow, token refresh, local storage
│       └── esi/
│           ├── __init__.py
│           ├── client.py      # httpx async client, rate limiting
│           ├── assets.py      # assets & inventory tools
│           ├── skills.py      # skills & skill queue tools
│           ├── wallet.py      # wallet & market transaction tools
│           ├── mail.py        # mail & notification tools
│           └── market.py      # market order tools
├── tokens/                    # gitignored, persisted token storage
│   └── .gitkeep
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── .env.example               # CLIENT_ID, CLIENT_SECRET, CALLBACK_URL
└── .gitignore                 # includes .env and tokens/
```

## Authentication

EVE ESI uses OAuth2 with PKCE.

**First run:**
1. Server starts an OAuth2 authorization flow
2. Opens a browser to EVE SSO
3. User logs in and approves scopes
4. Callback captures the auth code and exchanges it for access + refresh tokens
5. Tokens saved to `tokens/token.json`

**Subsequent runs:**
- Tokens loaded from file
- Expiry checked on startup and before each ESI call
- Refresh token used automatically when access token expires

**Configuration** (via `.env`, never committed):
```
EVE_CLIENT_ID=...
EVE_CLIENT_SECRET=...
EVE_CALLBACK_URL=http://localhost:8080/callback
```

**Gitignored:**
- `.env`
- `tokens/`

## MCP Tools

### Assets & Inventory
- `get_assets` — full character asset list
- `get_asset_locations` — resolve asset location names

### Skills
- `get_skills` — trained skills + total SP
- `get_skill_queue` — active skill queue

### Wallet
- `get_wallet_balance` — ISK balance
- `get_wallet_transactions` — market transaction history
- `get_wallet_journal` — wallet journal entries

### Mail
- `get_mail_list` — inbox with filters
- `get_mail` — read a specific mail
- `send_mail` — compose and send mail
- `get_notifications` — character notifications

### Market
- `get_market_orders` — active buy/sell orders
- `place_market_order` — create a new order
- `cancel_market_order` — cancel an order

All write operations include a confirmation parameter so Claude prompts before acting.

## Docker & Deployment

**Dockerfile:** Multi-stage Python build, runs as non-root user, no ports exposed (stdio transport only).

**docker-compose.yml:**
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

**Claude Desktop** (`claude_desktop_config.json`):
```json
{
  "mcpServers": {
    "eve": {
      "command": "docker",
      "args": ["compose", "run", "--rm", "eve"]
    }
  }
}
```

**Claude Code** — same command via `.claude/settings.json` MCP config.

## Scope Management

The EVE developer application starts with a test client. Scopes can be expanded by updating the application registration on the EVE developer portal and re-running the OAuth2 flow to capture new tokens with the expanded scope set.

## Technology Choices

| Concern | Choice | Reason |
|---|---|---|
| MCP framework | `fastmcp` | Idiomatic, minimal boilerplate |
| HTTP client | `httpx` | Async-native, handles ESI rate limits cleanly |
| Auth | OAuth2 PKCE + file-based token store | Simple, no external dependencies |
| Transport | stdio | Standard for local MCP; easy to upgrade to SSE later |
| Containerization | Docker Compose | Dev parity with future production deployment |
