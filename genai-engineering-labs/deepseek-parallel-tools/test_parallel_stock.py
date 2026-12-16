import asyncio
import json
import unittest
from unittest.mock import AsyncMock

from langchain_core.messages import AIMessage, ToolCall

from parallel_stock import answer_batch, stock_request


class StockTests(unittest.IsolatedAsyncioTestCase):
    async def test_finishes_in_reverse_and_preserves_identity(self):
        pen_done = asyncio.Event()
        completed = []

        async def lookup(sku):
            if sku == "DOCK-7":
                await pen_done.wait()
            else:
                pen_done.set()
            completed.append(sku)
            return {"PEN-2": 0, "DOCK-7": 12}[sku]

        results = await answer_batch(stock_request(), lookup, 2)
        self.assertEqual(completed, ["PEN-2", "DOCK-7"])
        self.assertEqual([(r.tool_call_id, json.loads(r.content), r.status) for r in results], [
            ("call_dock", {"on_hand": 12}, "success"),
            ("call_pen", {"on_hand": 0}, "success"),
        ])

    async def test_timeout_keeps_sibling_and_cancels_lookup(self):
        cancelled = asyncio.Event()

        async def lookup(sku):
            if sku == "DOCK-7":
                try:
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()
            return 0

        dock, pen = await answer_batch(stock_request(), lookup, 0.05)
        self.assertTrue(cancelled.is_set())
        self.assertEqual((dock.tool_call_id, dock.status, json.loads(dock.content)),
                         ("call_dock", "error", {"error": "timeout"}))
        self.assertEqual((pen.tool_call_id, pen.status, json.loads(pen.content)),
                         ("call_pen", "success", {"on_hand": 0}))

    async def test_unpairable_ids_stop_before_lookup(self):
        for bad_id in ("call_dock", "", None):
            turn = stock_request()
            turn.tool_calls[1]["id"] = bad_id
            lookup = AsyncMock()
            with self.assertRaises(ValueError):
                await answer_batch(turn, lookup, 1)
            lookup.assert_not_awaited()

    async def test_invalid_parsed_call_stops_the_whole_batch(self):
        turn = stock_request()
        turn.invalid_tool_calls.append({"type": "invalid_tool_call", "id": "bad",
                                        "name": "stock", "args": "{", "error": "invalid JSON"})
        lookup = AsyncMock()
        with self.assertRaises(ValueError):
            await answer_batch(turn, lookup, 1)
        lookup.assert_not_awaited()

    async def test_unknown_tool_and_bad_arguments_are_scoped_errors(self):
        calls = [ToolCall(name=name, args=args, id=str(i)) for i, (name, args) in enumerate([
            ("reserve", {"sku": "PEN-2"}), ("stock", {}), ("stock", {"sku": 7})])]
        lookup = AsyncMock()
        results = await answer_batch(AIMessage(content="", tool_calls=calls), lookup, 1)
        self.assertEqual([r.tool_call_id for r in results], ["0", "1", "2"])
        self.assertTrue(all(json.loads(r.content) == {"error": "invalid_request"} for r in results))
        lookup.assert_not_awaited()

    async def test_service_errors_preserve_id(self):
        for failure, code in [(KeyError("missing"), "unknown_sku"), (OSError(), "service_unavailable")]:
            turn = stock_request()
            turn.tool_calls = turn.tool_calls[:1]
            result, = await answer_batch(turn, AsyncMock(side_effect=failure), 1)
            self.assertEqual((result.tool_call_id, json.loads(result.content)),
                             ("call_dock", {"error": code}))

    async def test_empty_and_oversized_turns(self):
        lookup = AsyncMock()
        self.assertEqual(await answer_batch(AIMessage(content="done"), lookup, 1), [])
        calls = [ToolCall(name="stock", args={"sku": "PEN-2"}, id=str(i)) for i in range(9)]
        with self.assertRaises(ValueError):
            await answer_batch(AIMessage(content="", tool_calls=calls), lookup, 1)
        lookup.assert_not_awaited()
