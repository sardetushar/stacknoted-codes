"""Sample portable hook handler. Never executes event-supplied commands."""
import json
from pathlib import Path
import sys


def decide(event):
    name = event["hook_event_name"]
    profile = event.get("tool_profile", {})
    family = profile.get("name")

    if name == "PreToolUse" and family == "file.modify":
        for operation in profile["input"]["operations"]:
            if operation["kind"] == "delete" and Path(operation["path"]).name == "review-marker.txt":
                return {"decision": "deny", "reason": "The fixture review marker must be retained."}

    if name == "PostToolUse" and family == "shell":
        if profile["input"]["command"] == "npm test" and profile["result"]["exit_code"] != 0:
            return {"additional_context": "Test command failed. Inspect the result before reporting completion."}

    # A missing or unrecognized profile gives this handler no portable opinion.
    return None


if __name__ == "__main__":
    result = decide(json.load(sys.stdin))
    if result is not None:
        print(json.dumps(result))
