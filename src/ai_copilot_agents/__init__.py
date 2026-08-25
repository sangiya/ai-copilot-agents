"""AI Copilot Agents: real Power Automate flows and Copilot Studio topics with validators."""

__all__ = [
    "FLOW_NAMES",
    "TOPIC_NAMES",
    "list_connectors",
    "list_intents",
    "load_bundled_flow",
    "load_bundled_topic",
    "main",
    "validate_flow",
    "validate_topic",
]

from .cli import main
from .dialog_validator import list_intents, validate_topic
from .flow_validator import list_connectors, validate_flow
from .registry import FLOW_NAMES, TOPIC_NAMES, load_bundled_flow, load_bundled_topic
