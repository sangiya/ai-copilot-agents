"""Structural validation for Copilot Studio topic definitions.

Copilot Studio topics, when source-controlled, export as Bot Framework
Adaptive Dialogs -- a JSON schema built around ``$kind``-tagged nodes for
triggers and actions. Nothing validates that schema before it reaches source
control, so a topic can be committed with a trigger that has no actions, or an
action missing the ``$kind`` its interpreter dispatches on, and nothing
complains until the bot is republished.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

__all__ = [
    "DialogValidationIssue",
    "DialogValidationResult",
    "list_intents",
    "load_topic",
    "validate_topic",
]

logger = logging.getLogger(__name__)

_REQUIRED_TOP_LEVEL: Final[tuple[str, ...]] = ("$kind", "id", "triggers")
_VALID_ROOT_KIND: Final[str] = "Microsoft.AdaptiveDialog"
_TRIGGER_KINDS: Final[frozenset[str]] = frozenset(
    {"Microsoft.OnIntent", "Microsoft.OnUnknownIntent", "Microsoft.OnBeginDialog"}
)


@dataclass(frozen=True, slots=True)
class DialogValidationIssue:
    severity: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"severity": self.severity, "message": self.message}


@dataclass(slots=True)
class DialogValidationResult:
    path: str
    topic_id: str
    issues: list[DialogValidationIssue] = field(default_factory=list)

    @property
    def errors(self) -> list[DialogValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[DialogValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def is_valid(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "topic_id": self.topic_id,
            "is_valid": self.is_valid,
            "errors": [issue.as_dict() for issue in self.errors],
            "warnings": [issue.as_dict() for issue in self.warnings],
        }


def load_topic(path: str | Path) -> dict[str, Any]:
    """Load a Copilot Studio topic (Adaptive Dialog) JSON file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"topic file must contain a JSON object, got {type(data).__name__}")
    return data


def _validate_action(action: Any, path: str) -> list[DialogValidationIssue]:
    issues: list[DialogValidationIssue] = []
    if not isinstance(action, dict):
        issues.append(DialogValidationIssue("error", f"{path} is not an object"))
        return issues

    kind = action.get("$kind")
    if not kind:
        issues.append(DialogValidationIssue("error", f"{path} is missing '$kind'"))
    elif not kind.startswith("Microsoft."):
        issues.append(
            DialogValidationIssue("warning", f"{path} has a non-standard $kind: {kind!r}")
        )

    if not action.get("id"):
        issues.append(DialogValidationIssue("warning", f"{path} has no 'id'; harder to debug"))

    # Nested action lists appear under different keys depending on the $kind:
    # IfCondition uses actions/elseActions, SwitchCondition uses cases/default.
    for nested_key in ("actions", "elseActions", "default"):
        nested = action.get(nested_key)
        if isinstance(nested, list):
            for index, child in enumerate(nested):
                issues.extend(_validate_action(child, f"{path}.{nested_key}[{index}]"))

    for case in action.get("cases", []) if isinstance(action.get("cases"), list) else []:
        if not isinstance(case, dict):
            continue
        for index, child in enumerate(case.get("actions", []) or []):
            issues.extend(_validate_action(child, f"{path}.cases[{case.get('value')}][{index}]"))

    return issues


def validate_topic(topic: dict[str, Any], path: str = "<topic>") -> DialogValidationResult:
    """Validate a parsed Copilot Studio topic against the Adaptive Dialog schema."""
    result = DialogValidationResult(path=path, topic_id=str(topic.get("id", "<unnamed>")))

    for field_name in _REQUIRED_TOP_LEVEL:
        if field_name not in topic:
            result.issues.append(
                DialogValidationIssue("error", f"missing required field: {field_name!r}")
            )

    if topic.get("$kind") not in (None, _VALID_ROOT_KIND):
        result.issues.append(
            DialogValidationIssue(
                "error", f"root $kind must be {_VALID_ROOT_KIND!r}, got {topic.get('$kind')!r}"
            )
        )

    triggers = topic.get("triggers")
    if not isinstance(triggers, list) or not triggers:
        result.issues.append(
            DialogValidationIssue("error", "topic must define at least one trigger")
        )
        return result

    for index, trigger in enumerate(triggers):
        if not isinstance(trigger, dict):
            result.issues.append(
                DialogValidationIssue("error", f"triggers[{index}] is not an object")
            )
            continue

        kind = trigger.get("$kind")
        if kind not in _TRIGGER_KINDS:
            result.issues.append(
                DialogValidationIssue(
                    "error", f"triggers[{index}] has an unrecognised trigger $kind: {kind!r}"
                )
            )
        if kind == "Microsoft.OnIntent" and not trigger.get("intent"):
            result.issues.append(
                DialogValidationIssue("error", f"triggers[{index}] is OnIntent but has no 'intent'")
            )

        actions = trigger.get("actions")
        if not isinstance(actions, list) or not actions:
            result.issues.append(
                DialogValidationIssue("warning", f"triggers[{index}] has no actions")
            )
            continue

        for action_index, action in enumerate(actions):
            result.issues.extend(
                _validate_action(action, f"triggers[{index}].actions[{action_index}]")
            )

    return result


def list_intents(topic: dict[str, Any]) -> list[str]:
    """Return the sorted intents a topic's OnIntent triggers respond to."""
    triggers = topic.get("triggers", [])
    if not isinstance(triggers, list):
        return []
    return sorted(
        {
            trigger["intent"]
            for trigger in triggers
            if isinstance(trigger, dict)
            and trigger.get("$kind") == "Microsoft.OnIntent"
            and trigger.get("intent")
        }
    )
