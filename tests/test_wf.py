import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / "scripts" / "wf"
RECORD = ROOT / "tests" / "fixtures" / "record.py"


def run(args, cwd, env_extra=None):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(WF), *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
    )


def read_marker(project, name):
    path = project / ".workflow" / name
    return json.loads(path.read_text(encoding="utf-8"))


def events(project):
    path = project / ".workflow" / "events.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture
def project(tmp_path):
    return tmp_path / "proj"


def make_project(tmp_path):
    project = tmp_path / "proj"
    project.mkdir()
    return project


def test_init_creates_layout_and_refuses_second_init(tmp_path):
    project = make_project(tmp_path)
    result = run(["init"], project)
    assert result.returncode == 0, result.stderr
    wfdir = project / ".workflow"
    assert (wfdir / "actions.yaml").is_file()
    assert (wfdir / "CONVENTIONS.md").is_file()
    assert (wfdir / "consumed").is_dir()
    assert (wfdir / "artifacts").is_dir()
    identity = (project / ".workflow.env").read_text(encoding="utf-8")
    assert "TASK_ID=" in identity and "BRANCH=" in identity
    second = run(["init"], project)
    assert second.returncode != 0


def test_init_update_refreshes_branch(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    (project / ".workflow.env").write_text(
        "TASK_ID=11111111-1111-4111-8111-111111111111\nBRANCH=old\n",
        encoding="utf-8",
    )
    result = run(["init", "--update"], project)
    assert result.returncode == 0, result.stderr
    identity = (project / ".workflow.env").read_text(encoding="utf-8")
    assert "TASK_ID=11111111-1111-4111-8111-111111111111" in identity
    assert "BRANCH=old" not in identity


def test_request_review_writes_marker_and_is_idempotent(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    result = run(["request-review", "--summary", "done and tested"], project)
    assert result.returncode == 0, result.stderr
    marker = read_marker(project, "review-request.json")
    assert marker["schema_version"] == 1
    assert marker["summary"] == "done and tested"
    uuid.UUID(marker["request_id"])
    uuid.UUID(marker["task_id"])
    assert isinstance(marker["requested_at_unix_ms"], int)
    again = run(["request-review", "--summary", "other"], project)
    assert again.returncode == 0
    assert read_marker(project, "review-request.json")["request_id"] == marker["request_id"]
    assert "already requested" in again.stdout


def test_request_review_refuses_symlinked_workflow_dir(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    shutil.rmtree(project / ".workflow")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (project / ".workflow").symlink_to(elsewhere, target_is_directory=True)
    result = run(["request-review"], project)
    assert result.returncode != 0
    assert "symlink" in result.stderr


def test_request_review_refuses_symlinked_marker(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    (project / ".workflow" / "review-request.json").symlink_to(project / ".workflow.env")
    result = run(["request-review"], project)
    assert result.returncode != 0
    assert "symlink" in result.stderr


def test_blocked_unblocked_cycle(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    result = run(["blocked", "--reason", "waiting for credentials"], project)
    assert result.returncode == 0, result.stderr
    marker = read_marker(project, "blocked.json")
    assert marker["reason"] == "waiting for credentials"
    uuid.UUID(marker["blocked_id"])
    second = run(["blocked", "--reason", "x"], project)
    assert second.returncode != 0
    assert run(["unblocked"], project).returncode == 0
    assert not (project / ".workflow" / "blocked.json").exists()
    assert events(project)[-1]["type"] == "blocked_resolved"
    assert run(["unblocked"], project).returncode == 0


def test_blocked_requires_reason(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    result = run(["blocked"], project)
    assert result.returncode != 0


def test_attach_artifact_copies_and_records(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    source = tmp_path / "report.txt"
    source.write_text("evidence", encoding="utf-8")
    result = run(["attach-artifact", str(source)], project)
    assert result.returncode == 0, result.stderr
    log = [
        json.loads(line)
        for line in (project / ".workflow" / "artifacts.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    record = log[-1]
    assert record["schema_version"] == 1
    assert record["original_name"] == "report.txt"
    assert record["size"] == len(b"evidence")
    stored = project / ".workflow" / "artifacts" / record["stored_name"]
    assert stored.read_bytes() == b"evidence"


def test_attach_artifact_refuses_missing_file(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    result = run(["attach-artifact", str(tmp_path / "nope.txt")], project)
    assert result.returncode != 0


def test_consume_without_actions_logs_and_moves_marker(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    actions = project / ".workflow" / "actions.yaml"
    actions.write_text(
        "review_requested:\nblocked:\nartifact_attached:\n",
        encoding="utf-8",
    )
    assert run(["request-review", "--summary", "s"], project).returncode == 0
    result = run(["consume"], project)
    assert result.returncode == 0, result.stderr
    kinds = [e["type"] for e in events(project)]
    assert kinds == ["review_requested"]
    assert not (project / ".workflow" / "review-request.json").exists()
    consumed = list((project / ".workflow" / "consumed").iterdir())
    assert len(consumed) == 1
    again = run(["consume"], project)
    assert again.returncode == 0
    assert "nothing to consume" in again.stdout


def test_consume_runs_configured_actions_with_placeholders(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    actions = project / ".workflow" / "actions.yaml"
    actions.write_text(
        "review_requested:\n"
        f"  - '{sys.executable} {RECORD} --summary=\"{{summary}}\"'\n"
        "blocked:\n"
        "artifact_attached:\n",
        encoding="utf-8",
    )
    record_out = tmp_path / "record.jsonl"
    assert run(["request-review", "--summary", "fixed the bug"], project).returncode == 0
    result = run(["consume"], project, {"RECORD_OUT": str(record_out)})
    assert result.returncode == 0, result.stderr
    rows = [json.loads(line) for line in record_out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["args"] == ["--summary=fixed the bug"]
    assert rows[0]["env"]["WORKFLOW_EVENT"] == "review_requested"
    assert rows[0]["env"]["WORKFLOW_TASK_ID"]
    assert rows[0]["env"]["WORKFLOW_SUMMARY"] == "fixed the bug"
    kinds = [e["type"] for e in events(project)]
    assert kinds == ["review_requested", "action_completed"]


def test_consume_records_failed_actions(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    actions = project / ".workflow" / "actions.yaml"
    actions.write_text(
        "review_requested:\n  - \"false\"\nblocked:\nartifact_attached: []\n",
        encoding="utf-8",
    )
    assert run(["request-review"], project).returncode == 0
    result = run(["consume"], project)
    assert result.returncode == 0, result.stderr
    action_events = [e for e in events(project) if e["type"] == "action_completed"]
    assert action_events[0]["exit_code"] != 0


def test_consume_refuses_foreign_task_marker(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    assert run(["request-review"], project).returncode == 0
    marker_path = project / ".workflow" / "review-request.json"
    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    marker["task_id"] = "99999999-9999-4999-8999-999999999999"
    marker_path.write_text(json.dumps(marker), encoding="utf-8")
    result = run(["consume"], project)
    assert result.returncode != 0
    assert marker_path.exists()


def test_blocked_notified_only_once_then_resolved(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    actions = project / ".workflow" / "actions.yaml"
    actions.write_text(
        "review_requested:\nblocked:\n"
        f"  - '{sys.executable} {RECORD} --reason=\"{{reason}}\"'\n"
        "artifact_attached:\n",
        encoding="utf-8",
    )
    record_out = tmp_path / "record.jsonl"
    assert run(["blocked", "--reason", "missing key"], project).returncode == 0
    first = run(["consume"], project, {"RECORD_OUT": str(record_out)})
    assert first.returncode == 0, first.stderr
    second = run(["consume"], project, {"RECORD_OUT": str(record_out)})
    assert "nothing to consume" in second.stdout
    rows = [json.loads(line) for line in record_out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["args"] == ["--reason=missing key"]
    assert (project / ".workflow" / "blocked.json").exists()
    assert run(["unblocked"], project).returncode == 0
    kinds = [e["type"] for e in events(project)]
    assert "blocked" in kinds and "blocked_resolved" in kinds


def test_consume_artifacts_fires_actions_once(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    actions = project / ".workflow" / "actions.yaml"
    actions.write_text(
        "review_requested:\nblocked:\nartifact_attached:\n"
        f'  - "{sys.executable} {RECORD} --art={{artifact_name}}"\n',
        encoding="utf-8",
    )
    record_out = tmp_path / "record.jsonl"
    source = tmp_path / "shot.png"
    source.write_bytes(b"png-bytes")
    assert run(["attach-artifact", str(source)], project).returncode == 0
    result = run(["consume"], project, {"RECORD_OUT": str(record_out)})
    assert result.returncode == 0, result.stderr
    rows = [json.loads(line) for line in record_out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["args"][0].startswith("--art=")
    assert rows[0]["args"][0].endswith("-shot.png")
    assert rows[0]["env"]["WORKFLOW_ARTIFACT"].endswith(rows[0]["env"]["WORKFLOW_ARTIFACT_NAME"])
    second = run(["consume"], project, {"RECORD_OUT": str(record_out)})
    assert "nothing to consume" in second.stdout


def test_actions_json_fallback(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    (project / ".workflow" / "actions.yaml").unlink()
    actions = project / ".workflow" / "actions.json"
    actions.write_text(
        json.dumps({"review_requested": [], "blocked": [], "artifact_attached": []}),
        encoding="utf-8",
    )
    assert run(["request-review"], project).returncode == 0
    result = run(["consume"], project)
    assert result.returncode == 0, result.stderr


def test_unknown_action_kind_rejected(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    actions = project / ".workflow" / "actions.yaml"
    actions.write_text("bogus:\n  - \"echo hi\"\n", encoding="utf-8")
    result = run(["consume"], project)
    assert result.returncode != 0
    assert "unknown event kind" in result.stderr


def test_status_reports_state(tmp_path):
    project = make_project(tmp_path)
    assert run(["init"], project).returncode == 0
    assert run(["request-review"], project).returncode == 0
    result = run(["status"], project)
    assert result.returncode == 0
    assert "task" in result.stdout
    assert "review-request.json" in result.stdout
    nowhere = tmp_path / "nowhere"
    nowhere.mkdir()
    fresh = run(["status"], nowhere)
    assert "not initialized" in fresh.stdout
