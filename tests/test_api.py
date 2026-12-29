import json

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.providers.demo import DemoProvider


@pytest.fixture
def client(tmp_path):
    providers = {x: DemoProvider(x, x, delay=0) for x in ("claude", "chatgpt", "gemini")}
    return TestClient(create_app(Settings(data_dir=tmp_path), providers))


BODY = {"question": "Hi there", "members": ["claude", "chatgpt", "gemini"], "chair": "claude"}


def test_ask_streams_and_saves(client):
    id = client.post("/api/conversations").json()["id"]
    response = client.post(f"/api/conversations/{id}/ask", json=BODY)
    last = json.loads(response.text.strip().split("\n\n")[-1].removeprefix("data: "))
    assert last["stage"] == "done"
    saved = client.get(f"/api/conversations/{id}").json()
    assert saved["title"] == "Hi there"
    assert saved["turns"] == [last]  # including labels and leaderboard


def test_rejects_bad_input(client):
    id = client.post("/api/conversations").json()["id"]
    url = f"/api/conversations/{id}/ask"
    assert client.post(url, json={**BODY, "question": "  "}).status_code == 422
    assert client.post(url, json={**BODY, "chair": "nobody"}).status_code == 422
    assert client.get("/api/conversations/not-an-id").status_code == 422


def test_rejects_other_hosts(client):
    assert client.get("/api/conversations", headers={"host": "evil.example"}).status_code == 400


def test_delete(client):
    id = client.post("/api/conversations").json()["id"]
    assert client.delete(f"/api/conversations/{id}").status_code == 204
    assert client.get(f"/api/conversations/{id}").status_code == 404


def test_models_and_usage(client):
    assert client.get("/api/providers").json()[0]["models"][0]["id"] == "demo-fast"
    assert client.get("/api/usage").json()["claude"][0]["used_percent"] == 12
    id = client.post("/api/conversations").json()["id"]
    url = f"/api/conversations/{id}/ask"
    assert client.post(url, json={**BODY, "models": {"claude": "--evil"}}).status_code == 422
    client.post(url, json={**BODY, "models": {"claude": "demo-smart"}})
    assert client.get(f"/api/conversations/{id}").json()["turns"][0]["models"] == {"claude": "demo-smart"}
