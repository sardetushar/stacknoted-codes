"""Run with python -m unittest -v. All examples use synthetic data."""

import unittest

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.types import Command

from claims import build_agent, compare_joins, make_graph, measure, sample_database, scripted_plan


class SimulatedChat(FakeMessagesListChatModel):
    """Exercise the structured-output adapter with predetermined tool calls."""

    def bind_tools(self, tools, **kwargs):
        schemas = [convert_to_openai_tool(tool) for tool in tools]
        return self.bind(tools=schemas, **kwargs)


def simulated_model(action):
    reply = AIMessage(
        content="",
        tool_calls=[{"name": "Decision", "args": {"action": action}, "id": "sample"}],
    )
    return SimulatedChat(responses=[reply])


class ClaimsTests(unittest.TestCase):
    def setUp(self):
        self.db = sample_database()
        self.addCleanup(self.db.close)
        self.config = {"configurable": {"thread_id": "example"}}
        self.request = {"question": "How much did we pay on December claims?"}

    def test_join_and_distinct_amount_errors(self):
        self.assertEqual(compare_joins(self.db), ((6, 3000, 500), 1000))

    def test_claim_with_no_payments_is_present(self):
        self.assertEqual(measure(self.db, "cash_paid")[1], [("C1", 1000)])
        self.assertEqual(measure(self.db, "reported_claims_paid")[1], [("C2", 0)])

    def test_one_more_document_then_one_more_payment(self):
        self.db.execute("INSERT INTO documents VALUES ('D4', 'C1')")
        self.assertEqual(measure(self.db, "cash_paid")[2], 1000)
        self.db.execute("INSERT INTO payments VALUES ('P3', 'C1', '2026-12-25', 500)")
        self.assertEqual(measure(self.db, "cash_paid")[2], 1500)

    def test_cutoffs_and_claim_without_documents(self):
        self.db.execute("INSERT INTO payments VALUES ('P3', 'C2', '2027-01-01', 800)")
        self.assertEqual(measure(self.db, "cash_paid")[2], 1000)
        self.assertEqual(measure(self.db, "reported_claims_paid")[1], [("C2", 0)])
        self.db.execute("INSERT INTO payments VALUES ('P4', 'C2', '2026-12-01', 100)")
        self.assertEqual(measure(self.db, "cash_paid")[2], 1100)
        self.assertEqual(measure(self.db, "reported_claims_paid")[1], [("C2", 100)])
        self.assertEqual(compare_joins(self.db)[1], 1000)

    def test_clarification_precedes_query(self):
        queries = []
        self.db.set_trace_callback(queries.append)
        app = build_agent(self.db, simulated_model("clarify"))
        paused = app.invoke(self.request, self.config)
        self.assertNotIn("answer", paused)
        options = paused["__interrupt__"][0].value["options"]
        self.assertEqual(set(options), {"cash_paid", "reported_claims_paid"})
        self.assertEqual(queries, [])
        result = app.invoke(Command(resume="cash_paid"), self.config)
        self.assertIn("USD 1,000", result["answer"])
        self.assertEqual(len(queries), 1)

    def test_invalid_resume_stops_before_sql(self):
        queries = []
        self.db.set_trace_callback(queries.append)
        app = make_graph(self.db, scripted_plan)
        app.invoke(self.request, self.config)
        with self.assertRaisesRegex(ValueError, "Choose a listed metric"):
            app.invoke(Command(resume="invalid"), self.config)
        self.assertEqual(queries, [])

    def test_model_routes(self):
        for action, amount in [("cash_paid", "USD 1,000"), ("reported_claims_paid", "USD 0")]:
            with self.subTest(action=action):
                app = build_agent(self.db, simulated_model(action))
                result = app.invoke(self.request, self.config)
                self.assertEqual(result["metric"], action)
                self.assertIn(amount, result["answer"])

    def test_unsupported_and_invalid_routes_stop_before_sql(self):
        queries = []
        self.db.set_trace_callback(queries.append)
        for action in ("unsupported", "invalid"):
            with self.subTest(action=action):
                app = build_agent(self.db, simulated_model(action))
                with self.assertRaises(ValueError):
                    app.invoke(self.request, self.config)
                self.assertEqual(queries, [])


if __name__ == "__main__":
    unittest.main()
