# tests/test_server.py
import pytest
import asyncio


def test_server_has_expected_tools():
    from eve.server import mcp
    tools = asyncio.run(mcp.list_tools())
    tool_names = [t.name for t in tools]
    expected = [
        "get_character_overview",
        "get_assets",
        "get_asset_locations",
        "get_skills",
        "get_skill_queue",
        "get_wallet_balance",
        "get_wallet_transactions",
        "get_wallet_journal",
        "get_mail_list",
        "get_mail",
        "send_mail",
        "get_notifications",
        "get_market_orders",
        "place_market_order",
        "cancel_market_order",
    ]
    for name in expected:
        assert name in tool_names, f"Tool '{name}' not registered"
