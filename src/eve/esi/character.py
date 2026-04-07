from eve.esi.client import ESIClient


async def get_character_info(client: ESIClient) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/")


async def get_corporation_info(client: ESIClient, corp_id: int) -> dict:
    return await client.get_cached(f"/corporations/{corp_id}/")


async def get_alliance_info(client: ESIClient, alliance_id: int) -> dict:
    return await client.get_cached(f"/alliances/{alliance_id}/")


async def get_location(client: ESIClient) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/location/")


async def get_ship(client: ESIClient) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/ship/")
