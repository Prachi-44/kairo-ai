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


def test_llm_status_when_unconfigured(client, monkeypatch):
    monkeypatch.delenv("KAIRO_LLM_API_KEY", raising=False)
    body = client.get("/api/llm/status").json()
    assert "configured" in body


def test_task_detail_decision_evidence_and_export_flow(client, settings):
    from datetime import UTC, datetime

    from kairo.models import (
        CommandEvidence,
        GeneratedTests,
        ReferenceSolution,
        TaskPackage,
        TaskSpec,
    )

    services = client.app.state.services
    spec = TaskSpec(
        task_id="click-demo-9999aaaa",
        repo_id="click",
        base_commit="08b803cf32ce",
        title="Demo Click Feature",
        instruction="Add demo behavior cleanly to Click. " * 10,
        acceptance_criteria=["Criterion one", "Criterion two", "Criterion three"],
        target_files=["src/click/core.py"],
        generated_by="manual",
    )
    pkg = TaskPackage(
        spec=spec,
        solution=ReferenceSolution(
            task_id=spec.task_id,
            patch="diff --git a/src/click/core.py b/src/click/core.py\n+x = 1\n",
            generated_by="manual",
            modified_files=["src/click/core.py"],
        ),
        tests=GeneratedTests(
            task_id=spec.task_id,
            files={"tests/test_demo.py": "def test_ok():\n    assert True\n"},
            run_command=["pytest", "-q", "tests/test_demo.py"],
            generated_by="manual",
        ),
    )
    services.store.save("tasks", spec.task_id, spec)
    services.store.save("packages", spec.task_id, pkg)
    ev = CommandEvidence(
        argv=["pytest"], cwd="/app", exit_code=0, stdout="1 passed", stderr="",
        started_at=datetime.now(UTC), duration_sec=0.2,
    )
    rec = services.evidence.record_model(spec.task_id, "execution", "with_solution", ev)

    detail = client.get(f"/api/tasks/{spec.task_id}")
    assert detail.status_code == 200
    assert detail.json()["spec"]["task_id"] == spec.task_id
    assert detail.json()["evidence"][0]["verified"] is True

    dec = client.post(
        f"/api/tasks/{spec.task_id}/decision",
        json={"decision": "accepted", "notes": "Looks solid"},
    )
    assert dec.status_code == 200
    assert dec.json()["decision"] == "accepted"

    q = client.post(f"/api/tasks/{spec.task_id}/quality")
    assert q.status_code == 200

    pkg_res = client.post(f"/api/tasks/{spec.task_id}/package-harbor")
    assert pkg_res.status_code == 200
    assert "task_dir" in pkg_res.json()

    ev_payload = client.get(f"/api/tasks/{spec.task_id}/evidence/{rec.evidence_id}")
    assert ev_payload.status_code == 200
    assert ev_payload.json()["payload"]["exit_code"] == 0

    exp_json = client.get(f"/api/tasks/{spec.task_id}/report/export?format=json")
    assert exp_json.status_code == 200
    assert exp_json.json()["spec"]["task_id"] == spec.task_id

    exp_md = client.get(f"/api/tasks/{spec.task_id}/report/export?format=markdown")
    assert exp_md.status_code == 200
    assert "KAIRO Validation Evidence Report" in exp_md.text

    reports = client.get("/api/evidence/reports")
    assert reports.status_code == 200
    assert len(reports.json()) == 1
