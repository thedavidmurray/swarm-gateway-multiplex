"""Discord channel adapter."""

from typing import Any, Dict

import aiohttp

from gateway_multiplex.exceptions import NonRetryableError, RetryableError


class DiscordChannel:
    """Adapter for sending messages to Discord via webhook."""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    @property
    def name(self) -> str:
        return "discord"

    async def send(self, message: str, payload: Dict[str, Any]) -> bool:
        """Send a message to Discord. Returns True on success."""
        content = payload.get("content", message)
        data = {
            "content": content,
            "username": payload.get("username", "Gateway Multiplexer"),
        }
        if payload.get("embeds"):
            data["embeds"] = payload.get("embeds")

        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.webhook_url,
                json=data,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status == 400:
                    raise NonRetryableError(
                        f"Discord 400 Bad Request for webhook"
                    )
                if response.status not in (200, 204):
                    raise RetryableError(
                        f"Discord returned {response.status}"
                    )
                return True

    async def health_check(self) -> bool:
        """Check if Discord webhook is reachable."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.head(
                    self.webhook_url,
                    timeout=aiohttp.ClientTimeout(total=5),
                    headers={"User-Agent": "GatewayMultiplexer/1.0"},
                ) as response:
                    return response.status in (200, 204, 405)
        except Exception:
            return False
