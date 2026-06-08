"""Tests for the routing engine."""
import pytest
from gateway_multiplex.router import Router, WorkType, classify_work_type, classify_payload
from gateway_multiplex.config import RoutingConfig


class TestClassifyWorkType:
    def test_classify_code_from_title(self):
        assert classify_work_type("Fix bug in auth handler") == WorkType.CODE
        assert classify_work_type("Implement new feature") == WorkType.CODE
        assert classify_work_type("PR review needed") == WorkType.CODE

    def test_classify_alert_from_title(self):
        assert classify_work_type("ALERT: service down") == WorkType.ALERT
        assert classify_work_type("CRITICAL: disk full") == WorkType.ALERT
        assert classify_work_type("ERROR: connection failed") == WorkType.ALERT

    def test_classify_status_from_title(self):
        assert classify_work_type("Status update") == WorkType.STATUS
        assert classify_work_type("Daily standup summary") == WorkType.STATUS
        assert classify_work_type("Heartbeat: all systems ok") == WorkType.STATUS

    def test_classify_research_from_title(self):
        assert classify_work_type("Research: vector databases") == WorkType.RESEARCH
        assert classify_work_type("Investigate latency issue") == WorkType.RESEARCH
        assert classify_work_type("Study: new AI models") == WorkType.RESEARCH

    def test_classify_architecture_from_title(self):
        assert classify_work_type("Architecture decision record") == WorkType.ARCHITECTURE
        assert classify_work_type("Design: new microservice") == WorkType.ARCHITECTURE
        assert classify_work_type("ADR-001: database selection") == WorkType.ARCHITECTURE

    def test_classify_default(self):
        assert classify_work_type("Random message") == WorkType.STATUS

    def test_classify_payload_with_work_type(self):
        payload = {"work_type": "alert", "title": "anything"}
        assert classify_payload(payload) == WorkType.ALERT

    def test_classify_payload_fallback_to_title(self):
        payload = {"title": "Fix bug in handler"}
        assert classify_payload(payload) == WorkType.CODE

    def test_classify_payload_default(self):
        payload = {"body": "no title or work_type"}
        assert classify_payload(payload) == WorkType.STATUS

    def test_classify_payload_invalid_work_type(self):
        payload = {"work_type": "invalid_work_type", "title": "Fix bug"}
        assert classify_payload(payload) == WorkType.CODE


class TestRouter:
    def test_route_code_to_github(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["github"], "work_types": ["code"]}
            },
            "channels": {
                "github": {"type": "github", "fallback": None}
            }
        })
        router = Router(config)
        result = router.route("Hive", {"title": "Fix bug"})
        assert result.primary == "github"
        assert result.fallbacks == []
        assert result.work_type == WorkType.CODE

    def test_route_alert_to_telegram(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Kilo": {"channels": ["telegram"], "work_types": ["alert"]}
            },
            "channels": {
                "telegram": {"type": "telegram", "fallback": None}
            }
        })
        router = Router(config)
        result = router.route("Kilo", {"title": "ALERT: down"})
        assert result.primary == "telegram"
        assert result.work_type == WorkType.ALERT

    def test_route_status_to_discord(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Beau": {"channels": ["discord"], "work_types": ["status"]}
            },
            "channels": {
                "discord": {"type": "discord", "fallback": None}
            }
        })
        router = Router(config)
        result = router.route("Beau", {"title": "Status update"})
        assert result.primary == "discord"
        assert result.work_type == WorkType.STATUS

    def test_route_with_fallback(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Scribe": {"channels": ["telegram", "discord"], "work_types": ["research"]}
            },
            "channels": {
                "telegram": {"type": "telegram", "fallback": "discord"},
                "discord": {"type": "discord", "fallback": None}
            }
        })
        router = Router(config)
        result = router.route("Scribe", {"title": "Research: topic"})
        assert result.primary == "telegram"
        assert result.fallbacks == ["discord"]

    def test_route_unknown_agent_raises(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["github"], "work_types": ["code"]}
            },
            "channels": {
                "github": {"type": "github", "fallback": None}
            }
        })
        router = Router(config)
        with pytest.raises(ValueError, match="Unknown agent"):
            router.route("Unknown", {"title": "title"})

    def test_route_work_type_not_allowed_raises(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["github"], "work_types": ["code"]}
            },
            "channels": {
                "github": {"type": "github", "fallback": None}
            }
        })
        router = Router(config)
        with pytest.raises(ValueError, match="not allowed for agent"):
            router.route("Hive", {"title": "ALERT: down"})

    def test_route_no_matching_channel_raises(self):
        config = RoutingConfig.load_from_dict({
            "agents": {
                "Hive": {"channels": ["slack"], "work_types": ["code"]}
            },
            "channels": {
                "github": {"type": "github", "fallback": None}
            }
        })
        router = Router(config)
        with pytest.raises(ValueError, match="No matching channels"):
            router.route("Hive", {"title": "Fix bug"})
