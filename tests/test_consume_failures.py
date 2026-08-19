#!/usr/bin/env python3
"""The paths where consuming goes wrong.

Every case here is one where the layer stays silent about its own failure. That is the worst
shape a discipline layer can fail in: the agent believes it reported, the human believes the
consumer ran, and the only evidence that neither happened is an absence.
"""

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / "scripts" / "wf"


def wf(args, cwd, env_extra=None):
    env = dict(os.environ)
    env.update(env_extra or {})
    return subprocess.run(
        [sys.executable, str(WF), *args], cwd=str(cwd), env=env,
        capture_output=True, text=True, timeout=60,
    )


def events(project):
    path = project / ".workflow" / "events.jsonl"
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.fixture
def project(tmp_path):
    directory = tmp_path / "proj"
    directory.mkdir()
    assert wf(["init"], directory).returncode == 0
    return directory


def set_actions(project, text):
    (project / ".workflow" / "actions.yaml").write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- the wrapper

def path_with_wf(tmp_path):
    """A PATH where `wf` resolves to this repository's script."""
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    shim = bindir / "wf"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{WF}" "$@"\n', encoding="utf-8")
    shim.chmod(shim.stat().st_mode | stat.S_IEXEC)
    return f"{bindir}{os.pathsep}{os.environ['PATH']}"


def test_the_wrapper_consumes_even_when_the_agent_exits_non_zero(project, tmp_path):
    """The failing agent is exactly the run whose markers matter most.

    An agent that stopped because it was blocked exits non-zero and has just written the
    `blocked` marker. A wrapper that gives up there consumes nothing precisely when there is
    something to consume.
    """
    set_actions(project, 'blocked:\n  - "echo consumed"\n')
    assert wf(["blocked", "--reason", "need a key"], project).returncode == 0
    done = subprocess.run(
        ["sh", str(ROOT / "hooks" / "agent-wrapper.sh"), "sh", "-c", "exit 3"],
        cwd=str(project), capture_output=True, text=True, timeout=60,
        env={**os.environ, "PATH": path_with_wf(tmp_path)},
    )
    kinds = [e.get("type") for e in events(project)]
    assert "blocked" in kinds, f"wrapper never consumed: {done.stdout} {done.stderr}"
    assert "agent exited with 3" in done.stdout


# ---------------------------------------------------------------- action failures

def test_an_unsplittable_command_is_reported_rather_than_a_traceback(project):
    # A single apostrophe in a summary is enough, and summaries are free text.
    set_actions(project, 'review_requested:\n  - "echo --title \'{summary}\'"\n')
    assert wf(["request-review", "--summary", "it's done"], project).returncode == 0
    done = wf(["consume"], project)
    assert "Traceback" not in done.stderr, done.stderr
    assert "quotation" in (done.stdout + done.stderr).lower()


def test_a_failed_action_does_not_record_the_event_twice(project):
    """The audit log is the zero-config value; a duplicate entry is a lie about what happened."""
    set_actions(project, 'review_requested:\n  - "sh -c \'exit 7\'"\n')
    assert wf(["request-review", "--summary", "done"], project).returncode == 0
    wf(["consume"], project)
    wf(["consume"], project)
    requested = [e for e in events(project) if e.get("type") == "review_requested"]
    assert len(requested) == 1, [e.get("type") for e in events(project)]


# ---------------------------------------------------------------- concurrency

def test_two_consumers_run_the_action_once(project, tmp_path):
    """`wf consume` is wired into a hook *and* a wrapper by the install doc.

    Whoever installs both gets two draft PRs for one review request.
    """
    marker = tmp_path / "fired.log"
    set_actions(project, f'review_requested:\n  - "sh -c \'sleep 1; echo x >> {marker}\'"\n')
    assert wf(["request-review", "--summary", "done"], project).returncode == 0
    running = [
        subprocess.Popen([sys.executable, str(WF), "consume"], cwd=str(project),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for _ in range(2)
    ]
    for handle in running:
        handle.wait(timeout=60)
        handle.stdout.close()
        handle.stderr.close()
    fired = marker.read_text(encoding="utf-8").count("x") if marker.exists() else 0
    assert fired == 1, f"action fired {fired} times"
