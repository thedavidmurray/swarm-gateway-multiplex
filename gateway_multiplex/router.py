"""Routing engine for work type classification and agent/channel mapping."""

from enum import Enum
from dataclasses import dataclass
from typing import Dict, List, Any
from .config import RoutingConfig


class WorkType(Enum):
    CODE = "code"
    ALERT = "alert"
    STATUS = "status"
    RESEARCH = "research"
    ARCHITECTURE = "architecture"


# Classification keywords mapped to work types
KEYWORDS: Dict[WorkType, List[str]] = {
    WorkType.CODE: [
        "fix", "bug", "implement", "feature", "pr", "pull request", "refactor",
        "commit", "merge", "code review", "deployment", "deploy", "build",
        "test", "ci/cd", "pipeline", "lint", "format"
    ],
    WorkType.ALERT: [
        "alert", "critical", "error", "warning", "urgent", "down", "failure",
        "incident", "outage", "degraded", "crash", "exception", "fatal"
    ],
    WorkType.STATUS: [
        "status", "heartbeat", "daily", "standup", "update", "summary",
        "report", "health", "metric", "performance", "log", "uptime"
    ],
    WorkType.RESEARCH: [
        "research", "investigate", "study", "analyze", "analysis", "explore",
        "experiment", "benchmark", "compare", "evaluate", "spike"
    ],
    WorkType.ARCHITECTURE: [
        "architecture", "design", "adr", "decision", "rfc", "proposal",
        "pattern", "structure", "system", "blueprint", "framework"
    ],
}


def classify_work_type(title: str) -> WorkType:
    """Classify work type from a message title."""
    lower = title.lower()
    scores: Dict[WorkType, int] = {}
    for work_type, keywords in KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in lower)
        if score:
            scores[work_type] = score
    if scores:
        return max(scores, key=scores.get)  # type: ignore[arg-type]
    return WorkType.STATUS


def classify_payload(payload: Dict[str, Any]) -> WorkType:
    """Classify work type from a payload dict."""
    if "work_type" in payload:
        wt = payload["work_type"]
        try:
            return WorkType(wt.lower())
        except ValueError:
            pass
    if "title" in payload:
        return classify_work_type(payload["title"])
    return WorkType.STATUS


@dataclass
class RouteResult:
    agent: str
    work_type: WorkType
    primary: str
    fallbacks: List[str]


class Router:
    """Smart router that maps work type → channel → agent."""

    def __init__(self, config: RoutingConfig):
        self.config = config

    def route(self, agent: str, payload: Dict[str, Any]) -> RouteResult:
        """Determine the target channel(s) for a message."""
        if agent not in self.config.agents:
            raise ValueError(f"Unknown agent: {agent}")

        agent_config = self.config.agents[agent]
        work_type = classify_payload(payload)

        if work_type.value not in agent_config.work_types:
            raise ValueError(
                f"Work type '{work_type.value}' not allowed for agent '{agent}'"
            )

        matching_channels = [
            ch for ch in agent_config.channels
            if ch in self.config.channels
        ]
        if not matching_channels:
            raise ValueError(f"No matching channels for agent '{agent}'")

        primary = matching_channels[0]
        fallbacks = self.config.resolve_fallbacks(primary)

        return RouteResult(
            agent=agent,
            work_type=work_type,
            primary=primary,
            fallbacks=fallbacks,
        )
