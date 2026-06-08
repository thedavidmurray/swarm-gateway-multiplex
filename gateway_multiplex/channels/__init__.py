"""Channel adapters for Discord, Telegram, and GitHub."""

from .discord import DiscordChannel
from .telegram import TelegramChannel
from .github import GitHubChannel

__all__ = ["DiscordChannel", "TelegramChannel", "GitHubChannel"]
