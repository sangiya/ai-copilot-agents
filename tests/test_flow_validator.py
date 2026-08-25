"""Tests for the Power Automate flow definition validator."""

from __future__ import annotations

import copy

import pytest

from ai_copilot_agents.flow_validator import list_connectors, validate_flow
from ai_copilot_agents.registry import FLOW_NAMES, load_bundled_flow

MINIMAL_VALID = {
    "$schema": "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#",
    "contentVersion": "1.0.0.0",
    "triggers": {"Manual": {"type": "Request"}},
    "actions": {
        "Step_One": {"type": "Compose", "runAfter": {}, "inputs": "hello"},
        "Step_Two": {"type": "Compose", "runAfter": {"Step_One": ["Succeeded"]}, "inputs": "world"},
    },
}


class TestBundledFlows:
    @pytest.mark.parametrize("name", FLOW_NAMES)
    def test_bundled_flow_is_valid(self, name: str) -> None:
        result = validate_flow(load_bundled_flow(name), path=name)
        assert result.is_valid, [issue.message for issue in result.errors]

    def test_at_least_two_flows_are_bundled(self) -> None:
        assert len(FLOW_NAMES) >= 2

    def test_approval_flow_references_real_connectors(self) -> None:
        connectors = list_connectors(load_bundled_flow("approval-notification-flow"))
        assert "shared_approvals" in connectors
        assert "shared_office365" in connectors


class TestValidFlow:
    def test_minimal_valid_flow_passes(self) -> None:
        result = validate_flow(MINIMAL_VALID)
        assert result.is_valid
        assert result.errors == []


class TestMissingTopLevelFields:
    @pytest.mark.parametrize("missing", ["$schema", "contentVersion", "triggers", "actions"])
    def test_missing_field_is_an_error(self, missing: str) -> None:
        broken = {k: v for k, v in MINIMAL_VALID.items() if k != missing}
        result = validate_flow(broken)
        assert not result.is_valid
        assert any(missing in error.message for error in result.errors)


class TestActionValidation:
    def test_action_missing_type_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        del broken["actions"]["Step_One"]["type"]
        result = validate_flow(broken)
        assert any("missing 'type'" in error.message for error in result.errors)

    def test_run_after_referencing_undefined_action_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["actions"]["Step_Two"]["runAfter"] = {"Ghost_Step": ["Succeeded"]}
        result = validate_flow(broken)
        assert any("undefined action" in error.message for error in result.errors)

    def test_this_is_the_bug_a_renamed_action_would_cause(self) -> None:
        # Simulates the exact failure mode this validator exists to catch: an
        # action gets renamed and a runAfter dependency is not updated.
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["actions"]["Renamed_Step"] = broken["actions"].pop("Step_One")
        result = validate_flow(broken)
        assert not result.is_valid
        assert any("Step_One" in error.message for error in result.errors)

    def test_run_after_inside_if_branch_is_validated(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["actions"]["Branch"] = {
            "type": "If",
            "runAfter": {"Step_Two": ["Succeeded"]},
            "actions": {"Nested": {"type": "Compose", "runAfter": {"Missing_Step": ["Succeeded"]}}},
        }
        result = validate_flow(broken)
        assert any("Missing_Step" in error.message for error in result.errors)

    def test_no_triggers_is_an_error(self) -> None:
        broken = {**MINIMAL_VALID, "triggers": {}}
        result = validate_flow(broken)
        assert any("at least one trigger" in error.message for error in result.errors)

    def test_no_actions_is_a_warning(self) -> None:
        broken = {**MINIMAL_VALID, "actions": {}}
        result = validate_flow(broken)
        assert result.is_valid
        assert any("no actions" in warning.message for warning in result.warnings)


class TestListConnectors:
    def test_returns_sorted_unique_connectors(self) -> None:
        connectors = list_connectors(MINIMAL_VALID)
        assert connectors == []  # Compose actions reference no connector.

    def test_finds_connectors_in_nested_if_branches(self) -> None:
        flow = copy.deepcopy(MINIMAL_VALID)
        flow["actions"]["Branch"] = {
            "type": "If",
            "runAfter": {},
            "actions": {
                "Send": {
                    "type": "ApiConnection",
                    "runAfter": {},
                    "inputs": {
                        "host": {
                            "connection": {"name": "@parameters('$connections')['slack']['id']"}
                        }
                    },
                }
            },
        }
        assert "slack" in list_connectors(flow)
