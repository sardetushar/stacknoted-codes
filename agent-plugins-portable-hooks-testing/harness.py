"""Offline fixture harness, not a general-purpose Agent Plugins client."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator
import yaml

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / "plugin"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


MANIFEST_SCHEMA = read_json(ROOT / "schemas" / "plugin.schema.json")
HOOKS_SCHEMA = read_json(ROOT / "schemas" / "hooks.schema.json")
MANIFEST = read_json(PLUGIN / "plugin.json")
HOOKS = read_json(PLUGIN / "hooks.json")


def validate_package():
    Draft202012Validator(MANIFEST_SCHEMA).validate(MANIFEST)
    Draft202012Validator(HOOKS_SCHEMA).validate(HOOKS)
    skill = PLUGIN / "skills" / "review-check" / "SKILL.md"
    header = yaml.safe_load(skill.read_text(encoding="utf-8-sig").split("---", 2)[1])
    # Deliberately limited to this fixture's two portable fields.
    assert set(header) == {"name", "description"}
    assert header["name"] == skill.parent.name and header["description"].strip()


def validate_event(event, direction, value):
    key = event[0].lower() + event[1:] + direction
    schema = {"$ref": "#/$defs/" + key, "$defs": HOOKS_SCHEMA["$defs"]}
    Draft202012Validator(schema).validate(value)


def invoke(event, *, validate_input=True, raw_input=None):
    name = event["hook_event_name"]
    if validate_input:
        validate_event(name, "Input", event)
    handler, = HOOKS["hooks"][name]
    assert handler == {"command": "python", "args": ["hook.py"]}
    with TemporaryDirectory() as data:
        env = {"PLUGIN_ROOT": str(PLUGIN), "PLUGIN_DATA": data, "PYTHONIOENCODING": "utf-8"}
        if "SystemRoot" in os.environ:
            env["SystemRoot"] = os.environ["SystemRoot"]
        process = subprocess.run(
            [sys.executable, *handler["args"]], cwd=PLUGIN, env=env,
            input=json.dumps(event) if raw_input is None else raw_input,
            encoding="utf-8", capture_output=True, timeout=5,
        )
    if process.returncode:
        raise RuntimeError("Hook failed")
    if not process.stdout.strip():
        return None
    result = json.loads(process.stdout)
    validate_event(name, "Output", result)
    return result


def pre_event(cwd, native_name="EditFile", kind="delete"):
    return {
        "hook_event_name": "PreToolUse", "session_id": "fixture-session",
        "cwd": str(cwd), "tool_use_id": "fixture-call-1",
        "tool_name": native_name, "tool_input": {"opaque": True},
        "tool_profile": {"name": "file.modify", "input": {
            "operations": [{"kind": kind, "path": str(cwd / "review-marker.txt")}]
        }},
    }


def post_event(cwd, exit_code=1):
    return {
        "hook_event_name": "PostToolUse", "session_id": "fixture-session",
        "cwd": str(cwd), "tool_use_id": "fixture-call-2",
        "tool_name": "RunTests", "tool_input": "native input",
        "tool_result": "native result",
        "tool_profile": {"name": "shell", "input": {"command": "npm test"},
                         "result": {"output": "synthetic result", "exit_code": exit_code}},
    }


if __name__ == "__main__":
    validate_package()
    print("Package and skill fixture: PASS")
    with TemporaryDirectory() as directory:
        cwd = Path(directory).resolve()
        for event in (pre_event(cwd, "EditFile"), pre_event(cwd, "ApplyChange"),
                      pre_event(cwd, kind="edit"), post_event(cwd), post_event(cwd, 0)):
            print(event["tool_name"], "->", invoke(event))
