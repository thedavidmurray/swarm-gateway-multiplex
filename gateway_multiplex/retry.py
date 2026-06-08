"""Retry and fallback logic for the gateway multiplexer."""

import asyncio
import logging
import random
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from gateway_multiplex.exceptions import NonRetryableError

logger = logging.getLogger(__name__)


@dataclass
class RetryPolicy:
    """Configuration for retry behavior."""

    max_retries: int = 3
    backoff_base: float = 1.0
    backoff_multiplier: float = 2.0
    max_backoff: float = 30.0
    jitter_fraction: float = 0.25

    def backoff(self, attempt: int) -> float:
        """Calculate backoff delay for a given attempt with jitter."""
        delay = self.backoff_base * (self.backoff_multiplier ** attempt)
        delay = min(delay, self.max_backoff)
        jitter = delay * self.jitter_fraction * random.random()
        return min(delay + jitter, self.max_backoff)


@dataclass
class DeliverResult:
    """Result of a message delivery attempt."""

    success: bool
    channel_used: Optional[str]
    attempts: int
    fallback_used: bool

    def __repr__(self) -> str:
        return (
            f"DeliverResult(success={self.success}, channel='{self.channel_used}', "
            f"attempts={self.attempts}, fallback={self.fallback_used})"
        )


class CircuitBreaker:
    """Simple circuit breaker that tracks consecutive failures per channel."""

    def __init__(self, failure_threshold: int = 3, recovery_timeout: float = 30.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._failures: Dict[str, int] = {}
        self._last_failure_time: Dict[str, float] = {}

    def is_open(self, channel_name: str) -> bool:
        """Return True if the circuit is open for this channel."""
        failures = self._failures.get(channel_name, 0)
        if failures < self.failure_threshold:
            return False
        last_time = self._last_failure_time.get(channel_name, 0)
        if time.monotonic() - last_time > self.recovery_timeout:
            # Half-open: allow a trial request
            self._failures[channel_name] = 0
            del self._last_failure_time[channel_name]
            return False
        return True

    def record_failure(self, channel_name: str) -> None:
        self._failures[channel_name] = self._failures.get(channel_name, 0) + 1
        self._last_failure_time[channel_name] = time.monotonic()

    def record_success(self, channel_name: str) -> None:
        if channel_name in self._failures:
            del self._failures[channel_name]
        if channel_name in self._last_failure_time:
            del self._last_failure_time[channel_name]


class FallbackRouter:
    """Handles delivery with retry and fallback to alternate channels."""

    def __init__(
        self,
        channels: Dict[str, Any],
        retry_policy: Optional[RetryPolicy] = None,
        circuit_breaker: Optional[CircuitBreaker] = None,
    ):
        self.channels = channels
        self.retry_policy = retry_policy or RetryPolicy()
        self.circuit_breaker = circuit_breaker or CircuitBreaker()

    async def _try_channel(
        self, channel_name: str, message: str, payload: Dict[str, Any]
    ) -> bool:
        channel = self.channels.get(channel_name)
        if channel is None:
            logger.warning("Channel not found: %s", channel_name)
            return False

        if self.circuit_breaker.is_open(channel_name):
            logger.warning("Circuit breaker open for channel: %s", channel_name)
            return False

        try:
            result = await asyncio.wait_for(
                channel.send(message, payload), timeout=10
            )
            if result:
                self.circuit_breaker.record_success(channel_name)
            else:
                self.circuit_breaker.record_failure(channel_name)
            return result
        except NonRetryableError:
            logger.error(
                "Non-retryable error on channel %s", channel_name, exc_info=True
            )
            self.circuit_breaker.record_failure(channel_name)
            raise
        except Exception:
            logger.warning(
                "Retryable error on channel %s", channel_name, exc_info=True
            )
            self.circuit_breaker.record_failure(channel_name)
            return False

    async def deliver(
        self,
        primary_channel: str,
        fallback_channels: List[str],
        message: str,
        payload: Dict[str, Any],
    ) -> DeliverResult:
        """Deliver message with retry and fallback logic."""
        total_attempts = 0
        fallback_used = False

        # Try primary channel
        for attempt in range(self.retry_policy.max_retries + 1):
            total_attempts += 1
            success = await self._try_channel(primary_channel, message, payload)
            if success:
                return DeliverResult(
                    success=True,
                    channel_used=primary_channel,
                    attempts=total_attempts,
                    fallback_used=fallback_used,
                )
            if attempt < self.retry_policy.max_retries:
                await asyncio.sleep(self.retry_policy.backoff(attempt))

        # Try fallbacks
        for fallback in fallback_channels:
            fallback_used = True
            for attempt in range(self.retry_policy.max_retries + 1):
                total_attempts += 1
                success = await self._try_channel(fallback, message, payload)
                if success:
                    return DeliverResult(
                        success=True,
                        channel_used=fallback,
                        attempts=total_attempts,
                        fallback_used=fallback_used,
                    )
                if attempt < self.retry_policy.max_retries:
                    await asyncio.sleep(self.retry_policy.backoff(attempt))

        return DeliverResult(
            success=False,
            channel_used=None,
            attempts=total_attempts,
            fallback_used=fallback_used,
        )
