from ai_copilot_agents.cli import main


def test_cli_json(capsys) -> None:
    assert main(["json"]) == 0
    assert '"status": "active"' in capsys.readouterr().out


def test_flows_command_lists_bundled_flows(capsys) -> None:
    assert main(["flows"]) == 0
    output = capsys.readouterr().out
    assert "approval-notification-flow" in output


def test_flow_command_prints_real_wdl_json(capsys) -> None:
    assert main(["flow", "--name", "approval-notification-flow"]) == 0
    output = capsys.readouterr().out
    assert '"contentVersion"' in output
    assert '"triggers"' in output


def test_topics_command_lists_bundled_topics(capsys) -> None:
    assert main(["topics"]) == 0
    output = capsys.readouterr().out
    assert "hr-policy-qna-topic" in output


def test_topic_command_prints_real_dialog_json(capsys) -> None:
    assert main(["topic", "--name", "hr-policy-qna-topic"]) == 0
    output = capsys.readouterr().out
    assert '"Microsoft.AdaptiveDialog"' in output


def test_connectors_command(capsys) -> None:
    assert main(["connectors", "--name", "approval-notification-flow"]) == 0
    output = capsys.readouterr().out
    assert "shared_approvals" in output


def test_intents_command(capsys) -> None:
    assert main(["intents", "--name", "hr-policy-qna-topic"]) == 0
    output = capsys.readouterr().out
    assert "AskHrPolicy" in output


def test_lint_command_passes_for_all_bundled_artifacts(capsys) -> None:
    assert main(["lint"]) == 0
    output = capsys.readouterr().out
    assert "[OK]" in output
    assert "FAIL" not in output
