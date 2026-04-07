import itertools
import logging

import httpx
import redis.asyncio as aioredis

_ESI_NAMES_URL = "https://esi.evetech.net/latest/universe/names/"
_STRUCTURE_ID_THRESHOLD = 1_000_000_000_000
_CACHE_TTL = 86400  # 24 hours

_logger = logging.getLogger(__name__)


def _chunk(lst: list, size: int):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]


class NameResolver:
    def __init__(self, redis_client: aioredis.Redis):
        self.redis = redis_client

    async def resolve(self, ids: list[int]) -> dict[int, str]:
        if not ids:
            return {}
        try:
            unique_ids = list(set(ids))
            keys = [f"eve:name:{id_}" for id_ in unique_ids]
            cached_values = await self.redis.mget(keys)

            names: dict[int, str] = {}
            misses: list[int] = []
            for id_, value in zip(unique_ids, cached_values):
                if value is not None:
                    names[id_] = value
                else:
                    misses.append(id_)

            if misses:
                normal_ids = [id_ for id_ in misses if id_ < _STRUCTURE_ID_THRESHOLD]

                esi_resolved: dict[int, str] = {}
                if normal_ids:
                    for chunk in _chunk(normal_ids, 1000):
                        async with httpx.AsyncClient() as client:
                            response = await client.post(
                                _ESI_NAMES_URL,
                                json=chunk,
                                headers={"Content-Type": "application/json"},
                            )
                            if response.status_code == 200:
                                for item in response.json():
                                    esi_resolved[item["id"]] = item["name"]
                            else:
                                _logger.warning(
                                    "ESI /universe/names/ returned %s: %s",
                                    response.status_code,
                                    response.text[:200],
                                )

                # Cache only ESI-resolved names (not fallbacks)
                if esi_resolved:
                    async with self.redis.pipeline() as pipe:
                        for id_, name in esi_resolved.items():
                            pipe.setex(f"eve:name:{id_}", _CACHE_TTL, name)
                        await pipe.execute()

                # Build final mapping: ESI-resolved + fallback for the rest
                fetched: dict[int, str] = {}
                for id_ in misses:
                    fetched[id_] = esi_resolved.get(id_, str(id_))

                names.update(fetched)

            return names
        except Exception:
            _logger.exception("NameResolver.resolve failed — falling back to str(id) for all IDs")
            return {id_: str(id_) for id_ in ids}


async def enrich_assets(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        if "type_id" in item:
            ids.append(item["type_id"])
        if "location_id" in item:
            ids.append(item["location_id"])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "type_id" in item:
            enriched["type_name"] = names.get(item["type_id"], str(item["type_id"]))
        if "location_id" in item:
            enriched["location_name"] = names.get(item["location_id"], str(item["location_id"]))
        result.append(enriched)
    return result


async def enrich_skills(data: dict, resolver: NameResolver) -> dict:
    ids = [s["skill_id"] for s in data.get("skills", []) if "skill_id" in s]
    names = await resolver.resolve(ids)
    enriched_skills = []
    for skill in data.get("skills", []):
        s = dict(skill)
        if "skill_id" in s:
            s["skill_name"] = names.get(s["skill_id"], str(s["skill_id"]))
        enriched_skills.append(s)
    return {**data, "skills": enriched_skills}


async def enrich_skill_queue(data: list, resolver: NameResolver) -> list:
    ids = [item["skill_id"] for item in data if "skill_id" in item]
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "skill_id" in item:
            enriched["skill_name"] = names.get(item["skill_id"], str(item["skill_id"]))
        result.append(enriched)
    return result


async def enrich_wallet_transactions(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        for field in ("type_id", "location_id", "client_id"):
            if field in item:
                ids.append(item[field])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "type_id" in item:
            enriched["type_name"] = names.get(item["type_id"], str(item["type_id"]))
        if "location_id" in item:
            enriched["location_name"] = names.get(item["location_id"], str(item["location_id"]))
        if "client_id" in item:
            enriched["client_name"] = names.get(item["client_id"], str(item["client_id"]))
        result.append(enriched)
    return result


async def enrich_wallet_journal(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        for field in ("first_party_id", "second_party_id"):
            if field in item:
                ids.append(item[field])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "first_party_id" in item:
            enriched["first_party_name"] = names.get(item["first_party_id"], str(item["first_party_id"]))
        if "second_party_id" in item:
            enriched["second_party_name"] = names.get(item["second_party_id"], str(item["second_party_id"]))
        result.append(enriched)
    return result


async def enrich_market_orders(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        for field in ("type_id", "location_id"):
            if field in item:
                ids.append(item[field])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "type_id" in item:
            enriched["type_name"] = names.get(item["type_id"], str(item["type_id"]))
        if "location_id" in item:
            enriched["location_name"] = names.get(item["location_id"], str(item["location_id"]))
        result.append(enriched)
    return result


async def enrich_mail_list(data: list, resolver: NameResolver) -> list:
    ids = []
    for item in data:
        if "from" in item:
            ids.append(item["from"])
        for r in item.get("recipients", []):
            if "recipient_id" in r:
                ids.append(r["recipient_id"])
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "from" in item:
            enriched["from_name"] = names.get(item["from"], str(item["from"]))
        if "recipients" in item:
            enriched["recipients"] = [
                {**r, "recipient_name": names.get(r["recipient_id"], str(r["recipient_id"]))}
                if "recipient_id" in r else r
                for r in item["recipients"]
            ]
        result.append(enriched)
    return result


async def enrich_notifications(data: list, resolver: NameResolver) -> list:
    ids = [item["sender_id"] for item in data if "sender_id" in item]
    names = await resolver.resolve(ids)
    result = []
    for item in data:
        enriched = dict(item)
        if "sender_id" in item:
            enriched["sender_name"] = names.get(item["sender_id"], str(item["sender_id"]))
        result.append(enriched)
    return result


async def enrich_character_overview(data: dict, resolver: NameResolver) -> dict:
    ids = [data["location"]["solar_system_id"], data["ship"]["type_id"]]
    station_id = data["location"].get("station_id")
    if station_id is not None:
        ids.append(station_id)

    names = await resolver.resolve(ids)

    result = {**data}
    result["location"] = {**data["location"]}
    result["location"]["solar_system_name"] = names.get(
        data["location"]["solar_system_id"], str(data["location"]["solar_system_id"])
    )
    if station_id is not None:
        result["location"]["station_name"] = names.get(station_id, str(station_id))
    result["ship"] = {**data["ship"]}
    result["ship"]["type_name"] = names.get(data["ship"]["type_id"], str(data["ship"]["type_id"]))
    return result
