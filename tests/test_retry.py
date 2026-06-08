"""Tests for retry and fallback logic."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import asyncio

from gateway_multiplex.retry import RetryPolicy, FallbackRouter, DeliverResult, CircuitBreaker
from gateway_multiplex.channels.discord import DiscordChannel
from gateway_multiplex.channels.telegram import TelegramChannel
from gateway_multiplex.channels.github import GitHubChannel
from gateway_multiplex.exceptions import NonRetryableError


class TestRetryPolicy:
    def test_defaults(self):
        policy = RetryPolicy()
        assert policy.max_retries == 3
        assert policy.backoff_base == 1.0
        assert policy.backoff_multiplier == 2.0
        assert policy.max_backoff == 30.0
        assert policy.jitter_fraction == 0.25

    def test_custom_values(self):
        policy = RetryPolicy(max_retries=5, backoff_base=0.5, backoff_multiplier=1.5, max_backoff=10.0)
        assert policy.max_retries == 5
        assert policy.backoff_base == 0.5
        assert policy.backoff_multiplier == 1.5
        assert policy.max_backoff == 10.0

    def test_backoff_calculation(self):
        policy = RetryPolicy()
        assert policy.backoff(0) >= 1.0
        assert policy.backoff(0) <= 1.25
        assert policy.backoff(10) == 30.0  # capped at max_backoff (with jitter)
        assert policy.backoff(10) <= 30.0

    def test_backoff_has_jitter(self):
        policy = RetryPolicy()
        delays = [policy.backoff(0) for _ in range(10)]
        assert len(set(delays)) > 1  # jitter should produce different values


class TestCircuitBreaker:
    def test_defaults(self):
        cb = CircuitBreaker()
        assert cb.failure_threshold == 3
        assert cb.recovery_timeout == 30.0

    def test_is_open_initially(self):
        cb = CircuitBreaker()
        assert cb.is_open("discord") is False

    def test_opens_after_threshold(self):
        cb = CircuitBreaker(failure_threshold=2)
        cb.record_failure("discord")
        assert cb.is_open("discord") is False
        cb.record_failure("discord")
        assert cb.is_open("discord") is True

    def test_closes_after_recovery(self):
        cb = CircuitBreaker(failure_threshold=2, recovery_timeout=0.01)
        cb.record_failure("discord")
        cb.record_failure("discord")
        assert cb.is_open("discord") is True
        import time
        time.sleep(0.02)
        assert cb.is_open("discord") is False

    def test_record_success_resets(self):
        cb = CircuitBreaker(failure_threshold=2)
        cb.record_failure("discord")
        cb.record_success("discord")
        assert cb.is_open("discord") is False


class TestFallbackRouter:
    @pytest.fixture
    def primary(self):
        ch = MagicMock(spec=DiscordChannel)
        ch.name = "discord"
        ch.send = AsyncMock(return_value=True)
        return ch

    @pytest.fixture
    def fallback(self):
        ch = MagicMock(spec=TelegramChannel)
        ch.name = "telegram"
        ch.send = AsyncMock(return_value=True)
        return ch

    @pytest.fixture
    def last_resort(self):
        ch = MagicMock(spec=GitHubChannel)
        ch.name = "github"
        ch.send = AsyncMock(return_value=True)
        return ch

    @pytest.fixture
    def router(self, primary, fallback, last_resort):
        return FallbackRouter(
            channels={"discord": primary, "telegram": fallback, "github": last_resort},
            retry_policy=RetryPolicy(max_retries=1, backoff_base=0.01)
        )

    @pytest.mark.asyncio
    async def test_deliver_primary_success(self, router, primary, fallback):
        result = await router.deliver("discord", ["telegram"], "msg", {})
        assert result.success is True
        assert result.channel_used == "discord"
        assert result.attempts == 1
        assert result.fallback_used is False
        primary.send.assert_called_once()
        fallback.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_deliver_fallback_on_primary_failure(self, router, primary, fallback):
        primary.send.return_value = False
        result = await router.deliver("discord", ["telegram"], "msg", {})
        assert result.success is True
        assert result.channel_used == "telegram"
        assert result.fallback_used is True
        assert primary.send.call_count == 2  # 1 initial + 1 retry
        fallback.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_deliver_all_fail(self, router, primary, fallback, last_resort):
        primary.send.return_value = False
        fallback.send.return_value = False
        result = await router.deliver("discord", ["telegram"], "msg", {})
        assert result.success is False
        assert result.channel_used is None
        assert result.fallback_used is True
        assert primary.send.call_count == 2
        assert fallback.send.call_count == 2
        last_resort.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_deliver_primary_exception_then_fallback(self, router, primary, fallback):
        primary.send.side_effect = Exception("boom")
        result = await router.deliver("discord", ["telegram"], "msg", {})
        assert result.success is True
        assert result.channel_used == "telegram"
        assert result.fallback_used is True

    @pytest.mark.asyncio
    async def test_deliver_no_fallbacks_all_fail(self, router, primary):
        primary.send.return_value = False
        result = await router.deliver("discord", [], "msg", {})
        assert result.success is False
        assert result.channel_used is None
        assert result.fallback_used is False
        assert primary.send.call_count == 2

    @pytest.mark.asyncio
    async def test_deliver_with_three_fallbacks(self, router, primary, fallback, last_resort):
        primary.send.return_value = False
        fallback.send.return_value = False
        last_resort.send.return_value = True
        result = await router.deliver("discord", ["telegram", "github"], "msg", {})
        assert result.success is True
        assert result.channel_used == "github"
        assert result.fallback_used is True

    @pytest.mark.asyncio
    async def test_deliver_with_multiple_retries(self, router, primary):
        router.retry_policy = RetryPolicy(max_retries=2, backoff_base=0.01)
        primary.send.return_value = False
        result = await router.deliver("discord", [], "msg", {})
        assert result.success is False
        assert primary.send.call_count == 3  # 1 initial + 2 retries

    @pytest.mark.asyncio
    async def test_deliver_non_retryable_propagates(self, router, primary, fallback):
        primary.send.side_effect = NonRetryableError("bad request")
        with pytest.raises(NonRetryableError):
            await router.deliver("discord", ["telegram"], "msg", {})
        fallback.send.assert_not_called()

    @pytest.mark.asyncio
    async def test_deliver_circuit_breaker_opens(self, primary, fallback):
        cb = CircuitBreaker(failure_threshold=2)
        router = FallbackRouter(
            channels={"discord": primary, "telegram": fallback},
            retry_policy=RetryPolicy(max_retries=1, backoff_base=0.01),
            circuit_breaker=cb,
        )
        primary.send.return_value = False
        result = await router.deliver("discord", ["telegram"], "msg", {})
        assert result.success is True
        assert result.channel_used == "telegram"
        # Circuit should be open now after 2 failures
        assert cb.is_open("discord") is True
        result2 = await router.deliver("discord", ["telegram"], "msg", {})
        assert result2.channel_used == "telegram"
        assert primary.send.call_count == 2  # only the first delivery tried primary

    @pytest.mark.asyncio
    async def test_deliver_timeout(self, router, primary):
        primary.send = AsyncMock(side_effect=asyncio.sleep(20))
        result = await router.deliver("discord", [], "msg", {})
        assert result.success is False
        assert primary.send.call_count == 2

    @pytest.mark.asyncio
    async def test_deliver_missing_channel_skips(self, router):
        result = await router.deliver("missing", [], "msg", {})
        assert result.success is False
        assert result.channel_used is None
        assert result.attempts == 2  # 1 initial + 1 retry

    def test_deliver_result_repr(self):
        result = DeliverResult(success=True, channel_used="discord", attempts=1, fallback_used=False)
        assert repr(result) == "DeliverResult(success=True, channel='discord', attempts=1, fallback=False)"
