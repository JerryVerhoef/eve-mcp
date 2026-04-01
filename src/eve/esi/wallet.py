from eve.esi.client import ESIClient


async def get_wallet_balance(client: ESIClient) -> float:
    return await client.get_cached(f"/characters/{client.character_id}/wallet/")


async def get_wallet_transactions(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/wallet/transactions/")


async def get_wallet_journal(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/wallet/journal/")
