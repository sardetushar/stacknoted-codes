import sqlite3
from contextlib import closing
import unittest
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from langgraph.checkpoint.sqlite import SqliteSaver

from onboarding_lab import BASE_ACTIONS, Hold, Store, build_graph, config, launch, resume_review
from semantic_layer import DEFAULT_CATALOG, FILES, SemanticCatalog, SemanticError


class SemanticOnboardingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.store = Store(self.path / "systems.sqlite")
        self.saver_context = SqliteSaver.from_conn_string(str(self.path / "graph.sqlite"))
        self.saver = self.saver_context.__enter__()
        self.addCleanup(self.saver_context.__exit__, None, None, None)

    def graph(self, store=None, **options):
        return build_graph(store or self.store, self.saver, **options)

    def changed_catalog(self, name, transform):
        catalog_dir = self.path / "catalog"
        catalog_dir.mkdir()
        for filename in FILES:
            copyfile(Path(__file__).with_name(filename), catalog_dir / filename)
        file = catalog_dir / name
        file.write_text(transform(file.read_text(encoding="utf-8")), encoding="utf-8")
        return SemanticCatalog(catalog_dir)

    def test_taxonomy_and_ontology_inheritance(self):
        c = DEFAULT_CATALOG
        finance = c.describe_role("finance")
        self.assertEqual(set(finance["required_actions"]), {*BASE_ACTIONS, "grant_finance_read"})
        self.assertEqual(finance["required_approvers"], ["manager", "security"])
        self.assertEqual(finance["dependencies"]["grant_finance_read"], ["grant_standard_access"])
        self.assertEqual(finance["capabilities"]["grant_finance_read"], "identity")
        self.assertEqual(finance["risk_classes"]["grant_finance_read"], "restricted")
        self.assertEqual(c.describe_role("engineering")["required_approvers"], [])

    def test_same_meaning_across_hris_sources(self):
        self.store.seed("a", "FIN-OPS", source_system="hris_a", status="READY")
        self.store.seed("b", "Finance Operations", source_system="hris_b", status="ONBOARD_APPROVED")
        graph = self.graph()
        a, b = launch(graph, "a"), launch(graph, "b")
        self.assertEqual(a["snapshot"]["profile"], "finance")
        self.assertEqual(a["snapshot"]["profile_iri"], b["snapshot"]["profile_iri"])
        self.assertEqual(a["snapshot"]["status"], b["snapshot"]["status"])
        self.assertEqual(a["actions"], b["actions"])
        self.assertEqual(a["approval_roles"], b["approval_roles"])
        self.assertEqual(a["status"], "awaiting_approval")
        self.assertEqual(b["status"], "awaiting_approval")
        self.assertNotEqual(a["plan_hash"], b["plan_hash"])
        self.assertFalse(self.store.actions("a"))
        self.assertFalse(self.store.actions("b"))

    def test_unknown_or_wrong_source_profile(self):
        self.store.seed("a", "Finance Operations", source_system="hris_a", status="READY")
        result = launch(self.graph(), "a")
        self.assertEqual(result["reason"], "unknown_profile_mapping")
        self.assertFalse(self.store.actions("a"))

    def test_unknown_status(self):
        self.store.seed("a", "FIN-OPS", source_system="hris_a", status="UNRECOGNIZED")
        result = launch(self.graph(), "a")
        self.assertEqual(result["reason"], "unknown_status_mapping")
        self.assertFalse(self.store.actions("a"))

    def test_pending_status(self):
        self.store.seed("a", "FIN-OPS", source_system="hris_a", status="DRAFT")
        result = launch(self.graph(), "a")
        self.assertEqual(result["reason"], "hire_not_approved")
        self.assertFalse(self.store.actions("a"))

    def test_shacl_invalid_hire_revision(self):
        self.store.seed("a")
        with self.store.connect() as conn:
            conn.execute("UPDATE hires SET revision=0 WHERE hire_id='a'")
        self.assertEqual(launch(self.graph(), "a")["reason"], "semantic_shape_violation")

    def test_catalog_change_invalidates_approval(self):
        self.store.seed("f", "finance")
        waiting = launch(self.graph(), "f")
        self.store.review(waiting, "mgr-fixture", "approve")
        self.store.review(waiting, "sec-fixture", "approve")
        catalog = self.changed_catalog("hr_ontology.ttl",
                                       lambda text: text.replace('"Finance employee"', '"Finance team employee"'))
        self.assertEqual(catalog.version, DEFAULT_CATALOG.version)
        self.assertNotEqual(catalog.fingerprint, DEFAULT_CATALOG.fingerprint)
        updated = Store(self.path / "systems.sqlite", catalog)
        result = resume_review(self.graph(updated), "f")
        self.assertEqual(result["reason"], "semantic_contract_changed")
        self.assertFalse(updated.actions("f"))

    def test_duplicate_source_mapping(self):
        with self.assertRaisesRegex(SemanticError, "duplicate_source_mapping"):
            self.changed_catalog("hr_policy.ttl", lambda text: text + """
[] a hr:SourceMapping ; hr:sourceSystem "hris_a" ; hr:field "profile" ;
    hr:sourceValue "FIN-OPS" ; hr:mapsTo hr:Engineering .
""")

    def test_invalid_policy_action_target(self):
        with self.assertRaisesRegex(SemanticError, "semantic_shape_violation"):
            self.changed_catalog("hr_policy.ttl", lambda text: text +
                                 "\nhr:Finance hr:requiresAction hr:UnknownAction .\n")

    def test_taxonomy_cycle(self):
        with self.assertRaisesRegex(SemanticError, "semantic_cycle"):
            self.changed_catalog("hr_ontology.ttl", lambda text: text +
                                 "\nhr:Staff skos:broader hr:Finance .\n")

    def test_restricted_action_requires_approval_policy(self):
        with self.assertRaisesRegex(SemanticError, "restricted_action_missing_approval_policy"):
            self.changed_catalog("hr_policy.ttl", lambda text: text.replace(
                "hr:FinanceRead hr:riskClass hr:Restricted ;\n    hr:requiresApprover hr:Manager, hr:Security .",
                "hr:FinanceRead hr:riskClass hr:Restricted ."
            ))

    def test_new_role_policy_inherits_action_approval(self):
        catalog = self.changed_catalog("hr_policy.ttl", lambda text: text +
                                       "\nhr:Engineering hr:requiresAction hr:FinanceRead .\n")
        self.assertEqual(catalog.required_approvers("engineering"), {"manager", "security"})
        store = Store(self.path / "alternate.sqlite", catalog)
        store.seed("a")
        result = launch(self.graph(store), "a")
        self.assertEqual(result["status"], "awaiting_approval")
        self.assertEqual(result["approval_roles"], ["manager", "security"])
        self.assertFalse(store.actions("a"))

    def test_receipt_metric_uses_service_ledger(self):
        self.store.seed("a")
        graph = self.graph(crash_after="create_identity")
        with self.assertRaisesRegex(RuntimeError, "simulated crash"):
            launch(graph, "a")
        state = graph.get_state(config("a")).values
        self.assertEqual(len(state["receipts"]), 0)
        coverage = self.store.coverage(state)
        self.assertEqual((coverage["numerator"], coverage["denominator"], coverage["ratio"]),
                         (1, 5, 0.2))
        result = self.graph().invoke(None, config("a"))
        metric = self.store.coverage(result)
        self.assertEqual((metric["numerator"], metric["denominator"], metric["ratio"]), (5, 5, 1.0))

    def test_receipt_metric_does_not_trust_plan_hash(self):
        self.store.seed("a")
        result = launch(self.graph(), "a")
        with self.assertRaisesRegex(Hold, "plan_hash_mismatch"):
            self.store.coverage(dict(result, plan_hash="forged"))

    def test_legacy_record_migration(self):
        path = self.path / "legacy.sqlite"
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.executescript("""
                CREATE TABLE hires (
                    tenant TEXT, hire_id TEXT, subject TEXT, profile TEXT,
                    revision INTEGER, status TEXT, PRIMARY KEY (tenant, hire_id)
                );
                INSERT INTO hires VALUES ('demo','old','subject-old','engineering',1,'approved');
            """)
        store = Store(path)
        got = store.snapshot("demo", "old")
        self.assertEqual(got["source_system"], "canonical")
        self.assertEqual(got["profile"], "engineering")


if __name__ == "__main__":
    unittest.main()
