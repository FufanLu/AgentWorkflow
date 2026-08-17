# Install AgentWorkflow in a project (≈10 minutes)

## 1. Install the skill (one-time)

Give the agent access to `SKILL.md`:

- **Claude Code**: copy `SKILL.md` into `.claude/skills/agent-workflow/SKILL.md`
- **Codex**: copy it into `.agents/skills/agent-workflow/SKILL.md`
- **Anything else**: whatever skill-injection mechanism the agent supports.

## 2. Make `wf` available

Either add `scripts/wf` to `PATH`:

```bash
ln -s "$PWD/scripts/wf" /usr/local/bin/wf
```

or invoke it by path everywhere below (`python3 path/to/scripts/wf …`).
It is a single Python 3 file, stdlib only, no dependencies.

## 3. Initialize the project

In the project root (git branch checked out):

```bash
wf init
```

This creates:

```text
.workflow/
├── .workflow.env          # TASK_ID + BRANCH (identity; do not commit)
├── actions.yaml           # what consume should do per event kind
├── CONVENTIONS.md         # project conventions the agent reads first
├── artifacts/             # attached evidence files
├── consumed/              # processed markers
├── events.jsonl           # audit log (append-only)
└── state.json             # consumer bookkeeping
```

Add `.workflow/` to the project's `.gitignore`.

## 4. Configure actions

Edit `.workflow/actions.yaml`. The zero-config default already records every
event into `events.jsonl`; actions add real-world effects, e.g.:

```yaml
review_requested:
  - 'gh pr create --draft --title "Review: {summary}" --body "Task {task_id} on {branch} requests human review."'
blocked:
  - 'gh issue comment {task_id} --body "Blocked: {reason}"'
artifact_attached:
```

Placeholders: `{task_id}` `{branch}` `{request_id}` `{summary}` `{reason}`
`{artifact}` `{artifact_name}`. Wrap the whole command in single quotes and use
double quotes inside for grouping — commands are split shell-style (`shlex`) and
run without a shell. `actions.json` with the same shape works too.

## 5. Wire the consumer

The agent writes markers; someone else consumes them. Pick one:

- **git hook**: `cp hooks/post-commit.hook .git/hooks/post-commit && chmod +x .git/hooks/post-commit`
- **agent wrapper**: call the agent through `hooks/agent-wrapper.sh`
- **manual**: run `wf consume` after the agent finishes

## 6. Done

Give the agent a task. It will keep a live plan, ask when ambiguous, run
self-tests, then run `wf request-review`. The hook (or wrapper) turns that
into your configured action and appends the event to `events.jsonl`.

`wf status` shows the current state at any time.

## Security notes

This is a discipline layer, not a sandbox. A malicious agent can edit anything
inside its own workspace, including `.workflow/`. The built-in defenses guard
against accidents: symlinked marker paths, oversized markers, identity
mismatches between tasks, and duplicate processing.
