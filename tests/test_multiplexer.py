"""Tests for the GatewayMultiplexer high-level class."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from gateway_multiplex.multiplexer import GatewayMultiplexer
from gateway_multiplex.config import RoutingConfig
from gateway_multiplex.retry import RetryPolicy


class TestGatewayMultiplexer:
    @pytest.fixture
    def config(self):
        return RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["discord"], "work_types": ["code"]}
            },
            "channels": {
                "discord": {"type": "discord", "fallback": None}
            }
        })

    @pytest.fixture
    def channels(self):
        ch = MagicMock()
        ch.send = AsyncMock(return_value=True)
        return {"discord": ch}

    @pytest.mark.asyncio
    async def test_send_success(self, config, channels):
        multiplexer = GatewayMultiplexer(config, channels)
        result = await multiplexer.send("Hive", {"title": "Fix bug"})
        assert result.success is True
        assert result.channel_used == "discord"

    @pytest.mark.asyncio
    async def test_send_with_fallback(self, config, channels):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["discord"], "work_types": ["code"]}
            },
            "channels": {
                "discord": {"type": "discord", "fallback": "telegram"},
                "telegram": {"type": "telegram", "fallback": None}
            }
        })
        telegram_ch = MagicMock()
        telegram_ch.send = AsyncMock(return_value=True)
        channels["telegram"] = telegram_ch
        channels["discord"].send = AsyncMock(return_value=False)

        multiplexer = GatewayMultiplexer(config, channels)
        result = await multiplexer.send("Hive", {"title": "Fix bug"})
        assert result.success is True
        assert result.channel_used == "telegram"
        assert result.fallback_used is True

    @pytest.mark.asyncio
    async def test_send_with_retry_policy(self, config, channels):
        policy = RetryPolicy(max_retries=1, backoff_base=0.01)
        multiplexer = GatewayMultiplexer(config, channels, retry_policy=policy)
        result = await multiplexer.send("Hive", {"title": "Fix bug"})
        assert result.success is True
