"""Offline fixture for a Gemini GenerateContent migration."""
from copy import deepcopy
from decimal import Decimal

from google.genai import types


def preflight(location, config):
    if location not in {"global", "us"}:
        raise ValueError("Unsupported Gemini platform location")
    if config.temperature is not None or config.cached_content is not None:
        raise ValueError("Remove legacy temperature and explicit cache config")
    if config.thinking_config and config.thinking_config.thinking_budget is not None:
        raise ValueError("Replace thinking_budget with thinking_level")


def fixture_turn():
    # Synthetic bytes stand in for opaque provider-issued signatures.
    return types.Content(role="model", parts=[
        types.Part(text="Looking up stock", thought_signature=b"fixture-text"),
        types.Part(function_call=types.FunctionCall(
            id="call-1", name="lookup_stock", args={"sku": "A17"}
        ), thought_signature=b"fixture-call"),
    ])


def continue_turn(history, model_turn):
    results = []
    for part in model_turn.parts:
        call = part.function_call
        if call is None:
            continue
        if call.name != "lookup_stock" or call.args != {"sku": "A17"}:
            raise ValueError("Unexpected tool or arguments")
        results.append(types.Part(function_response=types.FunctionResponse(
            id=call.id, name=call.name, response={"available": 7}
        )))
    if not results:
        raise ValueError("No tool call")
    return [*history, deepcopy(model_turn), types.Content(role="user", parts=results)]


def verify_continuation(original, candidate):
    replay, result = candidate[-2:]
    if replay != original:
        raise ValueError("Model turn changed")
    expected = [(p.function_call.id, p.function_call.name)
                for p in original.parts if p.function_call]
    actual = [(p.function_response.id, p.function_response.name)
              for p in result.parts if p.function_response]
    if expected != actual or len(result.parts) != len(expected):
        raise ValueError("Tool result mismatch")


def estimate_usd(input_tokens, output_tokens):
    # Illustrative uncached text rates from the launch announcement.
    return (Decimal(input_tokens) * Decimal("1.50") +
            Decimal(output_tokens) * Decimal("7.50")) / 1_000_000


def main():
    config = types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_level="HIGH"),
        max_output_tokens=4096,
    )
    preflight("us", config)
    prompt = types.Content(role="user", parts=[types.Part(text="Stock for A17?")])
    turn = fixture_turn()
    continuation = continue_turn([prompt], turn)
    verify_continuation(turn, continuation)
    print("SDK content replay: PASS")
    print("Tool response:", continuation[-1].parts[0].function_response.response)
    print(f"Illustrative uncached cost: ${estimate_usd(12000, 1500):.5f}")


if __name__ == "__main__":
    main()
