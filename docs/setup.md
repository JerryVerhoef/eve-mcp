# EVE MCP Server Setup

## Prerequisites
- Docker & Docker Compose installed
- EVE developer application with OAuth2 credentials ([create one here](https://developers.eveonline.com/))

## Environment Setup

1. Copy `.env.example` to `.env`
2. Fill in your `EVE_CLIENT_ID` and `EVE_CLIENT_SECRET`
3. Add desired ESI scopes to `EVE_SCOPES` (space-separated)

Available scopes are listed in `.env.example`.

## First Run (OAuth2 Login)

Start the server:

```bash
docker compose up
```

The server will print a login URL to the terminal — open it in your browser, log in with your EVE account, and approve the requested scopes. EVE SSO will redirect to `localhost:8234`, which the server captures automatically.

Once you see `Authentication successful. Token saved.`, the token is saved to `tokens/token.json` and reused on all future starts via the volume mount.

Open `http://localhost:8000/` to verify the connection — you should see a green status dot and your character ID.

## Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "eve": {
      "url": "http://localhost:8000/mcp"
    }
  }
}
```

The server must be running (`docker compose up`) before connecting Claude Desktop.

## Claude Code

```bash
claude mcp add eve --transport http http://localhost:8000/mcp
```

The server must be running (`docker compose up`) before connecting.

## Adding More ESI Scopes

1. Update your EVE developer application to include new scopes
2. Update `EVE_SCOPES` in `.env`
3. Delete `tokens/token.json` to force re-authentication
4. Run the server again to complete the new OAuth2 flow
