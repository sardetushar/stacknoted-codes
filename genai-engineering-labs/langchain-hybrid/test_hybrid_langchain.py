import unittest

from hybrid_langchain import dense, hybrid, lexical, passage_ids


class ManualRetrievalTests(unittest.TestCase):
    def test_exact_code_ignores_case(self):
        self.assertEqual(passage_ids(lexical, "e47"), ["belt"])

    def test_no_shared_terms_give_no_keyword_vote(self):
        self.assertEqual(passage_ids(lexical, "halts when warm"), [])

    def test_fusion_promotes_the_code_match(self):
        self.assertEqual(passage_ids(dense, "E47"), ["thermal", "cooling", "belt"])
        self.assertEqual(passage_ids(hybrid, "E47"), ["belt", "thermal", "cooling"])

    def test_paraphrase_keeps_dense_order(self):
        self.assertEqual(passage_ids(hybrid, "halts when warm"), ["thermal", "cooling", "belt"])

    def test_wrong_family_is_absent_from_every_stage(self):
        for query in ("E47", "halts when warm"):
            for retriever in (lexical, dense, hybrid):
                with self.subTest(query=query, retriever=type(retriever).__name__):
                    self.assertNotIn("legacy", passage_ids(retriever, query))
