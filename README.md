# Gateway Multiplexer

A Python library for routing and delivering messages across multiple channels (Discord, Telegram, GitHub) with retry, fallback, and circuit breaker logic.

## Features

- **Work type classification**: Automatically classifies messages into code, alert, status, research, or architecture work types.
- **Smart routing**: Maps agents to channels based on configuration.
- **Retry and fallback**: Retries failed deliveries with exponential backoff and jitter, then falls back to alternate channels.
- **Circuit breaker**: Tracks consecutive failures per channel and fast-fails to fallback when a channel is unhealthy.
- **Async health checks**: Non-blocking health checks for all channels.
- **Structured logging**: Properly logs retryable and non-retryable errors.

## Installation

```bash
pip install -r requirements.txt
```

For development:

```bash
pip install -e ".[dev]"
```

## Usage

```python
import asyncio
from gateway_multiplex import GatewayMultiplexer, RoutingConfig, load_config
from gateway_multiplex.channels.discord import DiscordChannel
from gateway_multiplex.channels.telegram import TelegramChannel

config = load_config("config.yaml")
channels = {
    "discord": DiscordChannel("https://discord.com/api/webhooks/..."),
    "telegram": TelegramChannel("bot_token", "chat_id"),
}

multiplexer = GatewayMultiplexer(config, channels)

asyncio.run(multiplexer.send("Hive", {"title": "Fix bug in auth"}))
```

## Configuration

Example `config.yaml`:

```yaml
agents:
  Hive:
    channels: ["github"]
    work_types: ["code"]
  Kilo:
    channels: ["telegram", "discord"]
    work_types: ["alert"]

channels:
  github:
    type: github
    fallback: null
  telegram:
    type: telegram
    fallback: discord
  discord:
    type: discord
    fallback: null
```

## Testing

```bash
pytest --cov=gateway_multiplex --cov-report=term-missing
```

## Architecture

- `gateway_multiplex/router.py`: Work type classification and channel routing.
- `gateway_multiplex/retry.py`: Retry policy, circuit breaker, and fallback delivery.
- `gateway_multiplex/channels/`: Channel adapters for Discord, Telegram, and GitHub.
- `gateway_multiplex/multiplexer.py`: High-level `GatewayMultiplexer` class that wires everything together.
