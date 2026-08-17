# AgentWorkflow

A workflow discipline for AI coding agents, packaged as an installable skill plus a
small marker-based command-line tool.

The agent works inside a project and reports honest workflow states by writing
marker files into `.workflow/`. A separate step — run by a hook, a wrapper script,
or a human, never by the agent itself — consumes those markers, runs the actions
the project configured, and appends every event to an audit log.

The invariant that makes this useful: **the agent can request, it cannot approve.**
Writing a marker is a request. Running `wf consume` is the project's own decision
about what that request means (open a draft PR, add a label, send a notification —
or simply record it in the audit log).

## Concepts

| Term | Meaning |
|------|---------|
| marker | A JSON file in `.workflow/` the agent writes to report a state (`review-request.json`, `blocked.json`) or an artifact record |
| identity | `.workflow.env` — `TASK_ID` and `BRANCH` of this workspace, written by `wf init` |
| consumer | `wf consume` — validates markers, runs configured actions, appends to `events.jsonl` |
| audit log | `.workflow/events.jsonl` — one JSON line per event, the zero-config value |

## Commands

```text
wf init [--update]                create .workflow/ + identity + actions template
wf request-review [--summary …]   agent: declare work complete, request human review
wf blocked --reason …             agent: declare work blocked
wf unblocked                      agent: declare the blocker resolved
wf attach-artifact <file>         agent: attach a file as evidence
wf status                         any side: what is pending / consumed
wf consume                        orchestrator only: process pending markers
```

The agent never runs `wf consume` and never edits `.workflow/` files directly.
That separation is the whole point; see SKILL.md.

## Quick start

```bash
git clone https://github.com/FufanLu/AgentWorkflow.git
cd AgentWorkflow && python3 scripts/wf --help
```

Full 10-minute install for a target project: [docs/INSTALL.md](docs/INSTALL.md).
Agent-facing instructions: [SKILL.md](SKILL.md).

## Layout

```text
SKILL.md                      agent-facing protocol
scripts/wf                    the only CLI (python3, stdlib only)
schema/*.schema.json          public marker schemas
conventions/CONVENTIONS.template.md
hooks/                        post-commit hook + agent wrapper templates
docs/INSTALL.md               10-minute install
tests/                        pytest suite
```

## Security model

This is a **discipline layer, not a sandbox**. A malicious agent can write anything
it wants into its own workspace. The protections here are against accidents and
path tricks (symlinked `.workflow/` entries, oversized markers, identity mismatches
across tasks), not against a hostile agent.

## License

Apache-2.0. See [LICENSE](LICENSE).
