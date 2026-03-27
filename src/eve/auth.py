import json
import time
from pathlib import Path
import httpx


def is_token_expired(token: dict, buffer_seconds: int = 60) -> bool:
    """Returns True if token expires within buffer_seconds."""
    return time.time() >= token["expires_at"] - buffer_seconds


def save_token(token: dict, path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(token, f)


def load_token(path: str) -> dict | None:
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return None


async def refresh_access_token(
    refresh_token: str,
    client_id: str,
    client_secret: str,
    token_url: str,
) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            token_url,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
            },
        )
        response.raise_for_status()
        data = response.json()
        data["expires_at"] = time.time() + data["expires_in"]
        return data
