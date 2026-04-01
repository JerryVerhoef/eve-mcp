import asyncio

import jwt
from eve.auth import load_token, save_token, refresh_access_token, is_token_expired
from eve.config import get_settings
from eve.esi.client import ESIClient

_auth_done = asyncio.Event()


def _extract_character_id(access_token: str) -> int:
    """Decode JWT to get character ID from the 'sub' claim (format: 'CHARACTER:EVE:1234567890')."""
    decoded = jwt.decode(access_token, options={"verify_signature": False})
    return int(decoded["sub"].split(":")[-1])


async def get_client() -> ESIClient:
    """Returns an authenticated ESIClient, refreshing or re-authing as needed."""
    settings = get_settings()
    token = load_token(settings.token_path)

    if token is None:
        await _auth_done.wait()
        token = load_token(settings.token_path)
        if token is None:
            raise RuntimeError("Auth completed but token still not found.")

    if is_token_expired(token):
        new_token = await refresh_access_token(
            refresh_token=token["refresh_token"],
            client_id=settings.client_id,
            client_secret=settings.client_secret,
            token_url=f"{settings.eve_sso_url}/token",
        )
        # Preserve character_id if already stored in old token
        if "character_id" in token and "character_id" not in new_token:
            new_token["character_id"] = token["character_id"]
        token = new_token
        save_token(token, settings.token_path)

    character_id = token.get("character_id") or _extract_character_id(token["access_token"])
    if "character_id" not in token:
        token["character_id"] = character_id
        save_token(token, settings.token_path)

    try:
        from eve.resolver import get_resolver
        redis = get_resolver().redis
    except RuntimeError:
        redis = None

    return ESIClient(
        access_token=token["access_token"],
        character_id=character_id,
        base_url=settings.esi_base_url,
        redis_client=redis,
    )
