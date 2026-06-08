"""Tests for configuration loader and validation."""
import pytest
import yaml
from pathlib import Path

from gateway_multiplex.config import RoutingConfig, load_config, ConfigValidationError


class TestRoutingConfig:
    def test_load_from_dict_valid(self):
        data = {
            "agents": {
                "Hive": {"channels": ["github"], "work_types": ["code"]}
            },
            "channels": {
                "github": {"type": "github", "fallback": None}
            }
        }
        config = RoutingConfig.load_from_dict(data)
        assert "Hive" in config.agents
        assert config.agents["Hive"].channels == ["github"]
        assert config.agents["Hive"].work_types == ["code"]
        assert config.channels["github"].type == "github"
        assert config.channels["github"].fallback is None

    def test_load_from_dict_missing_agents_raises(self):
        with pytest.raises(ConfigValidationError, match="Missing 'agents' section"):
            RoutingConfig.load_from_dict({"channels": {}})

    def test_load_from_dict_missing_channels_raises(self):
        with pytest.raises(ConfigValidationError, match="Missing 'channels' section"):
            RoutingConfig.load_from_dict({"agents": {}})

    def test_load_from_dict_empty_agents_raises(self):
        with pytest.raises(ConfigValidationError, match="No agents defined"):
            RoutingConfig.load_from_dict({"agents": {}, "channels": {}})

    def test_load_from_dict_empty_channels_raises(self):
        with pytest.raises(ConfigValidationError, match="No channels defined"):
            RoutingConfig.load_from_dict({"agents": {"Hive": {"channels": [], "work_types": []}}, "channels": {}})

    def test_load_from_dict_invalid_work_type_raises(self):
        with pytest.raises(ConfigValidationError, match="Invalid work_type"):
            RoutingConfig.load_from_dict({
                "agents": {
                    "Hive": {"channels": ["github"], "work_types": ["invalid"]}
                },
                "channels": {
                    "github": {"type": "github", "fallback": None}
                }
            })

    def test_load_from_dict_invalid_channel_type_raises(self):
        with pytest.raises(ConfigValidationError, match="Invalid channel type"):
            RoutingConfig.load_from_dict({
                "agents": {
                    "Hive": {"channels": ["unknown"], "work_types": ["code"]}
                },
                "channels": {
                    "unknown": {"type": "unknown", "fallback": None}
                }
            })

    def test_load_from_dict_fallback_chain_too_long_raises(self):
        with pytest.raises(ConfigValidationError, match="Fallback chain too long"):
            RoutingConfig.load_from_dict({
                "agents": {
                    "Hive": {"channels": ["a"], "work_types": ["code"]}
                },
                "channels": {
                    "a": {"type": "discord", "fallback": "b"},
                    "b": {"type": "telegram", "fallback": "c"},
                    "c": {"type": "github", "fallback": "d"}
                }
            })

    def test_load_from_dict_circular_fallback_raises(self):
        with pytest.raises(ConfigValidationError, match="Circular fallback"):
            RoutingConfig.load_from_dict({
                "agents": {
                    "Hive": {"channels": ["a"], "work_types": ["code"]}
                },
                "channels": {
                    "a": {"type": "discord", "fallback": "b"},
                    "b": {"type": "telegram", "fallback": "a"}
                }
            })

    def test_resolve_fallbacks(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["a"], "work_types": ["code"]}
            },
            "channels": {
                "a": {"type": "discord", "fallback": "b"},
                "b": {"type": "telegram", "fallback": "c"},
                "c": {"type": "github", "fallback": None}
            }
        })
        fallbacks = config.resolve_fallbacks("a")
        assert fallbacks == ["b", "c"]

    def test_resolve_fallbacks_none(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["a"], "work_types": ["code"]}
            },
            "channels": {
                "a": {"type": "discord", "fallback": None}
            }
        })
        fallbacks = config.resolve_fallbacks("a")
        assert fallbacks == []

    def test_resolve_fallbacks_missing_channel(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["a"], "work_types": ["code"]}
            },
            "channels": {
                "a": {"type": "discord", "fallback": None}
            }
        })
        fallbacks = config.resolve_fallbacks("nonexistent")
        assert fallbacks == []

    def test_load_from_dict_missing_fallback_channel_valid(self):
        """Fallbacks pointing to missing channels are allowed during validation but break chains."""
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["a"], "work_types": ["code"]}
            },
            "channels": {
                "a": {"type": "discord", "fallback": "missing"}
            }
        })
        fallbacks = config.resolve_fallbacks("a")
        assert fallbacks == ["missing"]

    def test_load_from_file(self, tmp_path):
        config_path = tmp_path / "config.yaml"
        config_path.write_text(yaml.dump({
            "agents": {
                "Hive": {"channels": ["github"], "work_types": ["code"]}
            },
            "channels": {
                "github": {"type": "github", "fallback": None}
            }
        }))
        config = load_config(str(config_path))
        assert "Hive" in config.agents

    def test_load_from_file_not_found_raises(self, tmp_path):
        with pytest.raises(ConfigValidationError, match="Config file not found"):
            load_config(str(tmp_path / "nonexistent.yaml"))
