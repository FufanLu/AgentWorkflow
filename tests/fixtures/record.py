import json
import os
import sys

out = os.environ.get("RECORD_OUT")
if not out:
    raise SystemExit("RECORD_OUT not set")
entry = {
    "args": sys.argv[1:],
    "env": {
        key: os.environ.get(key)
        for key in (
            "WORKFLOW_TASK_ID",
            "WORKFLOW_BRANCH",
            "WORKFLOW_EVENT",
            "WORKFLOW_ARTIFACT",
            "WORKFLOW_ARTIFACT_NAME",
            "WORKFLOW_REQUEST_ID",
            "WORKFLOW_SUMMARY",
        )
    },
}
with open(out, "a", encoding="utf-8") as stream:
    stream.write(json.dumps(entry, sort_keys=True) + "\n")
