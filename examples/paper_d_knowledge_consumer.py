"""Minimal development consumer: inspect and pin a request, without music calls."""
import argparse
import json
from pathlib import Path
from omr_agent.data.pdmx_knowledge import get, assess_context, validate_implementation

def build_request(root):
    spec = get("D.F01")
    context = assess_context(spec, purpose="development_processing",
                             evidence_roles={"candidate"})
    if not context["ready_for_caller_validation"]:
        raise ValueError("Knowledge context unavailable")
    implementation = validate_implementation(spec, root)
    return dict(
        knowledge_id=spec.knowledge_id, knowledge_version=spec.version,
        implementation=implementation, evidence_receipt=spec.evidence_receipt,
        processor_options=dict(profile=spec.processor_profile,
                               **dict(spec.processor_options)),
        processor_pipeline=spec.processor_pipeline,
        attribution="F01 is C0-to-C1; S21/S22/S24 are separately gated C1-to-C2 operations",
        context=context,
        next_step="Caller binds candidate, source group, task and budget before processor.process",
        operation_executed=False,
    )

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    print(json.dumps(build_request(args.root), indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
