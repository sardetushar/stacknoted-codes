import unittest
import json
from ag_ui.core import RunAgentInput, EventType
from ag_ui.encoder import EventEncoder
import jsonpatch
from lab import WorkOrder, run_events


def request(state, run_id="run-1"):
    return RunAgentInput(thread_id="work-order", run_id=run_id,
                         state=state, messages=[], tools=[], context=[], forwarded_props={})


class TestLab(unittest.TestCase):
    def test_success_delta_and_actual_state(self):
        order = WorkOrder()
        initial = order.snapshot()
        events = list(run_events(order, request(initial)))
        self.assertEqual([e.type for e in events],
                         [EventType.RUN_STARTED, EventType.STATE_SNAPSHOT,
                          EventType.STATE_DELTA, EventType.RUN_FINISHED])
        applied = jsonpatch.apply_patch(initial, json.loads(EventEncoder().encode(events[2]).removeprefix("data: "))["delta"])
        self.assertEqual(applied, order.snapshot())
        self.assertEqual(applied, {"revision": 8, "priority": "normal", "queue": "General"})
        encoded = EventEncoder().encode(events[2])
        self.assertEqual(json.loads(encoded.removeprefix("data: "))["type"], "STATE_DELTA")

    def test_interleaving_conflict_then_retry(self):
        order = WorkOrder()
        initial = order.snapshot()
        def human_changes():
            self.assertEqual(order.human_edit(7, "urgent")["revision"], 8)
            return True
        events = list(run_events(order, request(initial), human_changes))
        self.assertEqual([e.type for e in events], [EventType.RUN_STARTED,
            EventType.STATE_SNAPSHOT, EventType.STATE_SNAPSHOT, EventType.RUN_ERROR])
        self.assertEqual(events[-1].code, "REVISION_CONFLICT")
        self.assertEqual(order.snapshot(), {"revision": 8, "priority": "urgent", "queue": "Unassigned"})
        retry = list(run_events(order, request(order.snapshot(), "run-2")))
        self.assertEqual(retry[-1].type, EventType.RUN_FINISHED)
        self.assertEqual(order.snapshot(), {"revision": 9, "priority": "urgent", "queue": "Escalation"})

    def test_stale_request_and_timeout(self):
        order = WorkOrder()
        old = order.snapshot()
        order.human_edit(7, "urgent")
        self.assertEqual(list(run_events(order, request(old)))[-1].code, "STALE_INPUT")
        self.assertEqual(list(run_events(order, request(order.snapshot()), lambda: False))[-1].code,
                         "PAUSED_TIMEOUT")
        self.assertEqual(order.snapshot()["revision"], 8)

    def test_old_delta_cannot_apply(self):
        order = WorkOrder()
        events = list(run_events(order, request(order.snapshot())))
        stale_client = {"revision": 9, "priority": "urgent", "queue": "Unassigned"}
        with self.assertRaises(jsonpatch.JsonPatchTestFailed):
            jsonpatch.apply_patch(stale_client, json.loads(EventEncoder().encode(events[2]).removeprefix("data: "))["delta"])


if __name__ == "__main__":
    unittest.main()
