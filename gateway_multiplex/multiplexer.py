"""High-level GatewayMultiplexer that wires Router + FallbackRouter + channels."""

from typing import Any, Dict, Optional

from .config import RoutingConfig
from .retry import FallbackRouter, RetryPolicy, DeliverResult
from .router import Router


class GatewayMultiplexer:
    """Orchestrates routing and delivery across multiple channels."""

    def __init__(
        self,
        config: RoutingConfig,
        channels: Dict[str, Any],
        retry_policy: Optional[RetryPolicy] = None,
    ):
        self.router = Router(config)
        self.fallback_router = FallbackRouter(channels, retry_policy)

    async def send(self, agent: str, payload: Dict[str, Any]) -> DeliverResult:
        """Route and deliver a message to the appropriate channel(s)."""
        route = self.router.route(agent, payload)
        return await self.fallback_router.deliver(
            route.primary,
            route.fallbacks,
            payload.get("title", ""),
            payload,
        )
