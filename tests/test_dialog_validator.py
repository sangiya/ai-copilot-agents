"""Tests for the Copilot Studio topic (Adaptive Dialog) validator."""

from __future__ import annotations

import copy

import pytest

from ai_copilot_agents.dialog_validator import list_intents, validate_topic
from ai_copilot_agents.registry import TOPIC_NAMES, load_bundled_topic

MINIMAL_VALID = {
    "$kind": "Microsoft.AdaptiveDialog",
    "id": "MinimalTopic",
    "triggers": [
        {
            "$kind": "Microsoft.OnIntent",
            "intent": "Greet",
            "actions": [{"$kind": "Microsoft.SendActivity", "id": "SayHi", "activity": "hello"}],
        }
    ],
}


class TestBundledTopics:
    @pytest.mark.parametrize("name", TOPIC_NAMES)
    def test_bundled_topic_is_valid(self, name: str) -> None:
        result = validate_topic(load_bundled_topic(name), path=name)
        assert result.is_valid, [issue.message for issue in result.errors]

    def test_at_least_two_topics_are_bundled(self) -> None:
        assert len(TOPIC_NAMES) >= 2

    def test_hr_topic_responds_to_ask_hr_policy(self) -> None:
        intents = list_intents(load_bundled_topic("hr-policy-qna-topic"))
        assert "AskHrPolicy" in intents

    def test_it_topic_uses_a_switch_condition_for_severity_routing(self) -> None:
        topic = load_bundled_topic("it-ticket-triage-topic")
        serialized = str(topic)
        assert "Microsoft.SwitchCondition" in serialized


class TestValidTopic:
    def test_minimal_valid_topic_passes(self) -> None:
        result = validate_topic(MINIMAL_VALID)
        assert result.is_valid
        assert result.errors == []

    def test_topic_id_is_captured(self) -> None:
        result = validate_topic(MINIMAL_VALID)
        assert result.topic_id == "MinimalTopic"


class TestMissingTopLevelFields:
    @pytest.mark.parametrize("missing", ["$kind", "id", "triggers"])
    def test_missing_field_is_an_error(self, missing: str) -> None:
        broken = {k: v for k, v in MINIMAL_VALID.items() if k != missing}
        result = validate_topic(broken)
        assert not result.is_valid
        assert any(missing in error.message for error in result.errors)


class TestRootKind:
    def test_wrong_root_kind_is_an_error(self) -> None:
        broken = {**MINIMAL_VALID, "$kind": "Microsoft.SomethingElse"}
        result = validate_topic(broken)
        assert any("root $kind" in error.message for error in result.errors)


class TestTriggerValidation:
    def test_no_triggers_is_an_error(self) -> None:
        broken = {**MINIMAL_VALID, "triggers": []}
        result = validate_topic(broken)
        assert any("at least one trigger" in error.message for error in result.errors)

    def test_unrecognised_trigger_kind_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["triggers"][0]["$kind"] = "Microsoft.OnSomethingWeird"
        result = validate_topic(broken)
        assert any("unrecognised trigger" in error.message for error in result.errors)

    def test_on_intent_trigger_without_intent_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        del broken["triggers"][0]["intent"]
        result = validate_topic(broken)
        assert any("no 'intent'" in error.message for error in result.errors)

    def test_trigger_with_no_actions_is_a_warning(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["triggers"][0]["actions"] = []
        result = validate_topic(broken)
        assert result.is_valid
        assert any("no actions" in warning.message for warning in result.warnings)


class TestActionValidation:
    def test_action_missing_kind_is_an_error(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        del broken["triggers"][0]["actions"][0]["$kind"]
        result = validate_topic(broken)
        assert any("missing '$kind'" in error.message for error in result.errors)

    def test_action_missing_id_is_a_warning(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        del broken["triggers"][0]["actions"][0]["id"]
        result = validate_topic(broken)
        assert result.is_valid
        assert any("no 'id'" in warning.message for warning in result.warnings)

    def test_validates_nested_if_condition_actions(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["triggers"][0]["actions"].append(
            {
                "$kind": "Microsoft.IfCondition",
                "id": "Check",
                "condition": "=true",
                "actions": [{"id": "MissingKind"}],
                "elseActions": [],
            }
        )
        result = validate_topic(broken)
        assert any("missing '$kind'" in error.message for error in result.errors)

    def test_validates_nested_switch_case_actions(self) -> None:
        broken = copy.deepcopy(MINIMAL_VALID)
        broken["triggers"][0]["actions"].append(
            {
                "$kind": "Microsoft.SwitchCondition",
                "id": "Route",
                "condition": "=turn.value",
                "cases": [{"value": "a", "actions": [{"id": "NoKindHere"}]}],
                "default": [],
            }
        )
        result = validate_topic(broken)
        assert any("missing '$kind'" in error.message for error in result.errors)


class TestListIntents:
    def test_returns_sorted_intents(self) -> None:
        assert list_intents(MINIMAL_VALID) == ["Greet"]

    def test_ignores_non_intent_triggers(self) -> None:
        topic = {
            "$kind": "Microsoft.AdaptiveDialog",
            "id": "T",
            "triggers": [{"$kind": "Microsoft.OnUnknownIntent", "actions": []}],
        }
        assert list_intents(topic) == []
