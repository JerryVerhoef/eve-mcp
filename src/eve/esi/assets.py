from eve.esi.client import ESIClient


async def get_assets(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/assets/")


async def get_asset_locations(client: ESIClient, item_ids: list[int]) -> list:
    return await client.post(f"/characters/{client.character_id}/assets/locations/", item_ids)
