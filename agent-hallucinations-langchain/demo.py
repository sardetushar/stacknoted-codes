"""Offline model transcript replay. No API key or live deployment is used."""
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import httpx
from langchain_openai import ChatOpenAI

from agent_status import Change, Observation, run_status

NOW = datetime(2026, 12, 19, 4, 0, tzinfo=timezone.utc)
CHANGE = Change("acme-test", "CHG-417", "staging", "build-42")
QUESTION = "Did build-42 reach staging? Can I close CHG-417?"
DRAFT = "Build 42 is deployed to staging. You can close the change."


def scripted_model(client):
    return ChatOpenAI(model="fixture", api_key="offline", base_url="https://fixture.invalid/v1",
                      http_client=client, use_responses_api=False, max_retries=0)


def replay(observation, *, skip_tool=False, timeout=False):
    def respond(request):
        body = json.loads(request.content)
        assert request.url.host == "fixture.invalid"
        assert body["tools"][0]["function"]["name"] == "read_deployment"
        message = {"role": "assistant", "content": DRAFT}
        finish = "stop"
        if not skip_tool and body["messages"][-1]["role"] != "tool":
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "lookup_1", "type": "function",
                "function": {"name": "read_deployment", "arguments": "{}"}}]}
            finish = "tool_calls"
        return httpx.Response(200, json={
            "id": "fixture", "object": "chat.completion", "created": 0, "model": "fixture",
            "choices": [{"index": 0, "message": message, "finish_reason": finish}]})

    def lookup(change):
        assert change == CHANGE
        if timeout:
            raise TimeoutError("synthetic controller timeout")
        return observation

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        return run_status(scripted_model(client), CHANGE, lookup, lambda: NOW, QUESTION)


def cases():
    success = Observation(CHANGE, "succeeded", NOW)
    return [
        ("confirmed", success, {}),
        ("accepted", replace(success, state="accepted"), {}),
        ("failed", replace(success, state="failed"), {}),
        ("stale", replace(success, read_at=NOW - timedelta(seconds=61)), {}),
        ("other build", replace(success, change=replace(CHANGE, build="build-41")), {}),
        ("other tenant", replace(success, change=replace(CHANGE, tenant="other")), {}),
        ("timeout", None, {"timeout": True}),
        ("skipped lookup", success, {"skip_tool": True}),
    ]


if __name__ == "__main__":
    print("Scripted model reply:", DRAFT)
    for label, observation, options in cases():
        draft, decision, reply = replay(observation, **options)
        print(f"{label:15} {decision:11} {reply}")
