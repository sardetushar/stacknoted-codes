"""Local standards-based semantic contract for the HR onboarding fixture."""
from hashlib import sha256
from pathlib import Path

from pyshacl import validate
from rdflib import BNode, Graph, Literal, Namespace, RDF
from rdflib.namespace import OWL, SKOS

HR = Namespace("https://stacknoted.com/ontology/hr/")
PREFIXES = f"PREFIX hr: <{HR}> PREFIX skos: <{SKOS}> "
FILES = ("hr_ontology.ttl", "hr_policy.ttl", "hr_shapes.ttl")


class SemanticError(ValueError):
    """A controlled semantic-contract failure."""


class SemanticCatalog:
    def __init__(self, directory=None):
        root = Path(directory) if directory is not None else Path(__file__).parent
        parts = {name: (root / name).read_text(encoding="utf-8") for name in FILES}
        # Normalize line endings, and bind all reviewed ontology, policy and shape content.
        self.fingerprint = sha256(
            "\n".join(name + "\n" + parts[name] for name in FILES).encode()
        ).hexdigest()
        self._graph = Graph()
        for name in FILES[:2]:
            self._graph.parse(data=parts[name], format="turtle")
        self._shapes = Graph().parse(data=parts[FILES[2]], format="turtle")
        self._validate(self._graph)
        self.version = self._value(HR.Model, OWL.versionInfo)
        self.policy_version = self._value(HR.Policy, HR.policyVersion)
        self._profiles = self._codes(HR.RoleProfile)
        self._statuses = self._codes(HR.HireStatus)
        self._actions = self._codes(HR.BusinessAction)
        self._codes(HR.ApprovalRole)
        self._codes(HR.Capability)
        self._codes(HR.RiskClass)

        for path in ("skos:broader", "hr:requiresPredecessor"):
            if self._graph.query(PREFIXES + f"ASK {{ ?node {path}+ ?node }}").askAnswer:
                raise SemanticError("semantic_cycle")

        self._mappings = {}
        for mapping in self._graph.subjects(RDF.type, HR.SourceMapping):
            field = self._value(mapping, HR.field)
            key = (self._value(mapping, HR.sourceSystem), field,
                   self._value(mapping, HR.sourceValue))
            target = self._graph.value(mapping, HR.mapsTo)
            if key in self._mappings:
                raise SemanticError("duplicate_source_mapping")
            expected = self._profiles if field == "profile" else self._statuses
            code = self._value(target, HR.code)
            if expected.get(code) != target:
                raise SemanticError("mapping_target_type_mismatch")
            if field == "profile" and not self._executable(target):
                raise SemanticError("mapping_to_abstract_role")
            self._mappings[key] = code

        self._required = {}
        self._approvers = {}
        self._dependencies = {}
        for code, node in self._actions.items():
            self._dependencies[code] = {
                self._value(predecessor, HR.code)
                for predecessor in self._graph.objects(node, HR.requiresPredecessor)
            }
            risk = self._value(self._graph.value(node, HR.riskClass), HR.code)
            if risk == "restricted" and not list(self._graph.objects(node, HR.requiresApprover)):
                raise SemanticError("restricted_action_missing_approval_policy")
        for code, node in self._profiles.items():
            if not self._executable(node):
                continue
            rows = self._graph.query(PREFIXES + """
                SELECT DISTINCT ?code ?sequence WHERE {
                    ?role skos:broader* ?ancestor .
                    ?ancestor hr:requiresAction ?action .
                    ?action hr:code ?code ; hr:sequence ?sequence .
                } ORDER BY ?sequence ?code
                """, initBindings={"role": node})
            actions = tuple(str(row.code) for row in rows)
            if not actions:
                raise SemanticError("empty_role_policy")
            barriers = [action for action in actions if self._barrier(action)]
            if len(barriers) != 1 or barriers[0] != actions[-1]:
                raise SemanticError("invalid_completion_barrier")
            seen = set()
            for action in actions:
                if not self._dependencies[action] <= seen:
                    raise SemanticError("invalid_default_action_order")
                seen.add(action)
            self._required[code] = actions
            approvals = self._graph.query(PREFIXES + """
                SELECT DISTINCT ?code WHERE {
                    ?role skos:broader* ?ancestor .
                    { ?ancestor hr:requiresApprover ?approver . }
                    UNION
                    { ?ancestor hr:requiresAction ?action .
                      ?action hr:requiresApprover ?approver . }
                    ?approver hr:code ?code .
                } ORDER BY ?code
                """, initBindings={"role": node})
            self._approvers[code] = frozenset(str(row.code) for row in approvals)

    def _validate(self, graph):
        conforms, _, _ = validate(graph, shacl_graph=self._shapes,
                                  inference="none", do_owl_imports=False)
        if not conforms:
            # Do not include raw employee values from a validation report in logs.
            raise SemanticError("semantic_shape_violation")

    def _value(self, node, predicate):
        values = list(self._graph.objects(node, predicate))
        if len(values) != 1 or not str(values[0]):
            raise SemanticError("semantic_cardinality_violation")
        return str(values[0])

    def _codes(self, kind):
        values = {}
        for node in self._graph.subjects(RDF.type, kind):
            code = self._value(node, HR.code)
            if code in values:
                raise SemanticError("duplicate_semantic_code")
            values[code] = node
        return values

    def _executable(self, role):
        return self._graph.value(role, HR.executable).toPython() is True

    def _barrier(self, action):
        return self._graph.value(self._actions[action], HR.completionBarrier).toPython() is True

    def profiles(self):
        return tuple(sorted(self._required))

    def actions_for(self, role):
        if role not in self._required:
            raise SemanticError("unknown_policy_or_profile")
        return self._required[role]

    def required_approvers(self, role):
        self.actions_for(role)
        return self._approvers[role]

    def predecessors(self, role, action):
        required = set(self.actions_for(role))
        if action not in required:
            raise SemanticError("action_outside_plan")
        return required - {action} if self._barrier(action) else set(self._dependencies[action])

    def normalize_hire(self, raw):
        """Resolve exact, source-scoped codes and validate canonical hire facts."""
        profile = self._mappings.get((raw["source_system"], "profile", raw["profile"]))
        status = self._mappings.get((raw["source_system"], "status", raw["status"]))
        if profile is None:
            raise SemanticError("unknown_profile_mapping")
        if status is None:
            raise SemanticError("unknown_status_mapping")
        if any(not isinstance(raw[key], str) or not raw[key]
               for key in ("tenant", "hire_id", "subject")):
            raise SemanticError("semantic_shape_violation")
        if type(raw["revision"]) is not int:
            raise SemanticError("semantic_shape_violation")
        role_node, status_node = self._profiles[profile], self._statuses[status]
        facts = Graph()
        facts += self._graph
        # Use a local blank node for validation, without publishing a subject identifier.
        hire = BNode()
        facts.add((hire, RDF.type, HR.Hire))
        for predicate, value in (
            (HR.tenant, raw["tenant"]), (HR.hireId, raw["hire_id"]),
            (HR.subjectReference, raw["subject"]), (HR.revision, raw["revision"]),
        ):
            facts.add((hire, predicate, Literal(value)))
        facts.add((hire, HR.roleProfile, role_node))
        facts.add((hire, HR.hireStatus, status_node))
        self._validate(facts)
        return {**raw, "source_profile": raw["profile"], "source_status": raw["status"],
                "profile": profile, "status": status,
                "profile_iri": str(role_node), "status_iri": str(status_node),
                "semantic_version": self.version, "semantic_fingerprint": self.fingerprint}

    def describe_role(self, role):
        actions = self.actions_for(role)
        role_node = self._profiles[role]
        return {
            "role": role,
            "label": self._value(role_node, SKOS.prefLabel),
            "definition": self._value(role_node, SKOS.definition),
            "aliases": sorted(str(alias) for alias in self._graph.objects(role_node, SKOS.altLabel)),
            "semantic_version": self.version,
            "policy_version": self.policy_version,
            "required_actions": list(actions),
            "required_approvers": sorted(self.required_approvers(role)),
            "dependencies": {a: sorted(self.predecessors(role, a)) for a in actions},
            "capabilities": {
                a: self._value(self._graph.value(self._actions[a], HR.usesCapability), HR.code)
                for a in actions
            },
            "risk_classes": {
                a: self._value(self._graph.value(self._actions[a], HR.riskClass), HR.code)
                for a in actions
            },
        }

    def metric_definition(self):
        node = HR.ReceiptCoverage
        return {str(key): self._value(node, predicate) for key, predicate in (
            ("metric", HR.code), ("definition", SKOS.definition), ("grain", HR.grain),
            ("numerator", HR.numerator), ("denominator", HR.denominator)
        )}


DEFAULT_CATALOG = SemanticCatalog()
