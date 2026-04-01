import pytest
from unittest.mock import AsyncMock


@pytest.mark.asyncio
async def test_get_mail_list():
    from eve.esi.mail import get_mail_list
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value=[{"mail_id": 1, "subject": "Hello"}])

    result = await get_mail_list(mock_client)
    mock_client.get_cached.assert_called_once_with("/characters/12345/mail/")


@pytest.mark.asyncio
async def test_get_mail():
    from eve.esi.mail import get_mail
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value={"mail_id": 42, "body": "Content"})

    result = await get_mail(mock_client, mail_id=42)
    mock_client.get_cached.assert_called_once_with("/characters/12345/mail/42/")


@pytest.mark.asyncio
async def test_send_mail():
    from eve.esi.mail import send_mail
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.post = AsyncMock(return_value={"mail_id": 99})

    mail = {"recipients": [{"recipient_id": 999, "recipient_type": "character"}], "subject": "Hi", "body": "Hello"}
    await send_mail(mock_client, mail)
    mock_client.post.assert_called_once_with("/characters/12345/mail/", mail)


@pytest.mark.asyncio
async def test_get_notifications():
    from eve.esi.mail import get_notifications
    mock_client = AsyncMock()
    mock_client.character_id = 12345
    mock_client.get_cached = AsyncMock(return_value=[{"notification_id": 1}])

    result = await get_notifications(mock_client)
    mock_client.get_cached.assert_called_once_with("/characters/12345/notifications/")
