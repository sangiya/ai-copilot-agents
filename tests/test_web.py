from fastapi.testclient import TestClient

from ai_copilot_agents.registry import (
    FLOW_NAMES,
    TOPIC_NAMES,
    load_bundled_flow,
    load_bundled_topic,
)
from ai_copilot_agents.web import create_app


def _client() -> TestClient:
    return TestClient(create_app())


class TestIndex:
    def test_serves_html(self) -> None:
        response = _client().get("/")
        assert response.status_code == 200
        assert "AI Copilot Agents" in response.text


class TestBundledFlow:
    def test_returns_a_real_bundled_flow(self) -> None:
        name = FLOW_NAMES[0]
        response = _client().get(f"/api/bundled-flow/{name}")
        assert response.status_code == 200
        assert response.json() == load_bundled_flow(name)

    def test_404_for_an_unknown_flow(self) -> None:
        response = _client().get("/api/bundled-flow/does-not-exist")
        assert response.status_code == 404


class TestValidateFlow:
    def test_a_real_bundled_flow_is_valid(self) -> None:
        flow = load_bundled_flow(FLOW_NAMES[0])
        response = _client().post("/api/validate-flow", json={"flow": flow})
        assert response.status_code == 200
        assert response.json()["is_valid"] is True

    def test_a_renamed_action_breaks_run_after(self) -> None:
        flow = load_bundled_flow(FLOW_NAMES[0])
        action_names = list(flow["actions"])
        flow["actions"]["Renamed_action"] = flow["actions"].pop(action_names[0])
        response = _client().post("/api/validate-flow", json={"flow": flow})
        body = response.json()
        assert body["is_valid"] is False
        assert len(body["errors"]) > 0


class TestBundledTopic:
    def test_returns_a_real_bundled_topic(self) -> None:
        name = TOPIC_NAMES[0]
        response = _client().get(f"/api/bundled-topic/{name}")
        assert response.status_code == 200
        assert response.json() == load_bundled_topic(name)


class TestValidateTopic:
    def test_a_real_bundled_topic_is_valid(self) -> None:
        topic = load_bundled_topic(TOPIC_NAMES[0])
        response = _client().post("/api/validate-topic", json={"topic": topic})
        assert response.status_code == 200
        assert response.json()["is_valid"] is True


class TestIntents:
    def test_lists_intents_for_a_real_topic(self) -> None:
        topic = load_bundled_topic(TOPIC_NAMES[0])
        response = _client().post("/api/intents", json={"topic": topic})
        assert response.status_code == 200
        assert isinstance(response.json()["intents"], list)
