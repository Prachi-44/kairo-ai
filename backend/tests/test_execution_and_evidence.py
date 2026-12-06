import subprocess
import sys

import pytest

from kairo.evidence.store import FileEvidenceStore
from kairo.exceptions import EvidenceError, ExecutionError
from kairo.execution.runner import CommandRunner
from kairo.execution.workspace import WorkspaceManager


def test_runner_captures_real_output(tmp_path):
    ev = CommandRunner(30).run([sys.executable, "-c", "import sys;print('o');sys.exit(3)"], tmp_path)
    assert ev.exit_code == 3 and ev.stdout.strip() == "o" and not ev.timed_out


def test_runner_reports_timeout(tmp_path):
    ev = CommandRunner(30).run([sys.executable, "-c", "import time;time.sleep(5)"], tmp_path,
                               timeout_sec=1)
    assert ev.timed_out and ev.exit_code is None


def test_runner_reports_missing_executable(tmp_path):
    ev = CommandRunner(30).run(["definitely-not-a-real-binary"], tmp_path)
    assert ev.exit_code is None and "failed to start" in ev.stderr


def test_runner_strips_kairo_env(tmp_path, monkeypatch):
    monkeypatch.setenv("KAIRO_LLM_API_KEY", "secret")
    ev = CommandRunner(30).run(
        [sys.executable, "-c", "import os;print(os.environ.get('KAIRO_LLM_API_KEY'))"], tmp_path)
    assert ev.stdout.strip() == "None"


def test_evidence_roundtrip_and_tamper_detection(tmp_path):
    runner = CommandRunner(30)
    ev = runner.run([sys.executable, "-c", "print(1)"], tmp_path)
    store = FileEvidenceStore(tmp_path / "ev")
    rec = store.record_model("task-1", "execution", "baseline", ev)
    assert store.verify(rec)
    assert [r.evidence_id for r in store.list_for_task("task-1")] == [rec.evidence_id]
    (tmp_path / "ev" / rec.relative_path).write_text("{}")
    assert not store.verify(rec)


def test_evidence_rejects_unsafe_task_id(tmp_path):
    ev = CommandRunner(30).run([sys.executable, "-c", "pass"], tmp_path)
    with pytest.raises(EvidenceError):
        FileEvidenceStore(tmp_path).record_model("../x", "s", "k", ev)


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_worktree_patch_roundtrip(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    (repo / "a.txt").write_text("one\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "init")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True,
                         text=True, check=True).stdout.strip()
    patch = ("diff --git a/a.txt b/a.txt\n--- a/a.txt\n+++ b/a.txt\n@@ -1 +1,2 @@\n one\n+two\n")
    wm = WorkspaceManager(tmp_path / "ws", CommandRunner(30))
    ws = wm.create(repo, sha, "t1")
    wm.apply_patch(ws, patch)
    assert (ws / "a.txt").read_text() == "one\ntwo\n"
    wm.remove(repo, ws)
    assert not ws.exists()


def test_write_files_blocks_escape(tmp_path):
    wm = WorkspaceManager(tmp_path, CommandRunner(30))
    with pytest.raises(ExecutionError):
        wm.write_files(tmp_path, {"../evil.txt": "x"})
