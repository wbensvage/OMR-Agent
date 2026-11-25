"""New synthetic grammar boundaries for the existing opt-in F01 operation."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from omr_agent.data import pdmx_processor as processor
from omr_agent.data.pdmx_rollback import restore_run, prepare_restore
from omr_agent.data.pdmx_notation_graph import compare_notation_graphs, notation_graph

CASES = [{"id":"tuplet","abc":"X:1\nM:4/4\nL:1/4\nK:C\nV:1\n(3C3/ D3/ E3/ F|\n","expected":"X:1\nM:4/4\nL:1/4\nK:C\nV:1\n(3C3/ D3/2 E3/2 F|\n","status":"reader_checked_development","changes":2},{"id":"grace","abc":"X:1\nM:4/4\nL:1/4\nK:C\nV:1\n{c3/} C1/ D1/ E F G|\n","expected":"X:1\nM:4/4\nL:1/4\nK:C\nV:1\n{c3/} C1/ D1/ E F G|\n","status":"unchanged","changes":0},{"id":"cross_measure_tie","abc":"X:1\nM:4/4\nL:1/4\nK:C\nV:1\nC7/ C1/-|C1/ D7/|\n","expected":"X:1\nM:4/4\nL:1/4\nK:C\nV:1\nC7/2 C1/2-|C1/2 D7/2|\n","status":"reader_checked_development","changes":4},{"id":"inline_length","abc":"X:1\nM:4/4\nL:1/4\nK:C\nV:1\nC1/ D1/ [L:1/8] E3/ F3/ G3/ A3/|\n","expected":"X:1\nM:4/4\nL:1/4\nK:C\nV:1\nC1/2 D1/2 [L:1/8] E3/2 F3/2 G3/2 A3/2|\n","status":"reader_checked_development","changes":6},{"id":"voice_switch","abc":"X:1\nM:4/4\nL:1/4\n%%score (1 2)\nK:C\nV:1\nC1/ D1/ E F G|\nV:2\nC1/ D1/ E F G|\n","expected":"X:1\nM:4/4\nL:1/4\n%%score (1 2)\nK:C\nV:1\nC1/2 D1/2 E F G|\nV:2\nC1/2 D1/2 E F G|\n","status":"reader_checked_development","changes":4}]
OBSERVATIONS = []

class RareSpellingTests(unittest.TestCase):
    def check_case(self, name):
        case=next(c for c in CASES if c["id"]==name)
        captured={}
        actual=processor.abc2xml
        def capture(text,version,*args,**kwargs):
            result=actual(text,version,*args,**kwargs)
            if result.ok:
                captured[(text,version)]=result.output
            return result
        record={"case":name,"source_kind":"self_authored_synthetic_development","expected":case}
        OBSERVATIONS.append(record)
        with patch.object(processor,"abc2xml",side_effect=capture):
            result=processor.process(case["abc"],"instrument_unconfirmed",
                profile=processor.FAITHFUL_PROFILE,enable_spelling=True)
            record["result"]=result
            self.assertEqual(result["spelling"]["status"],case["status"])
            self.assertEqual(result["C1"],case["expected"])
            self.assertEqual(result["C2"],case["expected"])
            self.assertEqual(len(result["spelling"]["edits"]),case["changes"])
            self.assertTrue(result["reader_preserved"])
            if case["changes"]:
                self.assertNotEqual(result["C0"],result["C1"])
                for version in ("v238","v245"):
                    report=result["spelling"]["readers"][version]
                    self.assertTrue(report["before_ok"] and report["after_ok"])
                    self.assertTrue(report["fields"]["all_compared_fields_equal"])
            else:
                self.assertEqual(result["C0"],result["C1"])
                self.assertFalse(any(p["rule"]=="F01" for p in result["proposals"]))
            if name=="cross_measure_tie":
                record["endpoint_graphs"]={}
                for version in ("v238","v245"):
                    graph=compare_notation_graphs(captured[(case["abc"],version)],
                                                 captured[(case["expected"],version)])
                    record["endpoint_graphs"][version]=graph
                    self.assertTrue(graph["all_edges_complete"])
                    self.assertTrue(graph["features"]["edges"]["equal"])
                    counts={}
                    for role,text in (("source",case["abc"]),("candidate",case["expected"])):
                        edges=notation_graph(captured[(text,version)])["edges"]
                        count=0
                        for key,number in edges.items():
                            edge=json.loads(key)
                            if edge[0] in ("playback_tie","notation_tie") and edge[1][1]!=edge[2][1]:
                                count+=number
                        counts[role]=count
                        self.assertGreater(count,0,"Actual cross-measure tie must exist")
                    record["endpoint_graphs"][version]["actual_cross_measure_tie_counts"]=counts
            canonical=processor.process(case["expected"],"instrument_unconfirmed",
                profile=processor.FAITHFUL_PROFILE,enable_spelling=True)
            record["canonical_result"]=canonical
            self.assertEqual(canonical["C0"],canonical["C1"])
            self.assertEqual(canonical["C1"],canonical["C2"])
            self.assertEqual(canonical["spelling"]["status"],"unchanged")
        with tempfile.TemporaryDirectory() as temporary:
            run=Path(temporary)/"run"
            run.mkdir()
            for stage in ("C0","C1","C2"):
                (run/(stage+".abc")).write_bytes(result[stage].encode("utf8"))
            receipt={k:v for k,v in result.items() if k not in ("C0","C1","C2","proposals")}
            receipt["result_schema"]="pdmx-development-result-v1"
            raw=json.dumps(receipt,sort_keys=True).encode("utf8")
            (run/"result.json").write_bytes(raw)
            pin=hashlib.sha256(raw).hexdigest()
            restored=restore_run(run,Path(temporary)/"restored.abc",expected_result_sha256=pin,target="C0")
            self.assertEqual((Path(temporary)/"restored.abc").read_bytes(),case["abc"].encode("utf8"))
            with self.assertRaises(ValueError):
                prepare_restore(run,expected_result_sha256="0"*64,target="C0")
            record.update(rollback=restored,exact_C0_restored=True,wrong_parent_rejected=True)

    def test_tuplet(self):self.check_case("tuplet")
    def test_grace(self):self.check_case("grace")
    def test_cross_measure_tie(self):self.check_case("cross_measure_tie")
    def test_inline_length(self):self.check_case("inline_length")
    def test_voice_switch(self):self.check_case("voice_switch")
