import unittest

from opentelemetry.trace import StatusCode
from observability_lab import (Telemetry, SCENARIOS, PROMPT, run_agent,
                               summarize, metric_points)


class ObservabilityTests(unittest.TestCase):
    def setUp(self):
        self.t = Telemetry()
        self.addCleanup(self.t.close)

    def run_case(self, scenario):
        trace_id = run_agent(self.t, scenario)
        spans = [s for s in self.t.exporter.get_finished_spans()
                 if s.context.trace_id == trace_id]
        return summarize(self.t, trace_id), spans

    def test_normal(self):
        result, spans = self.run_case("normal")
        self.assertEqual(result, {
            "outcome": "complete", "model_calls": 3, "tool_attempts": 2,
            "tool_errors": 0, "retrieved_docs": 1, "known_input": 480,
            "known_output": 60, "missing_usage": 0
        })
        self.assertEqual(len(spans), 7)

    def test_recovered_timeout(self):
        result, spans = self.run_case("recovered_timeout")
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["tool_errors"], 1)
        self.assertEqual(result["tool_attempts"], 3)
        self.assertEqual(result["model_calls"], 4)
        self.assertEqual(result["known_input"], 760)
        self.assertEqual(result["known_output"], 80)
        error = next(s for s in spans if s.status.status_code == StatusCode.ERROR)
        self.assertEqual(error.name, "tool.lookup_order")
        self.assertEqual(error.attributes["error.type"], "timeout")

    def test_degraded(self):
        result, _ = self.run_case("unavailable")
        self.assertEqual(result["outcome"], "degraded")
        self.assertEqual(result["tool_errors"], 1)

    def test_incorrect_without_errors(self):
        result, spans = self.run_case("incorrect")
        self.assertEqual(result["outcome"], "incorrect")
        self.assertFalse(any(s.status.status_code == StatusCode.ERROR for s in spans))

    def test_empty_retrieval(self):
        result, _ = self.run_case("empty_retrieval")
        self.assertEqual(result["outcome"], "degraded")
        self.assertEqual(result["retrieved_docs"], 0)
        self.assertEqual(result["tool_errors"], 0)

    def test_missing_usage(self):
        result, spans = self.run_case("missing_usage")
        self.assertEqual(result["missing_usage"], 1)
        self.assertEqual(result["known_input"], 260)
        self.assertEqual(result["known_output"], 40)
        missed = next(s for s in spans if s.attributes.get("app.usage.complete") is False)
        self.assertNotIn("gen_ai.usage.input_tokens", missed.attributes)

    def test_span_parentage_and_isolation(self):
        ids = [run_agent(self.t, s) for s in ("normal", "recovered_timeout")]
        self.assertNotEqual(*ids)
        all_spans = self.t.exporter.get_finished_spans()
        self.assertEqual({s.context.trace_id for s in all_spans}, set(ids))
        for trace_id in ids:
            spans = [s for s in all_spans if s.context.trace_id == trace_id]
            root = next(s for s in spans if s.name == "agent.request")
            by_id = {s.context.span_id: s for s in spans}
            self.assertIsNone(root.parent)
            for s in spans:
                if s is root:
                    continue
                parent = by_id[s.parent.span_id]
                self.assertEqual(parent.name, "tool.retrieve_policy" if
                                 s.name == "retrieval.search" else "agent.request")
                self.assertLessEqual(parent.start_time, s.start_time)
                self.assertLessEqual(s.end_time, parent.end_time)

    def test_no_sensitive_payload(self):
        _, spans = self.run_case("recovered_timeout")
        exported = "".join(s.to_json() for s in spans)
        for secret in (PROMPT, "DEMO-17", "Private fixture sentinel",
                       "Temporarily unavailable", '"return_days"'):
            self.assertNotIn(secret, exported)
        self.assertTrue(all(not s.events for s in spans))

    def test_metrics_reconcile(self):
        results = [summarize(self.t, run_agent(self.t, s)) for s in SCENARIOS]
        for metric, field in (("app.agent.model.calls", "model_calls"),
                              ("app.agent.tool.attempts", "tool_attempts"),
                              ("app.agent.usage.missing", "missing_usage")):
            self.assertEqual(sum(p.value for p in metric_points(self.t, metric)),
                             sum(r[field] for r in results))
        points = metric_points(self.t, "app.agent.tokens")
        self.assertEqual({p.attributes["direction"]: p.value for p in points},
                         {d: sum(r["known_" + d] for r in results) for d in ("input", "output")})
        reqs = metric_points(self.t, "app.agent.requests")
        self.assertEqual({p.attributes["outcome"]: p.value for p in reqs},
                         {"complete": 3, "degraded": 2, "incorrect": 1})
        self.assertEqual(sum(p.count for p in metric_points(self.t, "app.agent.duration")), 6)
        self.assertTrue(all("trace_id" not in p.attributes for p in reqs))

    def test_invalid_scenario(self):
        with self.assertRaises(ValueError):
            run_agent(self.t, "unknown")
        self.assertFalse(self.t.exporter.get_finished_spans())


if __name__ == "__main__":
    unittest.main()
