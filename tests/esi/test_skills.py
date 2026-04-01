import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_skills_calls_esi():
    from eve.esi.skills import get_skills
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value={"total_sp": 1000000, "skills": []})

    result = await get_skills(mock_client)
    mock_client.get_cached.assert_called_once_with("/characters/12345/skills/")
    assert result["total_sp"] == 1000000


@pytest.mark.asyncio
async def test_get_skill_queue_calls_esi():
    from eve.esi.skills import get_skill_queue
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value=[{"skill_id": 3300, "queue_position": 0}])

    result = await get_skill_queue(mock_client)
    mock_client.get_cached.assert_called_once_with("/characters/12345/skillqueue/")
    assert result[0]["skill_id"] == 3300
