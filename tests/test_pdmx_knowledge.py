"""Knowledge selection must preserve role, status and version boundaries."""
from dataclasses import FrozenInstanceError, replace
import ast
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from omr_agent.data import pdmx_knowledge as knowledge

ROOT = Path(__file__).resolve().parents[1]

class KnowledgeTests(unittest.TestCase):
    def test_family_coverage_and_held_editors(self):
        self.assertEqual(len({s.family for s in knowledge.CATALOG}), 8)
        self.assertEqual(len({s.knowledge_id for s in knowledge.CATALOG}), len(knowledge.CATALOG))
        self.assertEqual(len(knowledge.query(family="spelling")), 4)
        held = knowledge.get("D.S21")
        self.assertFalse(knowledge.assess_context(held, purpose="development_processing",
                                                evidence_roles={"candidate"})["enabled"])

    def test_reference_roles_cannot_be_replaced_by_candidate(self):
        spec = knowledge.get("D.STAFF01")
        context = knowledge.assess_context(spec, purpose="development_processing",
                                          evidence_roles={"candidate"})
        self.assertEqual(context["missing_roles"], ("source_reference", "converter_trace"))
        self.assertFalse(context["ready_for_caller_validation"])

    def test_formal_use_and_unknown_roles_refused(self):
        spec = knowledge.get("D.F01")
        for purpose in ("training", "evaluation", "formal_evaluation"):
            self.assertFalse(knowledge.assess_context(spec, purpose=purpose,
                             evidence_roles={"candidate"})["ready_for_caller_validation"])
        with self.assertRaises(TypeError):
            knowledge.assess_context(spec, purpose="development_processing", evidence_roles="candidate")
        with self.assertRaises(ValueError):
            knowledge.assess_context(spec, purpose="development_processing", evidence_roles={"oracle"})
        with self.assertRaises(KeyError):
            knowledge.get("unknown")

    def test_no_mutable_catalog_or_counterfeit_spec(self):
        spec = knowledge.get("D.F01")
        with self.assertRaises(FrozenInstanceError):
            spec.status = "disabled"
        detached = spec.to_dict()
        detached["status"] = "disabled"
        self.assertEqual(knowledge.get("D.F01").status, "adopted")
        with self.assertRaises(ValueError):
            knowledge.assess_context(replace(spec, required_evidence_roles=()),
                                     purpose="training", evidence_roles=())

    def test_missing_changed_and_normalized_implementation(self):
        spec = knowledge.get("D.F01")
        expected = knowledge.validate_implementation(spec, ROOT)
        self.assertTrue(expected["verified"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(FileNotFoundError):
                knowledge.validate_implementation(spec, root)
            path = root / spec.implementation.source_path
            path.parent.mkdir(parents=True)
            original = (ROOT / spec.implementation.source_path).read_bytes().replace(b"\r\n", b"\n")
            path.write_bytes(original.replace(b"\n", b"\r\n"))
            self.assertTrue(knowledge.validate_implementation(spec, root)["verified"])
            path.write_bytes(original + b"\n# version drift\n")
            with self.assertRaises(ValueError):
                knowledge.validate_implementation(spec, root)

    def test_disabled_and_direction_limits_remain_visible(self):
        disabled = knowledge.get("D.LAYOUT01")
        self.assertIsNone(disabled.implementation)
        with self.assertRaises(ValueError):
            knowledge.validate_implementation(disabled, ROOT)
        self.assertIn("remains NA", knowledge.get("D.DIRECTIONS01").limits)
        self.assertEqual(knowledge.query(family="missing"), ())

    def test_contract_matches_actual_source_and_registry_locators(self):
        # Parse source only: do not import the music parsers or execute old batches.
        for spec in knowledge.CATALOG:
            self.assertIn("family:" + spec.family, spec.registry_entry_ids)
            if spec.implementation is None:
                continue
            tree = ast.parse((ROOT / spec.implementation.source_path).read_text(encoding="utf8"))
            name = spec.implementation.callable_ref.rsplit(".", 1)[1]
            function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
            args = {a.arg for a in function.args.args + function.args.kwonlyargs}
            for declaration in spec.input_contract:
                self.assertIn(declaration.split(":")[0], args)
        source = ast.parse((ROOT / "src/omr_agent/data/pdmx_field_compare.py").read_text(encoding="utf8"))
        fields = next(ast.literal_eval(n.value) for n in source.body if isinstance(n, ast.Assign)
                      and any(isinstance(x, ast.Name) and x.id == "FIELDS" for x in n.targets))
        self.assertEqual(knowledge.get("D.F01").supported_fields, fields)
        rollback = knowledge.get("D.ROLLBACK01")
        self.assertEqual(rollback.supported_fields, ("C0", "C1"))
        self.assertEqual(rollback.archived_stage_dependencies, ("C0", "C1", "C2"))
        self.assertIn("raw_source_declarations", knowledge.get("D.STATE01").output_contract)
        self.assertIn("all_declared_components_complete_equal", knowledge.get("D.STATE01").output_contract)
        processor = ast.parse((ROOT / "src/omr_agent/data/pdmx_processor.py").read_text(encoding="utf8"))
        base = next(ast.literal_eval(n.value) for n in processor.body if isinstance(n, ast.Assign)
                    and any(isinstance(x, ast.Name) and x.id == "FAITHFUL_COMPATIBILITY" for x in n.targets))
        self.assertEqual(tuple(x[0] for x in knowledge.get("D.F01").processor_pipeline), ("F01",) + base)

    def test_actual_consumer_builds_versioned_request_without_execution(self):
        path = ROOT / "examples/paper_d_knowledge_consumer.py"
        module_spec = importlib.util.spec_from_file_location("paper_d_knowledge_consumer", path)
        consumer = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(consumer)
        request = consumer.build_request(ROOT)
        self.assertEqual(request["knowledge_id"], "D.F01")
        self.assertEqual(request["processor_options"],
                         {"profile": "pdmx-faithful-development-v1", "enable_spelling": True})
        self.assertEqual(request["processor_pipeline"],
                         (("F01", "C0_to_C1"), ("S21", "C1_to_C2"), ("S22", "C1_to_C2"), ("S24", "C1_to_C2")))
        self.assertFalse(request["operation_executed"])
        self.assertFalse(request["context"]["evaluation_eligible"])
        self.assertFalse(request["context"]["evidence_validated"])
        json.dumps(request)

if __name__ == "__main__":
    unittest.main()
