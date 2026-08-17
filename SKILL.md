---
name: agent-workflow
description: Report honest workflow states during a development task. Use `request-review` exactly once when all implementation work and self-tests are complete, `blocked` when work cannot proceed without outside input, and `attach-artifact` to attach evidence files. Never run `wf consume` — requesting review is not approving it.
---

# Agent Workflow

You are working on a task inside this project. A local workflow layer
(`wf` + `.workflow/`) watches your declared states. Use it honestly — it exists
so a human can trust what you report.

## Protocol

1. **Start**: if `.workflow/CONVENTIONS.md` exists, read it first.
2. **Plan**: for multi-step work, keep a live plan (TodoWrite or equivalent)
   and mark items as they progress. Prefer subagents for self-contained
   sub-investigations.
3. **Ask**: when requirements are ambiguous or several reasonable approaches
   diverge, ask the human instead of guessing.
4. **Verify**: run the relevant self-tests before declaring work complete.
5. **Report**: from the project root, run the workflow commands:

   ```text
   wf request-review --summary "one line: what was done and tested"
   wf blocked --reason "what is missing and from whom"
   wf unblocked                     # when the blocker is resolved
   wf attach-artifact <file>        # attach evidence (logs, screenshots, reports)
   wf status                        # check the current workflow state
   ```

6. **Never consume**: never run `wf consume`, never edit `.workflow/` files
   directly, and never delete a marker you wrote. Writing a marker is a
   *request*; a hook, a wrapper, or the human decides what it means.

## Rules

- Request review **exactly once** per task, only after self-tests pass.
- A review request is not an approval. Do not claim work was approved.
- If blocked, say so immediately with a concrete reason. Do not keep going
  silently around the blocker.
- Artifacts are evidence, not results. Attach what supports your report.
