from eve.esi.client import ESIClient


async def get_market_orders(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/orders/")


async def place_market_order(client: ESIClient, order: dict) -> dict:
    """
    order dict fields: type_id, price, volume_remain, is_buy_order, duration, station_id
    """
    return await client.post(f"/characters/{client.character_id}/orders/", order)


async def cancel_market_order(client: ESIClient, order_id: int) -> None:
    await client.delete(f"/characters/{client.character_id}/orders/{order_id}/")
