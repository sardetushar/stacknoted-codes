import base64
import json
import unittest

import httpx
from google import genai
from google.oauth2.credentials import Credentials
from google.genai import types

from migration_lab import continue_turn, fixture_turn


class WireTests(unittest.TestCase):
    def test_native_request(self):
        captured = []

        def respond(request):
            captured.append(json.loads(request.content))
            return httpx.Response(200, json={
                "candidates": [{"content": {"role": "model", "parts": [
                    {"text": "7 available"}
                ]}, "finishReason": "STOP"}]
            })

        transport = httpx.MockTransport(respond)
        with httpx.Client(transport=transport) as http:
            with genai.Client(
                enterprise=True, project="fixture-project", location="us",
                credentials=Credentials(token="fixture-only"),
                http_options=types.HttpOptions(httpx_client=http),
            ) as client:
                prompt = types.Content(role="user", parts=[types.Part(text="Stock for A17?")])
                result = client.models.generate_content(
                    model="gemini-helium",
                    contents=continue_turn([prompt], fixture_turn()),
                    config=types.GenerateContentConfig(
                        thinking_config=types.ThinkingConfig(thinking_level="HIGH"),
                        tools=[types.Tool(function_declarations=[
                            types.FunctionDeclaration(
                                name="lookup_stock", description="Read stock quantity",
                                parameters=types.Schema(type="OBJECT", properties={
                                    "sku": types.Schema(type="STRING")
                                }, required=["sku"])
                            )
                        ])],
                    ),
                )
        self.assertEqual(result.text, "7 available")
        self.assertEqual(len(captured), 1)
        body = captured[0]
        parts = body["contents"][1]["parts"]
        self.assertEqual(base64.b64decode(parts[0]["thoughtSignature"]), b"fixture-text")
        self.assertEqual(base64.b64decode(parts[1]["thoughtSignature"]), b"fixture-call")
        self.assertEqual(body["contents"][2]["parts"][0]["functionResponse"]["id"], "call-1")
        self.assertEqual(body["generationConfig"]["thinkingConfig"]["thinking_level"], "HIGH")


if __name__ == "__main__":
    unittest.main()
