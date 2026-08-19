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
.workflow.env              # TASK_ID + BRANCH (identity) — at the project ROOT, not inside
.workflow/                 #   .workflow/, so gitignoring the directory does not cover it
├── actions.yaml           # what consume should do per event kind
├── CONVENTIONS.md         # project conventions the agent reads first
├── artifacts/             # attached evidence files
├── consumed/              # processed markers
├── events.jsonl           # audit log (append-only)
└── state.json             # consumer bookkeeping
```

Add **both** to the project's `.gitignore` — the identity file sits at the repository root,
so one line does not cover it:

```gitignore
.workflow/
.workflow.env
```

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

The agent writes markers; someone else consumes them.

- **agent wrapper** (start here): call the agent through `hooks/agent-wrapper.sh`. It runs
  once the agent has finished, which is after every marker it was going to write.
- **git hook**: `cp hooks/post-commit.hook .git/hooks/post-commit && chmod +x .git/hooks/post-commit`.
  ⚠️ Check the order your agent works in first. The protocol has it verify, then report — so
  it usually commits *before* running `wf request-review`, and this hook has already fired by
  then. Right when the agent reports before committing, or as a safety net beside the wrapper.
- **manual**: run `wf consume` yourself.

They are safe to combine: `wf consume` takes an exclusive lock, so two of them racing produce
one set of actions, not two.

## 6. Stop the agent from consuming its own request

**This is the step that makes the invariant real, and it is not in this repository.** Nothing
in `wf` can stop an agent from running `wf consume` — same binary, same permissions, same
shell. The layer's own README says as much: it is a discipline layer, not a sandbox.

The enforcement point is your agent host's permission layer. In Claude Code, one line in
`.claude/settings.json`:

```json
{ "permissions": { "deny": ["Bash(wf consume:*)"] } }
```

Other hosts have an equivalent. Without one of them, "the agent can request, it cannot
approve" is a sentence in a document rather than a property of the system.

## 7. Done

Give the agent a task. It will keep a live plan, ask when ambiguous, run
self-tests, then run `wf request-review`. The hook (or wrapper) turns that
into your configured action and appends the event to `events.jsonl`.

`wf status` shows the current state at any time.

## Security notes

This is a discipline layer, not a sandbox. A malicious agent can edit anything
inside its own workspace, including `.workflow/`. The built-in defenses guard
against accidents: symlinked marker paths, oversized markers, identity
mismatches between tasks, and duplicate processing.
