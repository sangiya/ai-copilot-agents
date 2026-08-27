# ai-copilot-agents

Real Microsoft Power Automate flow definitions and Copilot Studio topic
definitions — the actual schemas each platform uses, not descriptions of
them — with structural validators for both.

## Why it exists

Power Automate and Copilot Studio have genuine, documented, hand-authorable
export formats. Nothing validates either one before it reaches source
control:

- **Power Automate flows** use the Workflow Definition Language — the same
  schema Azure Logic Apps run on. A `runAfter` referencing a renamed or
  deleted action step is a common failure, and it isn't caught until the flow
  is imported.
- **Copilot Studio topics**, source-controlled, export as Bot Framework
  Adaptive Dialogs — `$kind`-tagged trigger and action nodes. A trigger
  missing its `intent`, or an action missing `$kind`, breaks the bot on
  republish, not on save.

Two bundled flows and two bundled topics, each genuinely valid against its
platform's schema, plus the validators that check what an import would fail
on.

## Architecture

```
ai_copilot_agents/
├── flows/                              Real Power Automate WDL exports (package data)
│   ├── approval-notification-flow.json
│   └── sharepoint-list-sync-flow.json
├── topics/                              Real Copilot Studio Adaptive Dialog exports
│   ├── hr-policy-qna-topic.json
│   └── it-ticket-triage-topic.json
├── flow_validator.py                     Validates Power Automate WDL structure
├── dialog_validator.py                    Validates Adaptive Dialog structure
├── registry.py                              Locates bundled artifacts via importlib.resources
├── web.py                                     Local web UI: validate flows/topics (optional [web] extra)
└── cli.py                                         Command-line entry point
```

## Install

```bash
# macOS / Linux
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

```powershell
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

No runtime dependencies. Add `[web]` to the extras above (e.g.
`.[dev,web]`) for the local web UI covered below.

## Usage

### Web UI

```bash
ai-copilot-agents serve
```

Opens `http://127.0.0.1:8000`: load any bundled flow or topic (or edit
the JSON directly), validate it against the same structural checks the
`lint` command runs, and see a flow's actual dependency chain --
which action runs after which, straight from `runAfter` -- since Power
Automate exports carry no canvas position to draw a diagram from.
Rename an action referenced by a later step's `runAfter` and the same
error the CLI would report on import shows up immediately. Single-user
local tool: no login, no persistence beyond the process.

### CLI

```bash
ai-copilot-agents flows
ai-copilot-agents flow --name approval-notification-flow
ai-copilot-agents topic --name hr-policy-qna-topic
ai-copilot-agents lint
```

Real output — every bundled artifact passes its own validator:

```
$ ai-copilot-agents lint
[OK] flows/approval-notification-flow.json
[OK] flows/sharepoint-list-sync-flow.json
[OK] topics/hr-policy-qna-topic.json (HrPolicyQnaTopic)
[OK] topics/it-ticket-triage-topic.json (ItTicketTriageTopic)
```

Extracting metadata a reviewer would otherwise have to read the whole JSON to find:

```
$ ai-copilot-agents connectors --name approval-notification-flow
shared_approvals
shared_forms
shared_office365

$ ai-copilot-agents intents --name it-ticket-triage-topic
ReportItIssue
```

### Library

```python
from ai_copilot_agents import load_bundled_flow, validate_flow

flow = load_bundled_flow("approval-notification-flow")
result = validate_flow(flow)
assert result.is_valid
```

## Design notes

**Two platforms, two validators, one CLI.** Power Automate's WDL and Copilot
Studio's Adaptive Dialog schema share no structure — a flow has
triggers/actions/runAfter, a topic has triggers/actions/`$kind`. Rather than
force one validator to cover both, each has its own module with its own issue
types, and `lint` runs both.

**`runAfter` validation walks into `If` branches.** A dependency inside a
nested branch is just as real as one at the top level, so
`_validate_run_after` recurses into `actions`/`else.actions`, not only the
flow's top-level action map. A test simulates the exact bug this catches: an
action renamed without updating the steps that ran after it.

**`BeginDialog` references to other topics are not validated.** A Copilot
Studio topic legitimately references topics defined elsewhere in the bot
project (`HrPolicyQnaTopic` hands off to `EscalateToHrTopic`, which isn't
bundled here) — that's a normal cross-topic pattern, not a defect, so the
validator checks structure within one topic file rather than resolving
references across files it was never given.

## Development

```bash
pytest                    # 54 tests, no network required
ruff check src tests
mypy                      # strict
```

## License

MIT © sangiya
