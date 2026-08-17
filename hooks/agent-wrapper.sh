#!/bin/sh
# AgentWorkflow agent wrapper.
#
# Runs your agent CLI, then consumes whatever workflow markers the agent wrote.
# Usage:
#   ./hooks/agent-wrapper.sh claude -p "fix the bug" --allowedTools "Bash"
#   ./hooks/agent-wrapper.sh codex exec "fix the bug"
#
# The agent must be able to find `wf` on PATH. If it cannot, either symlink
# scripts/wf into a PATH directory or export WF=/path/to/scripts/wf and replace
# the last line with: exec "$WF" consume

set -e

if [ "$#" -lt 1 ]; then
  echo "usage: $0 <agent-cli> [args...]" >&2
  exit 2
fi

AGENT="$1"
shift

"$AGENT" "$@"
STATUS=$?

echo "---"
echo "agent exited with $STATUS — consuming workflow markers"
exec wf consume
