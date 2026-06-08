"""Telegram channel adapter."""

from typing import Any, Dict

import aiohttp

from gateway_multiplex.exceptions import NonRetryableError, RetryableError


class TelegramChannel:
    """Adapter for sending messages to Telegram via Bot API."""

    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"

    @property
    def name(self) -> str:
        return "telegram"

    async def send(self, message: str, payload: Dict[str, Any]) -> bool:
        """Send a message to Telegram. Returns True on success."""
        text = payload.get("text", message)
        data = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": payload.get("parse_mode", "HTML"),
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.api_url,
                data=data,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status == 400:
                    raise NonRetryableError(
                        f"Telegram 400 Bad Request for chat {self.chat_id}"
                    )
                if response.status != 200:
                    raise RetryableError(
                        f"Telegram returned {response.status}"
                    )
                return True

    async def health_check(self) -> bool:
        """Check if Telegram API is reachable."""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.head(
                    "https://api.telegram.org",
                    timeout=aiohttp.ClientTimeout(total=5),
                    headers={"User-Agent": "GatewayMultiplexer/1.0"},
                ) as response:
                    return response.status in (200, 405)
        except Exception:
            return False
