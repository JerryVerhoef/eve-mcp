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

Run the server once to complete the OAuth2 login before connecting Claude:

```bash
docker compose run --rm eve
```

The server will print a login URL to the terminal — open it in your browser, log in with your EVE account, and approve the requested scopes. EVE SSO will redirect to `localhost:8080`, which the server captures automatically.

Once you see `Authentication successful. Token saved.`, the server is ready. Press Ctrl+C to stop it — the token is saved to `tokens/token.json` and reused on all future starts via the volume mount.

## Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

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

Replace `/absolute/path/to/eve` with the actual path to this repository.

## Claude Code

```bash
claude mcp add eve -- docker compose -f /absolute/path/to/eve/docker-compose.yml run --rm eve
```

## Adding More ESI Scopes

1. Update your EVE developer application to include new scopes
2. Update `EVE_SCOPES` in `.env`
3. Delete `tokens/token.json` to force re-authentication
4. Run the server again to complete the new OAuth2 flow
