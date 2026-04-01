# src/eve/config.py
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    client_id: str
    client_secret: str
    callback_url: str = "http://eve.localhost/callback"
    scopes: str = ""
    token_path: str = "tokens/token.json"
    esi_base_url: str = "https://esi.evetech.net/latest"
    eve_sso_url: str = "https://login.eveonline.com/v2/oauth"
    redis_url: str = "redis://redis:6379"

    model_config = {"env_prefix": "EVE_"}

    @property
    def scope_list(self) -> list[str]:
        return self.scopes.split() if self.scopes else []


@lru_cache
def get_settings() -> Settings:
    return Settings()
