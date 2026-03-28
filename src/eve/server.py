from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse, HTMLResponse

from eve.token_manager import get_client
from eve.esi import assets, skills, wallet, mail, market
from eve import routes
from eve.ui import get_ui_html

mcp = FastMCP("eve")


# ── MCP Tools ─────────────────────────────────────────────────────────────────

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


# ── Web UI ─────────────────────────────────────────────────────────────────────

@mcp.custom_route("/", methods=["GET"])
async def web_ui(request: Request) -> HTMLResponse:
    return HTMLResponse(get_ui_html())


# ── REST API ───────────────────────────────────────────────────────────────────

@mcp.custom_route("/api/status", methods=["GET"])
async def api_status(request: Request) -> JSONResponse:
    return await routes.status(request)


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

async def _startup_auth() -> None:
    await get_client()


def main():
    import asyncio
    asyncio.run(_startup_auth())
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)
