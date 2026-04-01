from eve.esi.client import ESIClient


async def get_skills(client: ESIClient) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/skills/")


async def get_skill_queue(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/skillqueue/")
