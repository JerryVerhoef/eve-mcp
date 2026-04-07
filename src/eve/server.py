import asyncio
import webbrowser
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse, HTMLResponse

from eve.token_manager import get_client, _auth_done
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
from eve import resolver as _resolver_module
from eve import routes
from eve.ui import get_ui_html

_pending_auth: dict = {}  # stores verifier + expected_state during OAuth flow


def get_resolver() -> NameResolver:
    return _resolver_module.get_resolver()


@asynccontextmanager
async def lifespan(app):
    from eve.auth import load_token, build_auth_url
    from eve.config import get_settings
    settings = get_settings()

    redis_client = aioredis.from_url(settings.redis_url, decode_responses=True)
    _resolver_module.set_resolver(NameResolver(redis_client))
    try:
        if load_token(settings.token_path) is None:
            url, verifier, state = build_auth_url(
                settings.client_id, settings.callback_url, settings.scope_list, settings.eve_sso_url
            )
            _pending_auth["verifier"] = verifier
            _pending_auth["state"] = state
            print(f"\nOpen this URL in your browser to log in:\n\n  {url}\n")
            webbrowser.open(url)
        else:
            _auth_done.set()
        yield
    finally:
        await redis_client.aclose()


mcp = FastMCP("eve", lifespan=lifespan)


# ── MCP Tools ─────────────────────────────────────────────────────────────────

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


@mcp.tool()
async def get_assets() -> list:
    """Get all assets owned by your character."""
    client = await get_client()
    return await enrich_assets(await assets.get_assets(client), get_resolver())


@mcp.tool()
async def get_asset_locations(item_ids: list[int]) -> list:
    """Resolve the names/locations of specific asset item IDs."""
    client = await get_client()
    return await assets.get_asset_locations(client, item_ids)


@mcp.tool()
async def get_skills() -> dict:
    """Get all trained skills and total skill points."""
    client = await get_client()
    return await enrich_skills(await skills.get_skills(client), get_resolver())


@mcp.tool()
async def get_skill_queue() -> list:
    """Get the current skill training queue."""
    client = await get_client()
    return await enrich_skill_queue(await skills.get_skill_queue(client), get_resolver())


@mcp.tool()
async def get_wallet_balance() -> float:
    """Get current ISK wallet balance."""
    client = await get_client()
    return await wallet.get_wallet_balance(client)


@mcp.tool()
async def get_wallet_transactions() -> list:
    """Get recent market transaction history."""
    client = await get_client()
    return await enrich_wallet_transactions(await wallet.get_wallet_transactions(client), get_resolver())


@mcp.tool()
async def get_wallet_journal() -> list:
    """Get wallet journal entries."""
    client = await get_client()
    return await enrich_wallet_journal(await wallet.get_wallet_journal(client), get_resolver())


@mcp.tool()
async def get_mail_list() -> list:
    """Get inbox mail list."""
    client = await get_client()
    return await enrich_mail_list(await mail.get_mail_list(client), get_resolver())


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
    return await enrich_notifications(await mail.get_notifications(client), get_resolver())


@mcp.tool()
async def get_market_orders() -> list:
    """Get active buy and sell market orders."""
    client = await get_client()
    return await enrich_market_orders(await market.get_market_orders(client), get_resolver())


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


# ── OAuth2 Callback ────────────────────────────────────────────────────────────

@mcp.custom_route("/callback", methods=["GET"])
async def oauth_callback(request: Request) -> HTMLResponse:
    from eve.auth import exchange_code_for_token, save_token
    from eve.config import get_settings
    settings = get_settings()
    code = request.query_params.get("code", "")
    state = request.query_params.get("state", "")
    if not code:
        return HTMLResponse("No authorization code received.", status_code=400)
    if state != _pending_auth.get("state"):
        return HTMLResponse("State mismatch — possible CSRF.", status_code=400)
    token = await exchange_code_for_token(
        code, _pending_auth["verifier"],
        settings.client_id, settings.client_secret,
        f"{settings.eve_sso_url}/token", settings.callback_url,
    )
    save_token(token, settings.token_path)
    print("Authentication successful. Token saved.")
    _auth_done.set()
    return HTMLResponse("<h1>Authorization complete.</h1><p>You can close this window.</p>")


# ── Web UI ─────────────────────────────────────────────────────────────────────

@mcp.custom_route("/", methods=["GET"])
async def web_ui(request: Request) -> HTMLResponse:
    return HTMLResponse(get_ui_html())


# ── REST API ───────────────────────────────────────────────────────────────────

@mcp.custom_route("/api/status", methods=["GET"])
async def api_status(request: Request) -> JSONResponse:
    return await routes.status(request)


@mcp.custom_route("/api/character", methods=["GET"])
async def api_character_overview(request: Request) -> JSONResponse:
    return await routes.get_character_overview(request)


@mcp.custom_route("/api/assets", methods=["GET"])
async def api_assets(request: Request) -> JSONResponse:
    return await routes.get_assets(request)


@mcp.custom_route("/api/assets/locations", methods=["POST"])
async def api_asset_locations(request: Request) -> JSONResponse:
    return await routes.post_asset_locations(request)


@mcp.custom_route("/api/skills", methods=["GET"])
async def api_skills(request: Request) -> JSONResponse:
    return await routes.get_skills(request)


@mcp.custom_route("/api/skills/queue", methods=["GET"])
async def api_skill_queue(request: Request) -> JSONResponse:
    return await routes.get_skill_queue(request)


@mcp.custom_route("/api/wallet/balance", methods=["GET"])
async def api_wallet_balance(request: Request) -> JSONResponse:
    return await routes.get_wallet_balance(request)


@mcp.custom_route("/api/wallet/transactions", methods=["GET"])
async def api_wallet_transactions(request: Request) -> JSONResponse:
    return await routes.get_wallet_transactions(request)


@mcp.custom_route("/api/wallet/journal", methods=["GET"])
async def api_wallet_journal(request: Request) -> JSONResponse:
    return await routes.get_wallet_journal(request)


@mcp.custom_route("/api/mail", methods=["GET"])
async def api_mail_list(request: Request) -> JSONResponse:
    return await routes.get_mail_list(request)


@mcp.custom_route("/api/mail/send", methods=["POST"])
async def api_send_mail(request: Request) -> JSONResponse:
    return await routes.post_send_mail(request)


@mcp.custom_route("/api/mail/{mail_id}", methods=["GET"])
async def api_mail(request: Request) -> JSONResponse:
    return await routes.get_mail(request)


@mcp.custom_route("/api/notifications", methods=["GET"])
async def api_notifications(request: Request) -> JSONResponse:
    return await routes.get_notifications(request)


@mcp.custom_route("/api/market/orders", methods=["GET"])
async def api_market_orders(request: Request) -> JSONResponse:
    return await routes.get_market_orders(request)


@mcp.custom_route("/api/market/orders", methods=["POST"])
async def api_place_market_order(request: Request) -> JSONResponse:
    return await routes.post_place_market_order(request)


@mcp.custom_route("/api/market/orders/{order_id}", methods=["DELETE"])
async def api_cancel_market_order(request: Request) -> JSONResponse:
    return await routes.delete_cancel_market_order(request)


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)
