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


async def _startup_auth() -> None:
    await get_client()


def main():
    import asyncio
    asyncio.run(_startup_auth())
    mcp.run()
