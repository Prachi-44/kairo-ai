import pytest
from fastapi.testclient import TestClient

from kairo.api.app import create_app


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings))


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_approved_repositories(client):
    ids = {r["repo_id"] for r in client.get("/api/repositories/approved").json()}
    assert ids == {"click", "zod", "jsoncpp"}


def test_unapproved_repository_is_403(client):
    r = client.get("/api/repositories/not-real")
    assert r.status_code == 403 and r.json()["error"] == "repository_not_approved"


def test_uncloned_repository_is_404(client):
    assert client.get("/api/repositories/click").status_code == 404


def test_stage_registry_is_honest(client):
    stages = {s["stage"]: s["implementation"] for s in client.get("/api/pipeline/stages").json()}
    assert stages["environment"] == "implemented"
    assert stages["repository"] == "implemented"
    assert stages["harbor_validation"] == "scaffolded"


def test_tasks_empty_before_any_run(client):
    assert client.get("/api/tasks").json() == []


def test_harbor_status_reports_provisional_spec(client):
    body = client.get("/api/harbor/status").json()
    assert body["spec_status"] == "provisional"
