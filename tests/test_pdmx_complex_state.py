"""Synthetic complex-state challenges; no corpus, converters or PDF oracle."""
import copy
import unittest
from omr_agent.data.pdmx_semantic_state_audit import compare_semantic_state

OBSERVATIONS = []
P = {
    "reader_to_source_staff": [
        {"part": "P1", "staff": "1", "source_staff": "1"},
        {"part": "P1", "staff": "2", "source_staff": "2"}],
    "reader_to_source_voice": [
        {"part": "P1", "voice": "1", "source_voice": "1"},
        {"part": "P1", "voice": "2", "source_voice": "2"}],
}

def attributes(div=2, octave=None, initial=True):
    octv = "" if octave is None else "<clef-octave-change>" + str(octave) + "</clef-octave-change>"
    treble = "<clef number='1'><sign>G</sign><line>2</line>" + octv + "</clef>" if initial else ""
    return ("<attributes><divisions>" + str(div) + "</divisions><key><fifths>0</fifths><mode>major</mode></key>"
            "<time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>" + treble
            + "<clef number='2'><sign>F</sign><line>4</line></clef></attributes>")

def event(duration=1, staff=1, voice=1, *, rest=False):
    pitch = "<rest/>" if rest else "<pitch><step>C</step><octave>4</octave></pitch>"
    return ("<note>" + pitch + "<duration>" + str(duration) + "</duration><voice>" + str(voice)
            + "</voice><staff>" + str(staff) + "</staff></note>")

def score(body, second=""):
    return ("<score-partwise><part id='P1'><measure number='1'>" + body
            + "</measure><measure number='2'>" + second + "</measure></part></score-partwise>")

CLEF_F = "<attributes><clef number='1'><sign>F</sign><line>4</line></clef></attributes>"

class ComplexStateTests(unittest.TestCase):
    def observe(self, source, candidate, expected, provenance=None):
        if len(OBSERVATIONS) >= 32:
            raise AssertionError("Frozen XML comparison budget exhausted")
        mapping = copy.deepcopy(P if provenance is None else provenance)
        report = compare_semantic_state(source, candidate, mapping)
        OBSERVATIONS.append({"test": self.id(), "source_xml": source,
            "candidate_xml": candidate, "provenance": mapping,
            "expected_field_status": expected, "report": report})
        for field, status in expected.items():
            with self.subTest(field=field):
                actual = report["fields"][field]
                self.assertEqual(actual["status"], status)
                self.assertIs(actual["complete"], status != "NA")
                self.assertIs(actual["equal_over_complete"],
                              True if status == "EQUAL" else False if status == "DIFF" else None)
        return report

    def test_clef_octave_one_vs_two_is_a_signature_difference(self):
        a=score(attributes(octave=1)+event())
        b=score(attributes(octave=2)+event())
        self.observe(a,b,{"clef_signature":"DIFF","clef_display":"EQUAL",
                          "direction_semantic_events":"EQUAL"})

    def test_clef_octave_and_direction_shift_are_separate_axes(self):
        a=score(attributes(octave=1)+event())
        shift="<direction><direction-type><octave-shift type='down' size='8'/></direction-type><staff>1</staff></direction>"
        b=score(attributes()+shift+event())
        report=self.observe(a,b,{"clef_signature":"DIFF","direction_semantic_events":"DIFF",
                                "direction_spanner_connectivity":"NA"})
        self.assertFalse(report["all_declared_components_complete_equal"])

    def test_midmeasure_clef_same_fraction_different_divisions(self):
        a=score(attributes(2)+event(1)+CLEF_F+event(1),event(2))
        b=score(attributes(6)+event(3)+CLEF_F+event(3),event(6))
        self.observe(a,b,{"clef_signature":"EQUAL","meter_signature":"EQUAL",
                          "rest_intervals":"EQUAL"})

    def test_clef_shifted_onset_is_detected_with_note_grid_unchanged(self):
        a=score(attributes()+event()+CLEF_F+event(),event(2))
        moved="<forward><duration>1</duration></forward>"+CLEF_F+"<backup><duration>1</duration></backup>"
        b=score(attributes()+event()+moved+event(),event(2))
        self.observe(a,b,{"clef_signature":"DIFF"})

    def test_missing_initial_clef_remains_unknown(self):
        a=score(attributes(initial=False)+event()+CLEF_F+event(),event(2))
        report=self.observe(a,a,{"clef_signature":"NA"})
        self.assertGreater(report["fields"]["clef_signature"]["missing_state_count"],0)

    def test_redundant_same_clef_after_measure_boundary_is_equal(self):
        body=attributes()+event()+CLEF_F+event()
        self.observe(score(body,event(2)),score(body,CLEF_F+event(2)),
                     {"clef_signature":"EQUAL","clef_display":"EQUAL"})

    def test_equivalent_rest_split_keeps_interval_and_reports_raw_change(self):
        a=score(attributes()+event(2,rest=True))
        b=score(attributes()+event(1,rest=True)+event(1,rest=True))
        report=self.observe(a,b,{"rest_intervals":"EQUAL"})
        self.assertFalse(report["fields"]["rest_intervals"]["raw_rest_token_differences"]["equal"])

    def test_rest_union_cannot_move_across_physical_staff(self):
        a=score(attributes()+event(1,rest=True)+event(1,rest=True))
        b=score(attributes()+event(1,rest=True)+event(1,staff=2,rest=True))
        self.observe(a,b,{"rest_intervals":"DIFF"})

    def test_rest_union_cannot_move_across_logical_voice(self):
        a=score(attributes()+event(1,rest=True)+event(1,rest=True))
        b=score(attributes()+event(1,rest=True)+event(1,voice=2,rest=True))
        self.observe(a,b,{"rest_intervals":"DIFF"})

    def test_rest_overlapping_note_same_voice_across_staff_is_unknown(self):
        a=score(attributes()+event(2)+"<backup><duration>2</duration></backup>"+event(2,staff=2,rest=True))
        report=self.observe(a,a,{"rest_intervals":"NA"})
        flags=report["fields"]["rest_intervals"]["flags"]
        self.assertTrue(any(f["reason"]=="REST_OVERLAPS_NOTE_SAME_LOGICAL_VOICE" for f in flags))

    def test_nonidentity_voice_map_preserves_staff_without_guessing(self):
        mapping=copy.deepcopy(P)
        mapping["reader_to_source_voice"]=[{"part":"P1","voice":"2","source_voice":"5"}]
        a=score(attributes()+event(2,staff=2,voice=5,rest=True))
        b=score(attributes()+event(2,staff=2,voice=2,rest=True))
        self.observe(a,b,{"rest_intervals":"EQUAL"},mapping)
        moved=score(attributes()+event(2,staff=1,voice=2,rest=True))
        self.observe(a,moved,{"rest_intervals":"DIFF"},mapping)

    def test_missing_observed_staff_mapping_is_unknown(self):
        a=score(attributes()+event(2,staff=2,rest=True))
        mapping=copy.deepcopy(P)
        mapping["reader_to_source_staff"]=mapping["reader_to_source_staff"][:1]
        self.observe(a,a,{"rest_intervals":"NA","clef_signature":"NA"},mapping)

    def test_declared_transposition_octave_is_independent_of_clef(self):
        tr1="<attributes><transpose><diatonic>0</diatonic><chromatic>0</chromatic><octave-change>1</octave-change></transpose></attributes>"
        tr2=tr1.replace("change>1<","change>2<")
        self.observe(score(attributes()+tr1+event()),score(attributes()+tr2+event()),
                     {"transpose":"DIFF","clef_signature":"EQUAL"})
