"""Tests for channel adapters."""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from gateway_multiplex.channels.discord import DiscordChannel
from gateway_multiplex.channels.telegram import TelegramChannel
from gateway_multiplex.channels.github import GitHubChannel
from gateway_multiplex.exceptions import NonRetryableError, RetryableError


def _mock_aiohttp_session():
    """Return a mock aiohttp ClientSession that supports async context manager usage."""
    mock_response = MagicMock()
    mock_post_ctx = MagicMock()
    mock_post_ctx.__aenter__ = AsyncMock(return_value=mock_response)
    mock_post_ctx.__aexit__ = AsyncMock(return_value=False)
    mock_session = MagicMock()
    mock_session.post = MagicMock(return_value=mock_post_ctx)
    mock_session_ctx = MagicMock()
    mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session_ctx.__aexit__ = AsyncMock(return_value=False)
    mock_cls = MagicMock(return_value=mock_session_ctx)
    return mock_cls, mock_response


def _mock_aiohttp_session_for_health(status=200):
    """Return a mock aiohttp ClientSession for health checks."""
    mock_response = MagicMock()
    mock_response.status = status
    mock_get_ctx = MagicMock()
    mock_get_ctx.__aenter__ = AsyncMock(return_value=mock_response)
    mock_get_ctx.__aexit__ = AsyncMock(return_value=False)
    mock_session = MagicMock()
    mock_session.head = MagicMock(return_value=mock_get_ctx)
    mock_session.get = MagicMock(return_value=mock_get_ctx)
    mock_session_ctx = MagicMock()
    mock_session_ctx.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session_ctx.__aexit__ = AsyncMock(return_value=False)
    mock_cls = MagicMock(return_value=mock_session_ctx)
    return mock_cls


class TestDiscordChannel:
    @pytest.fixture
    def channel(self):
        return DiscordChannel(webhook_url="https://discord.com/api/webhooks/123/abc")

    def test_name(self, channel):
        assert channel.name == "discord"

    @pytest.mark.asyncio
    async def test_send_success(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 204
        with patch("gateway_multiplex.channels.discord.aiohttp.ClientSession", mock_cls):
            result = await channel.send("test message", {"title": "test"})
            assert result is True
            mock_cls.return_value.__aenter__.return_value.post.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_success_with_embeds(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 204
        with patch("gateway_multiplex.channels.discord.aiohttp.ClientSession", mock_cls):
            result = await channel.send("test message", {"title": "test", "embeds": [{"title": "embed"}]})
            assert result is True

    @pytest.mark.asyncio
    async def test_send_retryable_error(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 500
        with patch("gateway_multiplex.channels.discord.aiohttp.ClientSession", mock_cls):
            with pytest.raises(RetryableError):
                await channel.send("test message", {"title": "test"})

    @pytest.mark.asyncio
    async def test_send_non_retryable_error(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 400
        with patch("gateway_multiplex.channels.discord.aiohttp.ClientSession", mock_cls):
            with pytest.raises(NonRetryableError):
                await channel.send("test message", {"title": "test"})

    @pytest.mark.asyncio
    async def test_send_exception(self, channel):
        mock_cls = MagicMock()
        mock_cls.return_value.__aenter__ = AsyncMock(side_effect=Exception("Connection error"))
        with patch("gateway_multiplex.channels.discord.aiohttp.ClientSession", mock_cls):
            with pytest.raises(Exception):
                await channel.send("test message", {"title": "test"})

    @pytest.mark.asyncio
    async def test_health_check(self, channel):
        mock_cls = _mock_aiohttp_session_for_health(200)
        with patch("gateway_multiplex.channels.discord.aiohttp.ClientSession", mock_cls):
            result = await channel.health_check()
            assert result is True

    @pytest.mark.asyncio
    async def test_health_check_failure(self, channel):
        mock_cls = MagicMock()
        mock_cls.return_value.__aenter__ = AsyncMock(side_effect=Exception("timeout"))
        with patch("gateway_multiplex.channels.discord.aiohttp.ClientSession", mock_cls):
            result = await channel.health_check()
            assert result is False


class TestTelegramChannel:
    @pytest.fixture
    def channel(self):
        return TelegramChannel(bot_token="test_token", chat_id="123456")

    def test_name(self, channel):
        assert channel.name == "telegram"

    @pytest.mark.asyncio
    async def test_send_success(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 200
        with patch("gateway_multiplex.channels.telegram.aiohttp.ClientSession", mock_cls):
            result = await channel.send("test message", {"title": "test"})
            assert result is True

    @pytest.mark.asyncio
    async def test_send_retryable_error(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 500
        with patch("gateway_multiplex.channels.telegram.aiohttp.ClientSession", mock_cls):
            with pytest.raises(RetryableError):
                await channel.send("test message", {"title": "test"})

    @pytest.mark.asyncio
    async def test_send_non_retryable_error(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 400
        with patch("gateway_multiplex.channels.telegram.aiohttp.ClientSession", mock_cls):
            with pytest.raises(NonRetryableError):
                await channel.send("test message", {"title": "test"})

    @pytest.mark.asyncio
    async def test_health_check(self, channel):
        mock_cls = _mock_aiohttp_session_for_health(200)
        with patch("gateway_multiplex.channels.telegram.aiohttp.ClientSession", mock_cls):
            result = await channel.health_check()
            assert result is True

    @pytest.mark.asyncio
    async def test_health_check_failure(self, channel):
        mock_cls = MagicMock()
        mock_cls.return_value.__aenter__ = AsyncMock(side_effect=Exception("timeout"))
        with patch("gateway_multiplex.channels.telegram.aiohttp.ClientSession", mock_cls):
            result = await channel.health_check()
            assert result is False


class TestGitHubChannel:
    @pytest.fixture
    def channel(self):
        return GitHubChannel(
            token="ghp_test",
            repo="nousresearch/edgeless",
            issue_fallback=True
        )

    def test_name(self, channel):
        assert channel.name == "github"

    @pytest.mark.asyncio
    async def test_send_to_pr_comment(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 201
        with patch("gateway_multiplex.channels.github.aiohttp.ClientSession", mock_cls):
            result = await channel.send("test", {"pr_number": 42, "title": "test"})
            assert result is True

    @pytest.mark.asyncio
    async def test_send_to_issue(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 201
        with patch("gateway_multiplex.channels.github.aiohttp.ClientSession", mock_cls):
            result = await channel.send("test", {"title": "test", "work_type": "architecture"})
            assert result is True

    @pytest.mark.asyncio
    async def test_send_no_pr_no_issue(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 201
        with patch("gateway_multiplex.channels.github.aiohttp.ClientSession", mock_cls):
            result = await channel.send("test", {"title": "test", "work_type": "code"})
            assert result is True

    @pytest.mark.asyncio
    async def test_send_no_url_raises_non_retryable(self, channel):
        channel.issue_fallback = False
        with pytest.raises(NonRetryableError):
            await channel.send("test", {"title": "test", "work_type": "code"})

    @pytest.mark.asyncio
    async def test_send_retryable_error(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 500
        with patch("gateway_multiplex.channels.github.aiohttp.ClientSession", mock_cls):
            with pytest.raises(RetryableError):
                await channel.send("test", {"pr_number": 42, "title": "test"})

    @pytest.mark.asyncio
    async def test_send_non_retryable_error(self, channel):
        mock_cls, mock_response = _mock_aiohttp_session()
        mock_response.status = 400
        with patch("gateway_multiplex.channels.github.aiohttp.ClientSession", mock_cls):
            with pytest.raises(NonRetryableError):
                await channel.send("test", {"pr_number": 42, "title": "test"})

    @pytest.mark.asyncio
    async def test_health_check(self, channel):
        mock_cls = _mock_aiohttp_session_for_health(200)
        with patch("gateway_multiplex.channels.github.aiohttp.ClientSession", mock_cls):
            result = await channel.health_check()
            assert result is True

    @pytest.mark.asyncio
    async def test_health_check_failure(self, channel):
        mock_cls = MagicMock()
        mock_cls.return_value.__aenter__ = AsyncMock(side_effect=Exception("timeout"))
        with patch("gateway_multiplex.channels.github.aiohttp.ClientSession", mock_cls):
            result = await channel.health_check()
            assert result is False
