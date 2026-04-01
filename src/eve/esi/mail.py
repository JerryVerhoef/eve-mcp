from eve.esi.client import ESIClient


async def get_mail_list(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/mail/")


async def get_mail(client: ESIClient, mail_id: int) -> dict:
    return await client.get_cached(f"/characters/{client.character_id}/mail/{mail_id}/")


async def send_mail(client: ESIClient, mail: dict) -> dict:
    """
    mail dict fields: recipients (list of {recipient_id, recipient_type}), subject, body
    """
    return await client.post(f"/characters/{client.character_id}/mail/", mail)


async def get_notifications(client: ESIClient) -> list:
    return await client.get_cached(f"/characters/{client.character_id}/notifications/")
