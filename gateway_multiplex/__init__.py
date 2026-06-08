"""Swarm Gateway Multiplexer."""

from .router import Router, WorkType, classify_work_type, classify_payload
from .config import RoutingConfig, load_config, ConfigValidationError
from .retry import RetryPolicy, FallbackRouter, DeliverResult, CircuitBreaker
from .multiplexer import GatewayMultiplexer
from .exceptions import NonRetryableError, RetryableError

__all__ = [
    "Router",
    "WorkType",
    "classify_work_type",
    "classify_payload",
    "RoutingConfig",
    "load_config",
    "ConfigValidationError",
    "RetryPolicy",
    "FallbackRouter",
    "DeliverResult",
    "CircuitBreaker",
    "GatewayMultiplexer",
    "NonRetryableError",
    "RetryableError",
]
