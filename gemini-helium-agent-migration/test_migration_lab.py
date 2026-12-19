import unittest

from google.genai import types
from migration_lab import continue_turn, estimate_usd, fixture_turn, preflight, verify_continuation


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.turn = fixture_turn()
        self.history = continue_turn([], self.turn)

    def test_good_replay(self):
        verify_continuation(self.turn, self.history)
        self.assertEqual(self.history[-1].parts[0].function_response.response, {"available": 7})

    def test_signature_loss(self):
        for index in (0, 1):
            with self.subTest(index=index):
                replay = continue_turn([], self.turn)
                replay[-2].parts[index].thought_signature = None
                with self.assertRaisesRegex(ValueError, "Model turn changed"):
                    verify_continuation(self.turn, replay)

    def test_wrong_tool_id(self):
        self.history[-1].parts[0].function_response.id = "other"
        with self.assertRaisesRegex(ValueError, "Tool result mismatch"):
            verify_continuation(self.turn, self.history)

    def test_wrong_arguments(self):
        self.turn.parts[1].function_call.args = {"sku": "B20"}
        with self.assertRaisesRegex(ValueError, "Unexpected tool"):
            continue_turn([], self.turn)

    def test_preflight(self):
        config = types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_level="HIGH"))
        preflight("us", config)
        with self.assertRaisesRegex(ValueError, "location"):
            preflight("eu", config)
        for legacy in (
            types.GenerateContentConfig(temperature=0.2),
            types.GenerateContentConfig(cached_content="old-cache"),
            types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=100)),
        ):
            with self.subTest(legacy=legacy), self.assertRaises(ValueError):
                preflight("global", legacy)

    def test_price(self):
        self.assertEqual(str(estimate_usd(12000, 1500)), "0.02925")


if __name__ == "__main__":
    unittest.main()
