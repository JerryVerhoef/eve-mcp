import json
import httpx
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime


class ESIClient:
    def __init__(
        self,
        access_token: str,
        character_id: int,
        base_url: str = "https://esi.evetech.net/latest",
        redis_client=None,
    ):
        self.access_token = access_token
        self.character_id = character_id
        self.base_url = base_url.rstrip("/")
        self.redis = redis_client

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _fetch(self, path: str, params: dict | None = None) -> httpx.Response:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}{path}",
                headers=self._headers(),
                params=params or {},
            )
            response.raise_for_status()
            return response

    async def get(self, path: str, params: dict | None = None) -> dict | list:
        return (await self._fetch(path, params)).json()

    async def get_cached(self, path: str, params: dict | None = None) -> dict | list:
        # Cache key is path-only. If params are ever used, extend the key to include them
        # (e.g. sorted query string) to avoid cache collisions across different param sets.
        key = f"esi:{path}"

        if self.redis is not None:
            cached = await self.redis.get(key)
            if cached is not None:
                return json.loads(cached)

        response = await self._fetch(path, params)
        data = response.json()

        if self.redis is not None:
            expires_header = response.headers.get("Expires")
            if expires_header:
                try:
                    ttl = int(
                        (parsedate_to_datetime(expires_header) - datetime.now(timezone.utc))
                        .total_seconds()
                    )
                except Exception:
                    ttl = 0
                if ttl > 0:
                    await self.redis.setex(key, ttl, json.dumps(data))

        return data

    async def post(self, path: str, body: dict) -> dict | list | None:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}{path}",
                headers=self._headers(),
                json=body,
            )
            response.raise_for_status()
            if response.content:
                return response.json()
            return None

    async def delete(self, path: str) -> None:
        async with httpx.AsyncClient() as client:
            response = await client.delete(
                f"{self.base_url}{path}",
                headers=self._headers(),
            )
            response.raise_for_status()
