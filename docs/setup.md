# EVE MCP Server Setup

## Prerequisites
- Docker & Docker Compose installed
- Traefik v3 running on the `local-development_2solar-network` Docker network
- EVE developer application with OAuth2 credentials ([create one here](https://developers.eveonline.com/))

## Environment Setup

1. Copy `.env.example` to `.env`
2. Fill in your `EVE_CLIENT_ID` and `EVE_CLIENT_SECRET`
3. Add desired ESI scopes to `EVE_SCOPES` (space-separated)
4. Set `EVE_CALLBACK_URL=http://eve.localhost/callback` (must match your EVE developer app)

Available scopes are listed in `.env.example`.

## EVE Developer App — Redirect URI

In your [EVE developer application](https://developers.eveonline.com/), add the following as an allowed redirect URI:

```
http://eve.localhost/callback
```

This must match `EVE_CALLBACK_URL` in your `.env` exactly.

## First Run (OAuth2 Login)

Start the server:

```bash
docker compose up
```

On first run the server prints a login URL in the terminal. Open it in your browser, log in with your EVE account, and approve the requested scopes. EVE SSO redirects to `http://eve.localhost/callback` (routed through Traefik), and the server shows:

```
Authentication successful. Token saved.
```

The token is saved to `tokens/token.json` and reused on all future starts via the volume mount.

Open `http://eve.localhost/` to verify the connection — you should see a green status dot and your character ID.

## Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "eve": {
      "url": "http://eve.localhost/mcp"
    }
  }
}
```

The server must be running (`docker compose up`) before connecting Claude Desktop.

## Claude Code

```bash
claude mcp add eve --transport http http://eve.localhost/mcp
```

The server must be running (`docker compose up`) before connecting.

## Adding More ESI Scopes

1. Update your EVE developer application to include new scopes
2. Update `EVE_SCOPES` in `.env`
3. Delete `tokens/token.json` to force re-authentication
4. Run the server again to complete the new OAuth2 flow
