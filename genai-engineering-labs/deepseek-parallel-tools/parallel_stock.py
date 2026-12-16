"""Replay a two-call assistant turn against a fictional inventory service."""
import argparse
import asyncio
import json
from collections.abc import Awaitable, Callable

from langchain_core.messages import AIMessage, ToolCall, ToolMessage


Lookup = Callable[[str], Awaitable[int]]
STOCK = {"DOCK-7": 12, "PEN-2": 0}


def stock_request() -> AIMessage:
    return AIMessage(content="", tool_calls=[
        ToolCall(name="stock", args={"sku": "DOCK-7"}, id="call_dock"),
        ToolCall(name="stock", args={"sku": "PEN-2"}, id="call_pen"),
    ])


async def answer_call(call: ToolCall, lookup: Lookup, timeout: float) -> ToolMessage:
    args = call["args"]
    if call["name"] != "stock" or set(args) != {"sku"} or not isinstance(args["sku"], str):
        payload = {"error": "invalid_request"}
    else:
        try:
            async with asyncio.timeout(timeout):
                count = await lookup(args["sku"])
            payload = {"on_hand": count}
        except TimeoutError:
            payload = {"error": "timeout"}
        except KeyError:
            payload = {"error": "unknown_sku"}
        except OSError:
            payload = {"error": "service_unavailable"}

    return ToolMessage(
        tool_call_id=call["id"],
        content=json.dumps(payload),
        status="error" if "error" in payload else "success",
    )


async def answer_batch(turn: AIMessage, lookup: Lookup, timeout: float) -> list[ToolMessage]:
    calls = turn.tool_calls
    ids = [call["id"] for call in calls]
    if turn.invalid_tool_calls or any(not call_id for call_id in ids) or len(set(ids)) != len(ids):
        raise ValueError("Cannot pair every tool call with a unique ID")
    if len(calls) > 8:
        raise ValueError("This inventory service accepts at most eight lookups per turn")

    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(answer_call(call, lookup, timeout)) for call in calls]
    return [task.result() for task in tasks]


async def demo(stall_dock: bool) -> None:
    completed = []

    async def lookup(sku: str) -> int:
        if sku == "DOCK-7":
            if stall_dock:
                await asyncio.Event().wait()  # Simulate a service that never replies.
            await asyncio.sleep(0)  # Let the pen lookup finish first.
        count = STOCK[sku]
        completed.append(sku)
        return count

    results = await answer_batch(stock_request(), lookup, timeout=0.25)
    print("Service completed:", ", ".join(completed))
    for result in results:
        print(result.tool_call_id, result.content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout-dock", action="store_true")
    asyncio.run(demo(parser.parse_args().timeout_dock))
