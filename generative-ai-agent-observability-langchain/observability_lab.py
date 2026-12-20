"""Offline LangChain agent observability with real OpenTelemetry spans and metrics."""
import json
from time import perf_counter

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain.tools import tool
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langsmith import tracing_context
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import Status, StatusCode

POLICY = {"policy_id": "returns-v3", "return_days": 30}
ORDER = {"delivery": "delivered"}
EXPECTED = {"delivery": "delivered", "return_days": 30}
PROMPT = "Check order DEMO-17 and return policy. Private fixture sentinel."
SCENARIOS = ("normal", "recovered_timeout", "unavailable", "incorrect",
             "empty_retrieval", "missing_usage")
TOOL_NAMES = {"retrieve_policy", "lookup_order"}


class Telemetry:
    def __init__(self):
        resource = Resource.create({"service.name": "support-agent-lab"})
        self.exporter = InMemorySpanExporter()
        self.provider = TracerProvider(resource=resource, sampler=ALWAYS_ON)
        self.provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.tracer = self.provider.get_tracer("stacknoted.agent")
        self.reader = InMemoryMetricReader()
        self.meters = MeterProvider(resource=resource, metric_readers=[self.reader])
        meter = self.meters.get_meter("stacknoted.agent")
        self.requests = meter.create_counter("app.agent.requests", unit="1")
        self.duration = meter.create_histogram("app.agent.duration", unit="s")
        self.model_calls = meter.create_counter("app.agent.model.calls", unit="1")
        self.tokens = meter.create_counter("app.agent.tokens", unit="{token}")
        self.missing_usage = meter.create_counter("app.agent.usage.missing", unit="1")
        self.tools = meter.create_counter("app.agent.tool.attempts", unit="1")

    def close(self):
        self.meters.shutdown()
        self.provider.shutdown()

    def span(self, name, **kwargs):
        # Never automatically record exception messages or stack traces.
        return self.tracer.start_as_current_span(
            name, record_exception=False, set_status_on_exception=False, **kwargs
        )


def mark_error(span, kind):
    span.set_status(Status(StatusCode.ERROR))
    span.set_attribute("error.type", kind)


class Observe(AgentMiddleware):
    def __init__(self, telemetry):
        self.telemetry = telemetry

    def wrap_model_call(self, request, handler):
        t = self.telemetry
        with t.span("model.chat") as span:
            span.set_attribute("gen_ai.operation.name", "chat")
            span.set_attribute("gen_ai.request.model", "scripted-fixture")
            t.model_calls.add(1)
            try:
                response = handler(request)
            except Exception:
                mark_error(span, "model_error")
                raise
            messages = [m for m in response.result if isinstance(m, AIMessage)]
            usages = [m.usage_metadata for m in messages]
            if not usages or any(u is None for u in usages):
                span.set_attribute("app.usage.complete", False)
                t.missing_usage.add(1)
            else:
                span.set_attribute("app.usage.complete", True)
                for direction in ("input", "output"):
                    count = sum(u[f"{direction}_tokens"] for u in usages)
                    span.set_attribute(f"gen_ai.usage.{direction}_tokens", count)
                    t.tokens.add(count, {"direction": direction})
            return response

    def wrap_tool_call(self, request, handler):
        t = self.telemetry
        name = request.tool_call["name"]
        name = name if name in TOOL_NAMES else "other"
        with t.span("tool." + name) as span:
            span.set_attribute("gen_ai.tool.name", name)
            try:
                result = handler(request)
            except TimeoutError:
                mark_error(span, "timeout")
                t.tools.add(1, {"tool": name, "result": "error"})
                return ToolMessage(
                    content="Temporarily unavailable",
                    tool_call_id=request.tool_call["id"],
                    name=name, status="error",
                )
            except Exception:
                mark_error(span, "tool_error")
                t.tools.add(1, {"tool": name, "result": "error"})
                raise
            failed = isinstance(result, ToolMessage) and result.status == "error"
            if failed:
                mark_error(span, "tool_error")
            t.tools.add(1, {"tool": name, "result": "error" if failed else "ok"})
            return result


class ScriptedModel(FakeMessagesListChatModel):
    """Deterministic messages exercise the actual agent loop without a provider."""
    def bind_tools(self, tools, **kwargs):
        return self


def model_script(scenario):
    calls = [("retrieve_policy", {"topic": "returns"}),
             ("lookup_order", {"order_id": "DEMO-17"})]
    if scenario == "recovered_timeout":
        calls.append(("lookup_order", {"order_id": "DEMO-17"}))
    responses = [
        AIMessage(content="", tool_calls=[
            {"name": name, "args": args, "id": f"call-{i}", "type": "tool_call"}
        ])
        for i, (name, args) in enumerate(calls)
    ]
    reply = dict(EXPECTED)
    if scenario == "unavailable":
        reply["delivery"] = None
    if scenario == "empty_retrieval":
        reply["return_days"] = None
    if scenario == "incorrect":
        reply["return_days"] = 60
    responses.append(AIMessage(content=json.dumps(reply)))
    # Synthetic usage metadata, not tokenizer or provider measurements.
    for i, message in enumerate(responses):
        if scenario == "missing_usage" and i == len(responses) - 1:
            continue
        inp = 100 + 60 * i
        message.usage_metadata = {
            "input_tokens": inp, "output_tokens": 20, "total_tokens": inp + 20
        }
    return responses


def outcome(messages):
    """Check the independent fixture values and successful evidence messages."""
    evidence = {}
    for message in messages:
        if isinstance(message, ToolMessage) and message.status == "success":
            try:
                evidence[message.name] = json.loads(message.content)
            except (TypeError, ValueError):
                continue
    try:
        reply = json.loads(messages[-1].content)
    except (TypeError, ValueError):
        return "incorrect"
    expected = {
        "delivery": ORDER["delivery"] if evidence.get("lookup_order") == ORDER else None,
        "return_days": POLICY["return_days"] if evidence.get("retrieve_policy") == POLICY else None,
    }
    if reply != expected:
        return "incorrect"
    return "complete" if expected == EXPECTED else "degraded"


def run_agent(telemetry, scenario):
    if scenario not in SCENARIOS:
        raise ValueError("Unknown scenario")
    attempts = 0

    @tool
    def retrieve_policy(topic: str) -> str:
        """Retrieve a return policy from the local document fixture."""
        with telemetry.span("retrieval.search") as span:
            matches = topic == "returns" and scenario != "empty_retrieval"
            span.set_attribute("app.retrieval.document_count", int(matches))
            span.set_attribute("app.retrieval.index_version", "policy-v3")
            return json.dumps(POLICY if matches else {})

    @tool
    def lookup_order(order_id: str) -> str:
        """Read an order from the local order fixture."""
        nonlocal attempts
        attempts += 1
        if scenario == "unavailable" or (scenario == "recovered_timeout" and attempts == 1):
            raise TimeoutError("Private fixture sentinel: simulated service timeout")
        return json.dumps(ORDER if order_id == "DEMO-17" else {})

    agent = create_agent(
        ScriptedModel(responses=model_script(scenario)),
        tools=[retrieve_policy, lookup_order],
        middleware=[Observe(telemetry)],
    )
    started = perf_counter()
    with telemetry.span("agent.request") as root:
        root.set_attribute("app.agent.version", "support-v1")
        trace_id = root.get_span_context().trace_id
        result = "execution_error"
        try:
            # Ensure the demonstration does not export LangSmith traces.
            with tracing_context(enabled=False):
                messages = agent.invoke({"messages": [HumanMessage(content=PROMPT)]},
                                        config={"recursion_limit": 12})["messages"]
            result = outcome(messages)
        except Exception:
            mark_error(root, "agent_error")
            raise
        finally:
            root.set_attribute("app.agent.outcome", result)
            telemetry.requests.add(1, {"outcome": result})
            telemetry.duration.record(perf_counter() - started, {"outcome": result})
    return trace_id


def summarize(telemetry, trace_id):
    spans = sorted((s for s in telemetry.exporter.get_finished_spans()
                    if s.context.trace_id == trace_id), key=lambda s: s.start_time)
    root = next(s for s in spans if s.name == "agent.request")
    models = [s for s in spans if s.name == "model.chat"]
    tools = [s for s in spans if s.name.startswith("tool.")]
    retrieval = [s for s in spans if s.name == "retrieval.search"]
    return {
        "outcome": root.attributes["app.agent.outcome"],
        "model_calls": len(models),
        "tool_attempts": len(tools),
        "tool_errors": sum(s.status.status_code == StatusCode.ERROR for s in tools),
        "retrieved_docs": sum(s.attributes["app.retrieval.document_count"] for s in retrieval),
        "known_input": sum(s.attributes.get("gen_ai.usage.input_tokens", 0) for s in models),
        "known_output": sum(s.attributes.get("gen_ai.usage.output_tokens", 0) for s in models),
        "missing_usage": sum(s.attributes.get("app.usage.complete") is False for s in models),
    }


def metric_points(telemetry, name):
    data = telemetry.reader.get_metrics_data()
    return [point for rm in data.resource_metrics for sm in rm.scope_metrics
            for metric in sm.metrics if metric.name == name for point in metric.data.data_points]


def main():
    t = Telemetry()
    try:
        for scenario in SCENARIOS:
            trace_id = run_agent(t, scenario)
            print(scenario, json.dumps(summarize(t, trace_id), separators=(",", ":")))
            if scenario == "recovered_timeout":
                spans = [s for s in t.exporter.get_finished_spans() if s.context.trace_id == trace_id]
                print("  trace:", " -> ".join(
                    s.name + ("[ERROR]" if s.status.status_code == StatusCode.ERROR else "")
                    for s in sorted(spans, key=lambda s: s.start_time)
                ))
                print("  log:", json.dumps({"event": "agent.finished",
                      "trace_id": f"{trace_id:032x}",
                      "outcome": summarize(t, trace_id)["outcome"]}))
        print("request metric:", sorted((p.attributes["outcome"], p.value)
                                        for p in metric_points(t, "app.agent.requests")))
        print("tool metric:", sorted((p.attributes["tool"], p.attributes["result"], p.value)
                                     for p in metric_points(t, "app.agent.tool.attempts")))
        print("token metric:", sorted((p.attributes["direction"], p.value)
                                      for p in metric_points(t, "app.agent.tokens")))
    finally:
        t.close()


if __name__ == "__main__":
    main()
