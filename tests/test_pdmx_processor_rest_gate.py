import pytest
from omr_agent.abc.tools import abc2xml
from omr_agent.data.pdmx_field_compare import compare
from omr_agent.data.pdmx_processor import inspect,equivalent,checked_spelling_proposal,process
ABC="X:1\n%%score (1 2)\nM:4/4\nL:1/4\nK:C\nV:1\nC4 | D4 |]\nV:2\nz4 | E4 |]\n"
@pytest.mark.parametrize("version",["v238","v245"])
def test_actual_default_blindspot_is_detected_by_explicit_rest_profile(version):
 changed=ABC.replace("z4","x4")
 a,b=abc2xml(ABC,version),abc2xml(changed,version)
 assert a.ok and b.ok
 assert compare(a.output,b.output)["all_compared_fields_equal"]
 a,b=abc2xml(ABC,version,preserve_merged_rests=True),abc2xml(changed,version,preserve_merged_rests=True)
 assert a.ok and b.ok
 assert not compare(a.output,b.output)["fields"]["rests"]["equal"]
def test_runtime_inspect_no_longer_calls_visibility_change_equivalent():
 assert not equivalent(inspect(ABC),inspect(ABC.replace("z4","x4")))
def test_real_checked_proposal_holds_secondary_rest_visibility_damage():
 def proposal(text):return text.replace("z4","x4"),[dict(before="z4",after="x4")]
 accepted,report,raw=checked_spelling_proposal(ABC,proposal,"negative_rest_visibility_control")
 assert accepted==ABC and raw!=ABC and report["status"]=="held"
 assert all(not r["fields"]["fields"]["rests"]["equal"] for r in report["readers"].values())
def test_process_receipt_exposes_strict_profile_without_changing_clean_abc():
 r=process(ABC,"instrument_unconfirmed")
 assert r["reader_profile"]["preserve_merged_rests"] is True
 assert r["C0"]==r["C1"]==r["C2"]==ABC
 assert all(v["preserve_merged_rests"] is True for v in r["baseline_readers"].values())
 assert not r["training_eligible"]
