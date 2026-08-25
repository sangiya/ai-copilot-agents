"""Structural validation for Power Automate flow definitions.

Power Automate flows are authored in the Workflow Definition Language --
the same schema Azure Logic Apps use. Nothing checks the exported JSON before
it reaches source control: an action's ``runAfter`` can reference a step name
that was renamed or removed, and the flow only fails to import once someone
tries. This module checks that structurally, ahead of time.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

__all__ = [
    "FlowValidationIssue",
    "FlowValidationResult",
    "load_flow",
    "validate_flow",
]

logger = logging.getLogger(__name__)

_REQUIRED_TOP_LEVEL: Final[tuple[str, ...]] = ("$schema", "contentVersion", "triggers", "actions")


@dataclass(frozen=True, slots=True)
class FlowValidationIssue:
    severity: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"severity": self.severity, "message": self.message}


@dataclass(slots=True)
class FlowValidationResult:
    path: str
    issues: list[FlowValidationIssue] = field(default_factory=list)

    @property
    def errors(self) -> list[FlowValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[FlowValidationIssue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def is_valid(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "is_valid": self.is_valid,
            "errors": [issue.as_dict() for issue in self.errors],
            "warnings": [issue.as_dict() for issue in self.warnings],
        }


def load_flow(path: str | Path) -> dict[str, Any]:
    """Load a Power Automate / Logic App flow definition JSON file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"flow file must contain a JSON object, got {type(data).__name__}")
    return data


def _collect_action_names(actions: dict[str, Any], prefix: str = "") -> set[str]:
    """Recursively collect action names, including those nested in if/else branches."""
    names: set[str] = set()
    for name, action in actions.items():
        if not isinstance(action, dict):
            continue
        names.add(name)
        if isinstance(action.get("actions"), dict):
            names |= _collect_action_names(action["actions"])
        else_branch = action.get("else", {})
        if isinstance(else_branch, dict) and isinstance(else_branch.get("actions"), dict):
            names |= _collect_action_names(else_branch["actions"])
        for case in action.get("cases", []) if isinstance(action.get("cases"), list) else []:
            if isinstance(case, dict) and isinstance(case.get("actions"), dict):
                names |= _collect_action_names(case["actions"])
    return names


def _validate_run_after(
    actions: dict[str, Any], known_names: set[str]
) -> list[FlowValidationIssue]:
    issues: list[FlowValidationIssue] = []
    for name, action in actions.items():
        if not isinstance(action, dict):
            issues.append(FlowValidationIssue("error", f"action {name!r} is not an object"))
            continue
        if "type" not in action:
            issues.append(FlowValidationIssue("error", f"action {name!r} is missing 'type'"))

        run_after = action.get("runAfter", {})
        if not isinstance(run_after, dict):
            issues.append(FlowValidationIssue("error", f"action {name!r} has invalid runAfter"))
            continue
        for dependency in run_after:
            if dependency not in known_names:
                issues.append(
                    FlowValidationIssue(
                        "error",
                        f"action {name!r} runs after undefined action {dependency!r}",
                    )
                )

        nested = action.get("actions")
        if isinstance(nested, dict):
            issues.extend(_validate_run_after(nested, known_names))
        else_branch = action.get("else", {})
        if isinstance(else_branch, dict) and isinstance(else_branch.get("actions"), dict):
            issues.extend(_validate_run_after(else_branch["actions"], known_names))

    return issues


def validate_flow(flow: dict[str, Any], path: str = "<flow>") -> FlowValidationResult:
    """Validate a parsed Power Automate flow definition."""
    result = FlowValidationResult(path=path)

    for field_name in _REQUIRED_TOP_LEVEL:
        if field_name not in flow:
            result.issues.append(
                FlowValidationIssue("error", f"missing required top-level field: {field_name!r}")
            )

    triggers = flow.get("triggers")
    if not isinstance(triggers, dict) or not triggers:
        result.issues.append(FlowValidationIssue("error", "flow must define at least one trigger"))

    actions = flow.get("actions")
    if not isinstance(actions, dict):
        result.issues.append(FlowValidationIssue("error", "'actions' must be an object"))
        return result

    if not actions:
        result.issues.append(FlowValidationIssue("warning", "flow defines no actions"))
        return result

    known_names = _collect_action_names(actions)
    result.issues.extend(_validate_run_after(actions, known_names))

    return result


def list_connectors(flow: dict[str, Any]) -> list[str]:
    """Return the sorted, deduplicated set of connector names a flow references.

    Extracted from each ``ApiConnection`` action's ``@parameters('$connections')[...]``
    reference, which is how Power Automate identifies which connector an action uses.
    """
    connectors: set[str] = set()

    def _walk(actions: dict[str, Any]) -> None:
        for action in actions.values():
            if not isinstance(action, dict):
                continue
            connection_name = (
                action.get("inputs", {}).get("host", {}).get("connection", {}).get("name", "")
                if isinstance(action.get("inputs"), dict)
                else ""
            )
            if "['" in connection_name:
                connectors.add(connection_name.split("['")[1].split("']")[0])
            for nested_key in ("actions",):
                nested = action.get(nested_key)
                if isinstance(nested, dict):
                    _walk(nested)
            else_branch = action.get("else", {})
            if isinstance(else_branch, dict) and isinstance(else_branch.get("actions"), dict):
                _walk(else_branch["actions"])

    _walk(flow.get("actions", {}))
    return sorted(connectors)
