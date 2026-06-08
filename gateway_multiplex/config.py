"""YAML configuration loader and validator for the gateway multiplexer."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Any, Optional

import yaml


VALID_WORK_TYPES = {"code", "alert", "status", "research", "architecture"}
VALID_CHANNEL_TYPES = {"discord", "telegram", "github"}
MAX_FALLBACK_CHAIN = 3


class ConfigValidationError(Exception):
    """Raised when configuration is invalid."""


@dataclass
class AgentConfig:
    channels: List[str]
    work_types: List[str]


@dataclass
class ChannelConfig:
    type: str
    fallback: Optional[str]


@dataclass
class RoutingConfig:
    agents: Dict[str, AgentConfig]
    channels: Dict[str, ChannelConfig]

    @classmethod
    def load_from_dict(cls, data: Dict[str, Any]) -> "RoutingConfig":
        if "agents" not in data:
            raise ConfigValidationError("Missing 'agents' section")
        if "channels" not in data:
            raise ConfigValidationError("Missing 'channels' section")
        if not data["agents"]:
            raise ConfigValidationError("No agents defined")
        if not data["channels"]:
            raise ConfigValidationError("No channels defined")

        agents: Dict[str, AgentConfig] = {}
        for name, cfg in data["agents"].items():
            wts = cfg.get("work_types", [])
            for wt in wts:
                if wt not in VALID_WORK_TYPES:
                    raise ConfigValidationError(f"Invalid work_type '{wt}' for agent '{name}'")
            agents[name] = AgentConfig(
                channels=cfg.get("channels", []),
                work_types=wts,
            )

        channels: Dict[str, ChannelConfig] = {}
        for name, cfg in data["channels"].items():
            ch_type = cfg.get("type", "")
            if ch_type not in VALID_CHANNEL_TYPES:
                raise ConfigValidationError(f"Invalid channel type '{ch_type}' for channel '{name}'")
            channels[name] = ChannelConfig(
                type=ch_type,
                fallback=cfg.get("fallback"),
            )

        config = cls(agents=agents, channels=channels)
        config._validate_fallbacks()
        return config

    def _validate_fallbacks(self) -> None:
        for name, ch in self.channels.items():
            visited: set = set()
            current: Optional[str] = name
            depth = 0
            while current is not None:
                if current in visited:
                    raise ConfigValidationError(f"Circular fallback detected at channel '{name}'")
                visited.add(current)
                depth += 1
                if depth > MAX_FALLBACK_CHAIN:
                    raise ConfigValidationError(f"Fallback chain too long for channel '{name}'")
                if current not in self.channels:
                    break
                current = self.channels[current].fallback

    def resolve_fallbacks(self, channel_name: str) -> List[str]:
        """Resolve ordered list of fallback channels."""
        fallbacks: List[str] = []
        current = self.channels.get(channel_name)
        if current is None:
            return fallbacks
        visited = {channel_name}
        while current.fallback is not None and current.fallback not in visited:
            fallbacks.append(current.fallback)
            visited.add(current.fallback)
            current = self.channels.get(current.fallback)
            if current is None:
                break
        return fallbacks


def load_config(path: str) -> RoutingConfig:
    p = Path(path)
    if not p.exists():
        raise ConfigValidationError(f"Config file not found: {path}")
    with open(p, "r") as f:
        data = yaml.safe_load(f)
    return RoutingConfig.load_from_dict(data)
