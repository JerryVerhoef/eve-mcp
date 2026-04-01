import httpx
import redis.asyncio as aioredis

_ESI_NAMES_URL = "https://esi.evetech.net/latest/universe/names/"
_STRUCTURE_ID_THRESHOLD = 1_000_000_000_000
_CACHE_TTL = 86400  # 24 hours


class NameResolver:
    def __init__(self, redis_client: aioredis.Redis):
        self.redis = redis_client

    async def resolve(self, ids: list[int]) -> dict[int, str]:
        if not ids:
            return {}

        unique_ids = list(set(ids))
        keys = [f"eve:name:{id_}" for id_ in unique_ids]
        cached_values = await self.redis.mget(keys)

        names: dict[int, str] = {}
        misses: list[int] = []
        for id_, value in zip(unique_ids, cached_values):
            if value is not None:
                names[id_] = value.decode()
            else:
                misses.append(id_)

        if misses:
            normal_ids = [id_ for id_ in misses if id_ < _STRUCTURE_ID_THRESHOLD]

            esi_resolved: dict[int, str] = {}
            if normal_ids:
                async with httpx.AsyncClient() as client:
                    response = await client.post(
                        _ESI_NAMES_URL,
                        json=normal_ids,
                        headers={"Content-Type": "application/json"},
                    )
                    if response.status_code == 200:
                        for item in response.json():
                            esi_resolved[item["id"]] = item["name"]

            # Cache only ESI-resolved names (not fallbacks)
            if esi_resolved:
                pipe = self.redis.pipeline()
                for id_, name in esi_resolved.items():
                    pipe.setex(f"eve:name:{id_}", _CACHE_TTL, name)
                await pipe.execute()

            # Build final mapping: ESI-resolved + fallback for the rest
            fetched: dict[int, str] = {}
            for id_ in misses:
                fetched[id_] = esi_resolved.get(id_, str(id_))

            names.update(fetched)

        return names
