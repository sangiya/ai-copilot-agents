"""Command-line entry point for ai-copilot-agents."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import Any

from .dialog_validator import list_intents, validate_topic
from .flow_validator import list_connectors, validate_flow
from .registry import FLOW_NAMES, TOPIC_NAMES, load_bundled_flow, load_bundled_topic

LEARNING_SOURCE = "MS_Copilot_Agents_Curriculum.pdf"
FOCUS_AREAS = [
    "Copilot agent blueprints",
    "SharePoint-grounded patterns",
    "Power Automate action flows",
    "Department agent playbooks",
]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-copilot-agents",
        description="Microsoft Copilot Studio and Power Automate agent projects",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("info", help="print repo metadata")
    subcommands.add_parser("roadmap", help="print focus areas")
    subcommands.add_parser("json", help="emit repo metadata as JSON")

    subcommands.add_parser("flows", help="list bundled Power Automate flow definitions")
    flow_parser = subcommands.add_parser(
        "flow", help="print a bundled flow's Workflow Definition Language JSON"
    )
    flow_parser.add_argument("--name", choices=sorted(FLOW_NAMES), required=True)

    subcommands.add_parser("topics", help="list bundled Copilot Studio topic definitions")
    topic_parser = subcommands.add_parser(
        "topic", help="print a bundled topic's Adaptive Dialog JSON"
    )
    topic_parser.add_argument("--name", choices=sorted(TOPIC_NAMES), required=True)

    connectors_parser = subcommands.add_parser(
        "connectors", help="list the connectors a bundled flow references"
    )
    connectors_parser.add_argument("--name", choices=sorted(FLOW_NAMES), required=True)

    intents_parser = subcommands.add_parser(
        "intents", help="list the intents a bundled topic responds to"
    )
    intents_parser.add_argument("--name", choices=sorted(TOPIC_NAMES), required=True)

    lint_parser = subcommands.add_parser("lint", help="validate bundled flows and topics")
    lint_parser.add_argument("--json", action="store_true")

    serve_cmd = subcommands.add_parser(
        "serve", help="run the local web UI (requires the [web] extra)"
    )
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8000)
    return parser


def _run_lint(args: argparse.Namespace) -> int:
    flow_results = [
        validate_flow(load_bundled_flow(name), path=f"flows/{name}.json") for name in FLOW_NAMES
    ]
    topic_results = [
        validate_topic(load_bundled_topic(name), path=f"topics/{name}.json") for name in TOPIC_NAMES
    ]
    all_valid = all(r.is_valid for r in flow_results) and all(r.is_valid for r in topic_results)

    if args.json:
        payload = {
            "flows": [r.as_dict() for r in flow_results],
            "topics": [r.as_dict() for r in topic_results],
        }
        print(json.dumps(payload, indent=2))
        return 0 if all_valid else 1

    for flow_result in flow_results:
        marker = "OK" if flow_result.is_valid else "FAIL"
        print(f"[{marker}] {flow_result.path}")
        for error in flow_result.errors:
            print(f"    error: {error.message}")
        for warning in flow_result.warnings:
            print(f"    warning: {warning.message}")
    for topic_result in topic_results:
        marker = "OK" if topic_result.is_valid else "FAIL"
        print(f"[{marker}] {topic_result.path} ({topic_result.topic_id})")
        for topic_error in topic_result.errors:
            print(f"    error: {topic_error.message}")
        for topic_warning in topic_result.warnings:
            print(f"    warning: {topic_warning.message}")

    if not all_valid:
        print("lint failed", file=sys.stderr)
    return 0 if all_valid else 1


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    payload: dict[str, Any] = {
        "repo": "ai-copilot-agents",
        "title": "AI Copilot Agents",
        "learning_source": LEARNING_SOURCE,
        "focus_areas": FOCUS_AREAS,
        "bundled_flows": list(FLOW_NAMES),
        "bundled_topics": list(TOPIC_NAMES),
        "status": "active",
    }

    if args.command == "json":
        print(json.dumps(payload, indent=2))
        return 0

    if args.command == "roadmap":
        print("learning source:", LEARNING_SOURCE)
        for item in FOCUS_AREAS:
            print(f"- {item}")
        return 0

    if args.command == "info":
        print(payload["title"])
        print("learning source:", LEARNING_SOURCE)
        print("status:", payload["status"])
        return 0

    if args.command == "flows":
        for name in FLOW_NAMES:
            print(name)
        return 0

    if args.command == "flow":
        print(json.dumps(load_bundled_flow(args.name), indent=2))
        return 0

    if args.command == "topics":
        for name in TOPIC_NAMES:
            print(name)
        return 0

    if args.command == "topic":
        print(json.dumps(load_bundled_topic(args.name), indent=2))
        return 0

    if args.command == "connectors":
        for connector in list_connectors(load_bundled_flow(args.name)):
            print(connector)
        return 0

    if args.command == "intents":
        for intent in list_intents(load_bundled_topic(args.name)):
            print(intent)
        return 0

    if args.command == "lint":
        return _run_lint(args)

    if args.command == "serve":
        try:
            import uvicorn

            from .web import create_app
        except ImportError:
            print(
                "the web UI needs the [web] extra: pip install 'ai-copilot-agents[web]'",
                file=sys.stderr,
            )
            return 1
        uvicorn.run(create_app(), host=args.host, port=args.port)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
