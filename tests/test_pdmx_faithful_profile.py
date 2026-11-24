"""Caller/policy tests only: synthetic ABC, mocked readers, real registry repairs."""
from __future__ import annotations

from contextlib import ExitStack
import copy
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from omr_agent.abc import tools
from omr_agent.data import pdmx_processor as processor
from omr_agent.data import pdmx_processing_scope as scope_module

ABC = ('X:1\nT: keep !courtesy!\nM:4/4\nL:1/4\nK:C\nV:1\n'
       '"literal !courtesy!" C !courtesy! D % keep !courtesy!\n'
       'w: keep !courtesy!\n[I:info !courtesy!] E F|\n')
GROUP = "instrument_unconfirmed"


def fake_readers(_text):
    return {version: {"ok": True, "signature": "synthetic-reader-stub",
                      "field_signatures": {field: {"count": 1, "sha256": "0" * 64} for field in processor.FIELDS}}
            for version in ("v238", "v245")}


class FaithfulPolicyTests(unittest.TestCase):
    def setUp(self):
        self.context = ExitStack()
        self.addCleanup(self.context.close)
        self.inspect = self.context.enter_context(patch.object(processor, "inspect", side_effect=fake_readers))
        self.guards = [
            self.context.enter_context(patch.object(processor, "abc2xml", side_effect=AssertionError("reader forbidden"))),
            self.context.enter_context(patch.object(tools, "abc2xml", side_effect=AssertionError("reader forbidden"))),
            self.context.enter_context(patch.object(tools, "abcm2ps", side_effect=AssertionError("renderer forbidden"))),
            self.context.enter_context(patch.object(subprocess, "Popen", side_effect=AssertionError("external process forbidden"))),
            self.context.enter_context(patch.object(socket.socket, "connect", side_effect=AssertionError("network forbidden"))),
        ]

    def tearDown(self):
        for guard in self.guards:
            self.assertEqual(guard.call_count, 0, "forbidden external operation was attempted")

    def test_faithful_preserves_courtesy_and_never_calls_r21_in_either_loop(self):
        real_operator = processor.apply_operator
        with patch.object(processor, "apply_operator", wraps=real_operator) as applied:
            result = processor.process(ABC, GROUP, profile=processor.FAITHFUL_PROFILE)
        self.assertEqual(result["C2"], ABC)
        calls = [call.args[1] for call in applied.call_args_list]
        self.assertEqual(calls, list(processor.FAITHFUL_COMPATIBILITY) * 2)
        self.assertNotIn("R21", calls)
        self.assertEqual(result["base_profile"], processor.FAITHFUL_PROFILE)
        self.assertEqual(result["profile"], processor.FAITHFUL_PROFILE)
        self.assertTrue(result["raw_rules_fixed_point"])

    def test_legacy_default_still_performs_real_courtesy_repair_in_both_loops(self):
        real_operator = processor.apply_operator
        with patch.object(processor, "apply_operator", wraps=real_operator) as applied:
            result = processor.process(ABC, GROUP)
        self.assertEqual(result["C2"], ABC.replace(' C !courtesy! D', ' C  D'))
        self.assertEqual(result["C2"].count("!courtesy!"), ABC.count("!courtesy!") - 1)
        self.assertEqual([c.args[1] for c in applied.call_args_list], list(processor.COMPATIBILITY) * 2)
        self.assertEqual(result["profile"], "pdmx-conservative-development-v5-rest-preserving")
        self.assertEqual(result["base_profile"], processor.PROFILE)

    def test_faithful_keeps_s21_as_a_real_repair_not_a_noop_profile(self):
        text = "X:1\nK:C\nV:1\nC)- D|\n"
        result = processor.process(text, GROUP, profile=processor.FAITHFUL_PROFILE)
        self.assertIn("C-) D|", result["C2"])
        self.assertNotIn("C)-", result["C2"])

    def test_unknown_profile_and_faithful_structure_reject_before_readers_or_fxx(self):
        with patch.object(processor, "spelling_proposal") as spelling:
            for profile, structural in (
                ("unknown", False), (None, False), ([], False),
                (processor.FAITHFUL_PROFILE, True),
            ):
                with self.subTest(profile=profile, structural=structural):
                    with self.assertRaises(ValueError):
                        processor.process(ABC, "source_piano_solo_2staff", structural,
                                          profile=profile, enable_spelling=True)
            self.inspect.assert_not_called()
            spelling.assert_not_called()

    def test_selector_and_scope_keep_legacy_structural_guard(self):
        selected = processor.select_rules(processor.PROFILE,
                                          source_group="source_piano_solo_2staff", enable_structural=True)
        self.assertEqual(selected, processor.COMPATIBILITY + ("R51",))
        with self.assertRaises(ValueError):
            processor.select_rules(processor.PROFILE, source_group=GROUP, enable_structural=True)
        with self.assertRaises(ValueError):
            scope_module.build_scope("source_piano_solo_2staff", profile=processor.FAITHFUL_PROFILE,
                                     enable_structural=True)
        with self.assertRaises(ValueError):
            scope_module.build_scope(GROUP, profile="unknown")
        self.inspect.assert_not_called()

    def test_scope_and_process_use_the_same_selected_tuple(self):
        for profile, rules in ((processor.PROFILE, processor.COMPATIBILITY),
                               (processor.FAITHFUL_PROFILE, processor.FAITHFUL_COMPATIBILITY)):
            with self.subTest(profile=profile):
                scope = scope_module.build_scope(GROUP, profile=profile)
                result = processor.process(ABC, GROUP, profile=profile)
                self.assertEqual([operation["id"] for operation in scope["operations"]], list(rules))
                self.assertEqual(scope["processor_profile"], result["base_profile"])
                self.assertTrue(scope_module.validate_executed_operations(scope, result))

    def test_scope_rejects_legacy_identity_even_with_no_rule_logs(self):
        scope = scope_module.build_scope(GROUP, profile=processor.FAITHFUL_PROFILE)
        legacy = processor.process("X:1\nK:C\nC|\n", GROUP)
        legacy["rules"] = []
        with self.assertRaises(ValueError):
            scope_module.validate_executed_operations(scope, legacy)
        legacy["profile"] = processor.FAITHFUL_PROFILE
        with self.assertRaises(ValueError):
            scope_module.validate_executed_operations(scope, legacy)

    def test_scope_rejects_undeclared_operations_and_forged_allowlist(self):
        scope = scope_module.build_scope(GROUP, profile=processor.FAITHFUL_PROFILE)
        result = processor.process(ABC, GROUP, profile=processor.FAITHFUL_PROFILE)
        undeclared = copy.deepcopy(result)
        undeclared["rules"].append({"rule": "R21", "status": "unchanged"})
        with self.assertRaises(ValueError):
            scope_module.validate_executed_operations(scope, undeclared)
        forged = copy.deepcopy(scope)
        forged["operations"].append({"id": "R21"})
        with self.assertRaises(ValueError):
            scope_module.validate_executed_operations(forged, result)
        duplicate = copy.deepcopy(scope)
        duplicate["operations"].append(duplicate["operations"][0])
        with self.assertRaises(ValueError):
            scope_module.validate_executed_operations(duplicate, result)

    def test_fxx_optins_preserve_base_identity_and_existing_suffixes(self):
        def unchanged(rule):
            return lambda text, *args: (text, {"status": "unchanged", "rule": rule}, None)
        with patch.object(processor, "spelling_proposal", side_effect=unchanged("F01")) as first, \
                patch.object(processor, "decoration_spelling_proposal", side_effect=unchanged("F02")) as second, \
                patch.object(processor, "letter_spelling_proposal", side_effect=unchanged("F03")) as third:
            for profile in (processor.PROFILE, processor.FAITHFUL_PROFILE):
                result = processor.process(ABC, GROUP, profile=profile, enable_spelling=True,
                                           enable_decoration_aliases=True, enable_letter_decorations=True)
                scope = scope_module.build_scope(GROUP, profile=profile, enable_spelling=True,
                                                 enable_decoration_aliases=True, enable_letter_decorations=True)
                self.assertEqual(result["base_profile"], profile)
                self.assertEqual(result["profile"], profile + "-F01-optin-F02-optin-F03-optin")
                self.assertEqual(scope["processor_profile"], profile)
                self.assertTrue(scope_module.validate_executed_operations(scope, result))
                changed = copy.deepcopy(result)
                changed["base_profile"] = profile + "-F01-optin"
                with self.assertRaises(ValueError):
                    scope_module.validate_executed_operations(scope, changed)
            self.assertEqual((first.call_count, second.call_count, third.call_count), (2, 2, 2))

    def test_processor_cli_transmits_profile_to_actual_process(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.abc"
            source.write_text(ABC, encoding="utf8")
            for option in ([], ["--profile", processor.FAITHFUL_PROFILE]):
                output = root / ("faithful" if option else "legacy")
                argv = ["pdmx_processor", str(source), str(output), "--source-group", GROUP, *option]
                with patch.object(sys, "argv", argv), patch.object(processor, "process", wraps=processor.process) as called:
                    processor.main()
                expected = processor.FAITHFUL_PROFILE if option else processor.PROFILE
                self.assertEqual(called.call_args.kwargs["profile"], expected)
                result = json.loads((output / "result.json").read_text(encoding="utf8"))
                self.assertEqual(result["base_profile"], expected)
                self.assertEqual("!courtesy!" in (output / "C2.abc").read_text(), True)
                self.assertEqual((output / "C2.abc").read_text().count("!courtesy!"),
                                 ABC.count("!courtesy!") - (not bool(option)))

    def test_scope_cli_transmits_profile_and_rejects_unknown_processor_cli_early(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "scope.json"
            argv = ["pdmx_processing_scope", "--source-group", GROUP, "--profile",
                    processor.FAITHFUL_PROFILE, "--output", str(output)]
            with patch.object(sys, "argv", argv), patch.object(scope_module, "build_scope", wraps=scope_module.build_scope) as called:
                scope_module.main()
            self.assertEqual(called.call_args.kwargs["profile"], processor.FAITHFUL_PROFILE)
            self.assertEqual(json.loads(output.read_text())["processor_profile"], processor.FAITHFUL_PROFILE)
            argv = ["pdmx_processor", str(Path(directory) / "absent.abc"),
                    str(Path(directory) / "unused"), "--source-group", GROUP, "--profile", "unknown"]
            with patch.object(sys, "argv", argv), self.assertRaisesRegex(ValueError, "Unknown processor profile"):
                processor.main()
            self.assertFalse((Path(directory) / "unused").exists())
            self.inspect.assert_not_called()

    def test_implementation_manifest_includes_current_scope_and_structural_dependency(self):
        manifest = processor.implementation_manifest()
        for name in ("src/omr_agent/data/pdmx_processing_scope.py",
                     "src/omr_agent/rules/repairs/filler.py"):
            self.assertIn(name, manifest)
            self.assertTrue(Path(manifest[name]["path"]).is_file())
        self.inspect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
