# tests/test_config.py
import pytest
from unittest.mock import patch
import os

def test_config_loads_from_env():
    with patch.dict(os.environ, {
        "EVE_CLIENT_ID": "test_id",
        "EVE_CLIENT_SECRET": "test_secret",
        "EVE_CALLBACK_URL": "http://localhost:8234/callback",
        "EVE_SCOPES": "esi-assets.read_assets.v1",
    }):
        from eve.config import Settings
        s = Settings()
        assert s.client_id == "test_id"
        assert s.client_secret == "test_secret"
        assert s.callback_url == "http://localhost:8234/callback"
        assert "esi-assets.read_assets.v1" in s.scopes

def test_redis_url_default():
    from eve.config import Settings
    s = Settings(client_id="x", client_secret="y")
    assert s.redis_url == "redis://redis:6379"
