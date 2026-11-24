"""Development task target views, not C1/C2 normalization or training approval."""
import argparse, hashlib, json
from pathlib import Path
from omr_agent.abc.task_annotations import propose_task_annotations, PROFILE
from omr_agent.abc.tools import abc2xml
from omr_agent.data.pdmx import xml_root
from omr_agent.data.pdmx_field_compare import compare
import xml.etree.ElementTree as ET

def without_fingering(xml):
    root = xml_root(xml)
    for note in root.findall(".//note"):
        for notation in list(note.findall("notations")):
            removed = False
            for technical in list(notation.findall("technical")):
                marks = list(technical.findall("fingering"))
                for mark in marks:
                    technical.remove(mark)
                if marks:
                    removed = True
                    if len(technical)==0 and not technical.attrib and not (technical.text or "").strip():
                        notation.remove(technical)
            if removed and len(notation)==0 and not notation.attrib and not (notation.text or "").strip():
                note.remove(notation)
    return ET.tostring(root, encoding="unicode")

def build_target(text, *, remove_fingerings=False):
    proposal, edits = propose_task_annotations(text, remove_fingerings=remove_fingerings)
    reports = {}
    accepted = True
    for version in ("v238","v245"):
        before, after = abc2xml(text,version), abc2xml(proposal,version)
        report = dict(before_reader_ok=before.ok, after_reader_ok=after.ok)
        if before.ok and after.ok:
            # Only the explicitly omitted XML fingering may differ.
            expected = without_fingering(before.output) if edits else before.output
            report["expected_target_fields"] = compare(expected,after.output)
            report["raw_input_fields"] = compare(before.output,after.output)
            report["expected_target_fields_equal"] = report["expected_target_fields"]["all_compared_fields_equal"]
        else:
            report["expected_target_fields_equal"] = False
        accepted = accepted and report["expected_target_fields_equal"]
        reports[version] = report
    return dict(profile=PROFILE, remove_fingerings=remove_fingerings,
                status="development_target_checked" if accepted else "held_unexpected_target_change",
                input_sha256=hashlib.sha256(text.encode()).hexdigest(),
                proposal_sha256=hashlib.sha256(proposal.encode()).hexdigest(),
                output_text=proposal if accepted else text, proposal_text=proposal,
                edits=edits, readers=reports, training_eligible=False, evaluation_eligible=False,
                limits=["Explicit lossy task target, not lossless C1/C2",
                        "No source image or independent reference certification",
                        "All numeric rehearsal text, playback parts and structural numbers remain"])

def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--remove-fingerings",action="store_true")
    args=parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose a new output directory")
    raw=args.source.read_bytes()
    result=build_target(raw.decode("utf-8-sig"),remove_fingerings=args.remove_fingerings)
    result["source_file_sha256"]=hashlib.sha256(raw).hexdigest()
    args.output.mkdir(parents=True,exist_ok=False)
    for key,name in (("output_text","target.abc"),("proposal_text","proposal.abc")):
        (args.output/name).write_text(result.pop(key),encoding="utf-8")
    result["implementation_sha256"]={str(Path(p).name):hashlib.sha256(Path(p).read_bytes()).hexdigest()
       for p in (__file__,__import__("omr_agent.abc.task_annotations",fromlist=["x"]).__file__)}
    (args.output/"result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(dict(status=result["status"],edits=len(result["edits"]),formal_use=False)))
if __name__=="__main__":main()
