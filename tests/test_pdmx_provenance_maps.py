"""In-memory provenance/caller tests; no corpus or external music tools."""
from __future__ import annotations

import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from omr_agent.data import pdmx_semantic_state_audit as audit


def provenance():
    return {
        "reader_to_source_staff": [{"part": "Reader1", "staff": 1, "source_staff": "1"}],
        "reader_to_source_voice": [{"part": "Reader1", "voice": 2, "source_voice": 5}],
    }


def score(part="Reader1", voice="2"):
    return (
        '<score-partwise><part id="' + part + '"><measure number="1">'
        '<attributes><divisions>1</divisions><key><fifths>0</fifths></key>'
        '<time><beats>3</beats><beat-type>4</beat-type></time><staves>1</staves>'
        '<clef><sign>G</sign><line>2</line></clef></attributes>'
        '<direction><direction-type><dynamics><p/></dynamics></direction-type>'
        '<voice>' + voice + '</voice><staff>1</staff></direction>'
        '<note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration>'
        '<voice>' + voice + '</voice><staff>1</staff></note>'
        '<note><rest/><duration>2</duration><voice>' + voice + '</voice>'
        '<staff>1</staff></note></measure></part></score-partwise>'
    )


class ProvenanceMapTests(unittest.TestCase):
    def assert_invalid_before_xml(self, value):
        with patch.object(audit, "xml_root", side_effect=AssertionError("XML must not be parsed")) as parse:
            with self.assertRaises(audit.InvalidProvenanceMap):
                audit.features("not XML", provenance=value)
            report = audit.compare_semantic_state("not XML", "not XML", value)
            parse.assert_not_called()
        self.assertEqual(report["schema"], "source-bound-semantic-active-state-v1")
        self.assertEqual(report["status"], "NA")
        self.assertFalse(report["complete"])
        self.assertFalse(report["all_declared_components_complete_equal"])
        self.assertEqual(report["mapping_validation"]["status"], "INVALID")
        self.assertEqual(len(report["fields"]), len(audit.STATE_FIELDS) + 5)
        for field in report["fields"].values():
            self.assertEqual(field["status"], "NA")
            self.assertFalse(field["complete"])
            self.assertIsNone(field["equal_over_complete"])
            self.assertIsNone(field["equal"])
        self.assertFalse(report["training_eligible"])
        self.assertFalse(report["evaluation_eligible"])

    def test_invalid_top_level_and_mapping_shapes_reject_before_xml(self):
        for value in (None, [], (), "", True, 1, {}):
            with self.subTest(value=value):
                self.assert_invalid_before_xml(value)
        for field in ("reader_to_source_staff", "reader_to_source_voice"):
            for value in (None, {}, (), "", True, 1):
                with self.subTest(field=field, value=value):
                    mapping = provenance()
                    mapping[field] = value
                    self.assert_invalid_before_xml(mapping)
            mapping = provenance()
            del mapping[field]
            self.assert_invalid_before_xml(mapping)

    def test_row_objects_and_required_keys_are_explicit(self):
        for field, reader, target in (
            ("reader_to_source_staff", "staff", "source_staff"),
            ("reader_to_source_voice", "voice", "source_voice"),
        ):
            for row in (None, [], (), "", True, 1):
                with self.subTest(field=field, row=row):
                    mapping = provenance()
                    mapping[field] = [row]
                    self.assert_invalid_before_xml(mapping)
            for missing in ("part", reader, target):
                mapping = provenance()
                del mapping[field][0][missing]
                self.assert_invalid_before_xml(mapping)

    def test_duplicate_reader_keys_reject_same_conflicting_and_normalized_values(self):
        for field, reader, target in (
            ("reader_to_source_staff", "staff", "source_staff"),
            ("reader_to_source_voice", "voice", "source_voice"),
        ):
            for kind in ("same", "conflicting", "normalized"):
                with self.subTest(field=field, kind=kind):
                    mapping = provenance()
                    other = dict(mapping[field][0])
                    if kind == "conflicting":
                        other[target] = "different-source"
                    elif kind == "normalized":
                        other[reader] = str(other[reader])
                    mapping[field].append(other)
                    self.assert_invalid_before_xml(mapping)

    def test_labels_cannot_hide_none_boolean_container_or_float_as_text(self):
        bad_values = (None, True, False, [], {}, (), 1.0, b"1", "", " \t\n")
        for field, reader, target in (
            ("reader_to_source_staff", "staff", "source_staff"),
            ("reader_to_source_voice", "voice", "source_voice"),
        ):
            for key in (reader, target):
                for bad in bad_values:
                    with self.subTest(field=field, key=key, value=bad):
                        mapping = provenance()
                        mapping[field][0][key] = bad
                        self.assert_invalid_before_xml(mapping)
            for bad in (None, True, 1, {}, [], "", "  "):
                mapping = provenance()
                mapping[field][0]["part"] = bad
                self.assert_invalid_before_xml(mapping)

    def test_source_role_does_not_silently_discard_reader_provenance(self):
        with patch.object(audit, "xml_root", side_effect=AssertionError("XML must not be parsed")) as parse:
            for value in ({}, provenance(), [], False):
                with self.subTest(value=value):
                    with self.assertRaises(audit.InvalidProvenanceMap):
                        audit.features("not XML", source=True, provenance=value)
            for source in (1, 0, None, "source"):
                with self.assertRaises(audit.InvalidProvenanceMap):
                    audit.features("not XML", source=source, provenance=provenance())
            parse.assert_not_called()
        source = audit.features(score("SourcePart", "5"), source=True)
        self.assertEqual(source["notes"][0]["voice"], "5")

    def test_explicit_nonidentity_voice_mapping_preserves_existing_diagnostics(self):
        source = score("SourcePart", "5")
        candidate = score("Reader1", "2")
        mapping = provenance()
        self.assertEqual(audit.validated_reader_maps(mapping),
                         ({("Reader1", "1"): "1"}, {("Reader1", "2"): "5"}))
        values = audit.features(candidate, provenance=mapping)
        self.assertEqual(values["notes"][0]["voice"], "5")
        self.assertEqual(values["notes"][0]["onset"], "0")
        self.assertEqual(values["notes"][0]["duration"], "1")
        self.assertEqual(values["rests"][0]["voice"], "5")
        self.assertEqual(values["rests"][0]["onset"], "1")
        self.assertEqual(values["rests"][0]["duration"], "2")
        self.assertEqual(values["direction_events"][0][3], "5")
        report = audit.compare_semantic_state(source, candidate, mapping)
        self.assertTrue(report["all_declared_components_complete_equal"])
        self.assertTrue(all(field["status"] == "EQUAL" for field in report["fields"].values()))
        self.assertEqual(report["fields"]["rest_intervals"]["removed"], 0)
        self.assertEqual(report["fields"]["rest_intervals"]["added"], 0)

    def test_opaque_identifiers_are_not_numeric_identity_or_normalized_aliases(self):
        mapping = provenance()
        mapping["reader_to_source_voice"][0].update(voice="reader.voice/02", source_voice="lead/005:upper")
        result = audit.features(score(voice="reader.voice/02"), provenance=mapping)
        self.assertEqual(result["notes"][0]["voice"], "lead/005:upper")
        report = audit.compare_semantic_state(score("SourcePart", "lead/005:upper"),
                                             score(voice="reader.voice/02"), mapping)
        self.assertTrue(report["all_declared_components_complete_equal"])
        mapping["reader_to_source_voice"][0].update(voice="02", source_voice="005")
        staff, voice = audit.validated_reader_maps(mapping)
        self.assertIn(("Reader1", "02"), voice)
        self.assertNotIn(("Reader1", "2"), voice)
        self.assertEqual(voice[("Reader1", "02")], "005")

    def test_missing_observed_voice_stays_na_instead_of_falling_back(self):
        mapping = provenance()
        mapping["reader_to_source_voice"] = []
        values = audit.features(score(), provenance=mapping)
        self.assertEqual(values["notes"], [])
        self.assertTrue(values["flags"]["rest_intervals"])
        report = audit.compare_semantic_state(score("SourcePart", "5"), score(), mapping)
        self.assertEqual(report["fields"]["rest_intervals"]["status"], "NA")
        self.assertEqual(report["fields"]["direction_semantic_events"]["status"], "NA")
        self.assertFalse(report["all_declared_components_complete_equal"])

    def test_missing_observed_staff_and_empty_tables_remain_coverage_na(self):
        mapping = {"reader_to_source_staff": [], "reader_to_source_voice": []}
        self.assertEqual(audit.validated_reader_maps(mapping), ({}, {}))
        report = audit.compare_semantic_state(score("SourcePart", "5"), score(), mapping)
        self.assertFalse(report["all_declared_components_complete_equal"])
        self.assertEqual(report["fields"]["clef_signature"]["status"], "NA")
        self.assertEqual(report["fields"]["logical_staff_topology"]["status"], "NA")

    def test_mapping_origin_string_does_not_authorize_missing_tables(self):
        self.assert_invalid_before_xml({"mapping_origin": "actual converter authenticated"})
        mapping = provenance()
        mapping["mapping_origin"] = "untrusted metadata string"
        result = audit.compare_semantic_state(score("SourcePart", "5"), score(), mapping)
        self.assertTrue(result["all_declared_components_complete_equal"])
        self.assertFalse(result["training_eligible"])
        self.assertFalse(result["evaluation_eligible"])
        self.assertIn("caller SHA/source bindings", result["limits"][0])

    def test_no_extra_bijection_or_observed_coverage_assumptions(self):
        mapping = provenance()
        mapping["reader_to_source_staff"].append({"part": "Unobserved", "staff": 7, "source_staff": 1})
        mapping["reader_to_source_voice"].append({"part": "Reader1", "voice": 3, "source_voice": 5})
        staff, voice = audit.validated_reader_maps(mapping)
        self.assertEqual(staff[("Unobserved", "7")], "1")
        self.assertEqual(voice[("Reader1", "2")], voice[("Reader1", "3")])
        self.assertTrue(audit.compare_semantic_state(score("SourcePart", "5"), score(), mapping)
                        ["all_declared_components_complete_equal"])

    def test_xml_and_programming_exceptions_are_not_swallowed_as_mapping_na(self):
        with self.assertRaises(ET.ParseError):
            audit.compare_semantic_state("not XML", score(), provenance())
        with patch.object(audit, "xml_root", side_effect=RuntimeError("synthetic programming failure")):
            with self.assertRaisesRegex(RuntimeError, "programming failure"):
                audit.compare_semantic_state(score("SourcePart", "5"), score(), provenance())


if __name__ == "__main__":
    unittest.main()
