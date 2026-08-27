"""A local, single-user web UI over the flow and topic validators.

No auth, no persistence, no multi-tenancy -- a developer tool run on
one machine, not a hosted product. FastAPI serves both the JSON
endpoints and a single static HTML/JS page directly.

Power Automate flows have no stored canvas position (unlike n8n
exports), so this UI renders a flow as its actual dependency chain --
each action alongside the ``runAfter`` step names it waits on -- rather
than inventing a layout the export format doesn't provide.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .dialog_validator import list_intents, validate_topic
from .flow_validator import list_connectors, validate_flow
from .registry import FLOW_NAMES, TOPIC_NAMES, load_bundled_flow, load_bundled_topic

__all__ = ["create_app"]


class FlowRequest(BaseModel):
    flow: dict[str, Any]


class TopicRequest(BaseModel):
    topic: dict[str, Any]


_PAGE = (
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>AI Copilot Agents</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; color: #18181b; }
  h1 { font-size: 1.25rem; }
  h2 { font-size: 1rem; margin-top: 2.5rem; border-top: 1px solid #e4e4e7; padding-top: 1.5rem; }
  select, textarea { width: 100%; box-sizing: border-box; font-size: 0.8rem; padding: 0.5rem; border: 1px solid #d4d4d8; border-radius: 6px; margin-top: 0.4rem; font-family: ui-monospace, monospace; }
  button { background: #18181b; color: white; border: none; border-radius: 6px; padding: 0.4rem 0.9rem; cursor: pointer; font-size: 0.85rem; margin-top: 0.5rem; font-family: system-ui, sans-serif; }
  button:hover { background: #3f3f46; }
  .badge { display: inline-block; padding: 0.15rem 0.6rem; border-radius: 999px; font-size: 0.75rem; font-weight: 600; margin-top: 0.75rem; }
  .ok { background: #ecfdf5; color: #047857; }
  .fail { background: #fef2f2; color: #b91c1c; }
  .chain { margin-top: 0.75rem; font-size: 0.82rem; }
  .step { border: 1px solid #e4e4e7; border-radius: 6px; padding: 0.4rem 0.6rem; margin-top: 0.35rem; }
  .step .deps { color: #71717a; font-size: 0.75rem; }
  ul.issues { margin: 0.5rem 0 0; padding-left: 1.2rem; font-size: 0.82rem; }
  .error { color: #b91c1c; }
  .warning { color: #b45309; }
</style>
</head>
<body>
<h1>AI Copilot Agents</h1>

<h2>Power Automate flow validator</h2>
<select id="flow-select"></select>
<textarea id="flow-json" rows="10"></textarea>
<button onclick="runFlow()">Validate</button>
<div id="flow-badge"></div>
<ul class="issues" id="flow-issues"></ul>
<p style="font-size:0.8rem;color:#71717a;margin-top:0.75rem;">Dependency chain (each action and what it runs after):</p>
<div class="chain" id="flow-chain"></div>

<h2>Copilot Studio topic validator</h2>
<select id="topic-select"></select>
<textarea id="topic-json" rows="10"></textarea>
<button onclick="runTopic()">Validate</button>
<div id="topic-badge"></div>
<ul class="issues" id="topic-issues"></ul>
<p style="font-size:0.8rem;color:#71717a;margin-top:0.75rem;">Intents this topic responds to:</p>
<div class="chain" id="topic-intents"></div>

<script>
const FLOWS = """
    + str(list(FLOW_NAMES)).replace("'", '"')
    + """;
const TOPICS = """
    + str(list(TOPIC_NAMES)).replace("'", '"')
    + """;

const flowSelect = document.getElementById('flow-select');
FLOWS.forEach(f => { const o = document.createElement('option'); o.value = f; o.textContent = f; flowSelect.appendChild(o); });
const topicSelect = document.getElementById('topic-select');
TOPICS.forEach(t => { const o = document.createElement('option'); o.value = t; o.textContent = t; topicSelect.appendChild(o); });

async function get(url) {
  const res = await fetch(url);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'request failed');
  return data;
}

async function post(url, body) {
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'request failed');
  return data;
}

function renderIssues(container, result) {
  container.innerHTML = '';
  result.errors.forEach(e => { const li = document.createElement('li'); li.className = 'error'; li.textContent = 'error: ' + e.message; container.appendChild(li); });
  result.warnings.forEach(w => { const li = document.createElement('li'); li.className = 'warning'; li.textContent = 'warning: ' + w.message; container.appendChild(li); });
}

async function loadFlow() {
  const data = await get(`/api/bundled-flow/${flowSelect.value}`);
  document.getElementById('flow-json').value = JSON.stringify(data, null, 2);
  await runFlow();
}

async function runFlow() {
  const flow = JSON.parse(document.getElementById('flow-json').value);
  const data = await post('/api/validate-flow', { flow });
  const badge = document.getElementById('flow-badge');
  badge.innerHTML = `<span class="badge ${data.is_valid ? 'ok' : 'fail'}">${data.is_valid ? 'VALID' : 'INVALID'}</span>`;
  renderIssues(document.getElementById('flow-issues'), data);
  const chain = document.getElementById('flow-chain');
  chain.innerHTML = '';
  Object.entries(flow.actions || {}).forEach(([name, action]) => {
    const deps = Object.keys(action.runAfter || {});
    const div = document.createElement('div');
    div.className = 'step';
    div.innerHTML = `<strong>${name}</strong><div class="deps">${deps.length ? 'runs after: ' + deps.join(', ') : '(trigger-adjacent, no dependency)'}</div>`;
    chain.appendChild(div);
  });
}

async function loadTopic() {
  const data = await get(`/api/bundled-topic/${topicSelect.value}`);
  document.getElementById('topic-json').value = JSON.stringify(data, null, 2);
  await runTopic();
}

async function runTopic() {
  const topic = JSON.parse(document.getElementById('topic-json').value);
  const data = await post('/api/validate-topic', { topic });
  const badge = document.getElementById('topic-badge');
  badge.innerHTML = `<span class="badge ${data.is_valid ? 'ok' : 'fail'}">${data.is_valid ? 'VALID' : 'INVALID'}</span>`;
  renderIssues(document.getElementById('topic-issues'), data);
  const intentsData = await post('/api/intents', { topic });
  const intentsEl = document.getElementById('topic-intents');
  intentsEl.innerHTML = intentsData.intents.map(i => `<div class="step">${i}</div>`).join('') || '<p style="font-size:0.8rem;color:#71717a;">none</p>';
}

flowSelect.addEventListener('change', loadFlow);
topicSelect.addEventListener('change', loadTopic);
loadFlow();
loadTopic();
</script>
</body>
</html>
"""
)


def create_app() -> FastAPI:
    app = FastAPI(title="AI Copilot Agents")

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return _PAGE

    @app.get("/api/bundled-flow/{name}")
    def bundled_flow(name: str) -> dict[str, Any]:
        if name not in FLOW_NAMES:
            raise HTTPException(status_code=404, detail=f"unknown flow {name!r}")
        return load_bundled_flow(name)

    @app.get("/api/bundled-topic/{name}")
    def bundled_topic(name: str) -> dict[str, Any]:
        if name not in TOPIC_NAMES:
            raise HTTPException(status_code=404, detail=f"unknown topic {name!r}")
        return load_bundled_topic(name)

    @app.post("/api/validate-flow")
    def validate_flow_endpoint(request: FlowRequest) -> dict[str, object]:
        try:
            result = validate_flow(request.flow)
        except (KeyError, TypeError, AttributeError) as exc:
            raise HTTPException(status_code=400, detail=f"malformed flow: {exc}") from exc
        return result.as_dict()

    @app.post("/api/validate-topic")
    def validate_topic_endpoint(request: TopicRequest) -> dict[str, object]:
        try:
            result = validate_topic(request.topic)
        except (KeyError, TypeError, AttributeError) as exc:
            raise HTTPException(status_code=400, detail=f"malformed topic: {exc}") from exc
        return result.as_dict()

    @app.post("/api/connectors")
    def connectors(request: FlowRequest) -> dict[str, list[str]]:
        return {"connectors": list_connectors(request.flow)}

    @app.post("/api/intents")
    def intents(request: TopicRequest) -> dict[str, list[str]]:
        return {"intents": list_intents(request.topic)}

    return app
