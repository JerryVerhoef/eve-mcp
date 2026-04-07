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
from eve.resolver import get_resolver
from eve.token_manager import get_client


async def status(request: Request) -> JSONResponse:
    token = load_token(get_settings().token_path)
    if token is None:
        return JSONResponse({"authenticated": False})
    return JSONResponse({
        "authenticated": True,
        "character_id": token.get("character_id"),
        "expires_at": token.get("expires_at"),
        "expires_in": max(0, int(token.get("expires_at", 0) - time.time())),
    })


async def build_character_overview(client, resolver) -> dict:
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
    return await enrich_character_overview(assembled, resolver)


async def get_character_overview(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await build_character_overview(client, get_resolver()))


async def get_assets(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_assets(await assets.get_assets(client), get_resolver()))


async def post_asset_locations(request: Request) -> JSONResponse:
    body = await request.json()
    client = await get_client()
    return JSONResponse(await assets.get_asset_locations(client, body.get("item_ids", [])))


async def get_skills(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_skills(await skills.get_skills(client), get_resolver()))


async def get_skill_queue(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_skill_queue(await skills.get_skill_queue(client), get_resolver()))


async def get_wallet_balance(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse({"balance": await wallet.get_wallet_balance(client)})


async def get_wallet_transactions(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_wallet_transactions(await wallet.get_wallet_transactions(client), get_resolver()))


async def get_wallet_journal(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_wallet_journal(await wallet.get_wallet_journal(client), get_resolver()))


async def get_mail_list(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_mail_list(await mail.get_mail_list(client), get_resolver()))


async def get_mail(request: Request) -> JSONResponse:
    mail_id = int(request.path_params["mail_id"])
    client = await get_client()
    return JSONResponse(await mail.get_mail(client, mail_id))


async def post_send_mail(request: Request) -> JSONResponse:
    body = await request.json()
    if not body.get("confirm"):
        return JSONResponse({"error": "Set confirm=true to send this mail."}, status_code=400)
    client = await get_client()
    mail_data = {
        "subject": body["subject"],
        "body": body["body"],
        "recipients": [
            {"recipient_id": rid, "recipient_type": body.get("recipient_type", "character")}
            for rid in body["recipient_ids"]
        ],
    }
    return JSONResponse(await mail.send_mail(client, mail_data))


async def get_notifications(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_notifications(await mail.get_notifications(client), get_resolver()))


async def get_market_orders(request: Request) -> JSONResponse:
    client = await get_client()
    return JSONResponse(await enrich_market_orders(await market.get_market_orders(client), get_resolver()))


async def post_place_market_order(request: Request) -> JSONResponse:
    body = await request.json()
    if not body.get("confirm"):
        return JSONResponse({"error": "Set confirm=true to place this order."}, status_code=400)
    client = await get_client()
    order = {
        "type_id": body["type_id"],
        "price": body["price"],
        "volume_remain": body["volume"],
        "is_buy_order": body["is_buy_order"],
        "duration": body["duration"],
        "station_id": body["station_id"],
    }
    return JSONResponse(await market.place_market_order(client, order))


async def delete_cancel_market_order(request: Request) -> JSONResponse:
    body = await request.json()
    if not body.get("confirm"):
        return JSONResponse({"error": "Set confirm=true to cancel this order."}, status_code=400)
    order_id = int(request.path_params["order_id"])
    client = await get_client()
    await market.cancel_market_order(client, order_id)
    return JSONResponse({"status": "cancelled", "order_id": order_id})
