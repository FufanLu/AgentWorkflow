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

# ⚠️ 这里刻意**没有** `set -e`。
# 装了它的话，agent 以非零退出时整个脚本当场结束，下面的 `wf consume` 永远跑不到 ——
# 而那正是最该消费的一次运行：一个卡住的 agent 会先写 `blocked` marker 再非零退出。
# 同样的理由，`$?` 必须在 agent 之后立刻取，不能隔着任何命令。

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
