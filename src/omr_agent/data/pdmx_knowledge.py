"""Finite adopted Paper D knowledge metadata. Querying never grants data eligibility.

No music parser or reference payload is imported/read by this catalog. Evidence
roles describe what a caller must supply, not whether that evidence is valid.
"""
from dataclasses import asdict, dataclass
from hashlib import sha256
import argparse
import json
from pathlib import Path

CATALOG_VERSION = "paper-d-adopted-knowledge-v1"
DECISION_VERSION = "paper-d-knowledge-contract-20261125"
D4_EVIDENCE = (
    "data/PDMX/paper_d_stage2_D4_coverage_20261125_v1/COVERAGE_MATRIX_ACCEPTED.json",
    "7d1801501808704becd131d60aaa6a58374a622bfbb35c182eb4b8bef8a57129",
)
PURPOSES = ("contract_inspection", "development_processing")
EVIDENCE_ROLES = frozenset((
    "source_reference", "candidate", "converter_trace", "archived_result",
    "result_sha256", "stage_snapshots",
))

@dataclass(frozen=True)
class Implementation:
    callable_ref: str
    source_path: str
    source_sha256_lf: str

@dataclass(frozen=True)
class KnowledgeSpec:
    knowledge_id: str
    family: str
    role: str
    status: str
    implementation: Implementation | None
    required_evidence_roles: tuple[str, ...]
    supported_fields: tuple[str, ...]
    mechanisms: tuple[str, ...]
    evidence_case_ids: tuple[str, ...]
    limits: str
    version: str = CATALOG_VERSION
    decision_version: str = DECISION_VERSION
    allowed_purposes: tuple[str, ...] = PURPOSES
    evidence_receipt: tuple[str, str] = D4_EVIDENCE
    # F01 is the only processor request template adopted by this consumer.
    registry_entry_ids: tuple[str, ...] = ()
    decision_note: str = ""
    field_locations: tuple[str, ...] = ()
    archived_stage_dependencies: tuple[str, ...] = ()
    processor_pipeline: tuple[tuple[str, str], ...] = ()
    input_contract: tuple[str, ...] = ()
    output_contract: tuple[str, ...] = ()
    decision_registry: tuple[str, str] = (
        "data/PDMX/paper_d_stage2_Gold_registry_20261124_v1/GOLD_RULE_SCOPE_REGISTRY.json",
        "7eec9e3d1abd0613203626b3047fa32c3de8d094eb32e03cd26077b4b22dc741",
    )
    processor_profile: str | None = None
    processor_options: tuple[tuple[str, object], ...] = ()

    def to_dict(self):
        """Return a detached serialization, never the shared catalog state."""
        return asdict(self)

_BINDINGS = json.loads(r'''{"semantic":["src/omr_agent/data/pdmx_semantic_state_audit.py","8b635ffad735284d50226249ca2ff666ea7b6f8aee20b18a42fddc7e046c993e"],"graph":["src/omr_agent/data/pdmx_notation_graph.py","b429b2bf611d40b66721f7ee7096ed355227e933921426407b5c970321373b58"],"processor":["src/omr_agent/data/pdmx_processor.py","25e6296a07c1f40869d083a3fa951c8226620c3c3211ed2121418fa17bedaf8f"],"rollback":["src/omr_agent/data/pdmx_rollback.py","1c502124264fafbd8ec932ba1ac69749567afda2eb30c0869a5dc4b531bfa139"]}''')
_ROWS = json.loads(r'''[["D.STAFF01","staff_voice","checker","adopted","semantic","compare_semantic_state",["source_reference","candidate","converter_trace"],["rest_intervals","clef_signature"],["KA01"],["test_nonidentity_voice_map_preserves_staff_without_guessing","test_missing_observed_staff_mapping_is_unknown"],"Actual identity maps required; missing/conflicting maps remain NA. No heuristic voice merge."],["D.STATE01","active_state","checker","adopted","semantic","compare_semantic_state",["source_reference","candidate","converter_trace"],["clef_signature","clef_display","key_signature","meter_signature","transpose"],["KA02","KA03"],["test_clef_shifted_onset_is_detected_with_note_grid_unchanged","test_missing_initial_clef_remains_unknown"],"Source-bound active-state comparison; accidental-scope and source-free pitch repair not certified."],["D.RHYTHM01","exact_rhythm","checker","adopted","semantic","compare_semantic_state",["source_reference","candidate","converter_trace"],["rest_intervals"],["KA05"],["test_equivalent_rest_split_keeps_interval_and_reports_raw_change","test_rest_union_cannot_move_across_logical_voice"],"Fraction interval comparison preserves logical voice and physical staff; overlap/unknown mapping => NA."],["D.TIES01","ties_slurs","checker","adopted","graph","compare_notation_graphs",["source_reference","candidate"],["edges","fingerings","arpeggio_groups","arpeggio_attachments","layout"],["KA04"],["test_cross_measure_tie","test_orphan_slur_stop_held","test_open_slur_not_deleted"],"Numeric labels may differ; moved endpoints differ. Open/orphan edges are incomplete. Historical negatives have aggregate execution evidence."],["D.F01","spelling","editor","adopted","processor","process",["candidate"],["pitched_events","per_note_voices","rests","ties_and_notation","directions","clefs","key_meter_attributes","barlines_harmony","part_metadata"],["KA05"],["F01_integer_half_spelling","test_tuplet","test_grace","test_inline_length","test_voice_switch"],"Opt-in explicit integer half-length spelling only. Initial tuplet token excluded; grace preserved. Canonical and rollback controls inherited."],["D.S21","spelling","editor","gate_held_in_challenge","processor","process",["candidate"],["pitched_events","per_note_voices","rests","ties_and_notation","directions","clefs","key_meter_attributes","barlines_harmony","part_metadata"],["KA06"],["S21_trigger"],"Implemented proposal; fixed challenge held by preservation gate. Not established as a successful editor by this evidence."],["D.S22","spelling","editor","gate_held_in_challenge","processor","process",["candidate"],["pitched_events","per_note_voices","rests","ties_and_notation","directions","clefs","key_meter_attributes","barlines_harmony","part_metadata"],["KA06"],["S22_trigger"],"Implemented proposal; fixed challenge held by preservation gate. Not established as a successful editor by this evidence."],["D.S24","spelling","editor","gate_held_in_challenge","processor","process",["candidate"],["pitched_events","per_note_voices","rests","ties_and_notation","directions","clefs","key_meter_attributes","barlines_harmony","part_metadata"],["KA06"],["S24_trigger"],"Implemented proposal; fixed challenge held by preservation gate. Not established as a successful editor by this evidence."],["D.LAYOUT01","layout_visibility","disabled","disabled",null,null,[],[],["KA06"],[],"Legacy forced reflow/tuplet hiding/note deletion not adopted. No layout editor or source-image fidelity claim."],["D.DIRECTIONS01","directions","checker","adopted","semantic","compare_semantic_state",["source_reference","candidate","converter_trace"],["direction_semantic_events"],["KA02","KA06"],["test_clef_octave_and_direction_shift_are_separate_axes"],"Direction events compared separately from clef octave. direction_spanner_connectivity remains NA when present. No default pedal/tempo deletion."],["D.ROLLBACK01","verification_workflow","workflow","adopted","rollback","restore_run",["archived_result","result_sha256","stage_snapshots"],["C0","C1"],["KA01","KA02","KA03","KA04","KA05","KA06"],["F01_integer_half_spelling","rare5 exact_C0_restored and wrong_parent_rejected"],"Restores SHA-verified archived UTF-8 text stages; not original encoding or musical truth certification."]]''')

def _build(row):
    kid, family, role, status, binding, function, roles, fields, mechanisms, cases, limits = row
    impl = None
    if binding is not None:
        path, digest = _BINDINGS[binding]
        module = path.removeprefix("src/").removesuffix(".py").replace("/", ".")
        impl = Implementation(module + "." + function, path, digest)
    return KnowledgeSpec(
        kid, family, role, status, impl, tuple(roles), tuple(fields),
        tuple(mechanisms), tuple(cases), limits,
        registry_entry_ids=("family:" + family,) + (
            ("current:" + kid.removeprefix("D."),) if kid in
            ("D.F01", "D.S21", "D.S22", "D.S24") else ()),
        decision_note=(
            "Inherit named B3 family/operation decision seeds; current implementation "
            "uses the separately pinned successor source. Held/disabled states remain explicit."
            if kid != "D.ROLLBACK01" else
            "Inherit verification_workflow family; named 2026-11-25 B4 rollback successor "
            "permits targets C0/C1 and verifies all C0/C1/C2 archives."),
        field_locations=(
            ("fields",) if binding == "semantic" else ("features",) if binding == "graph"
            else ("spelling.readers.<reader>.fields.fields",) if kid == "D.F01"
            else ("baseline_readers.<reader>.field_signatures", "final_readers.<reader>.field_signatures")
            if binding == "processor" else ("target",) if binding == "rollback" else ()),
        archived_stage_dependencies=("C0", "C1", "C2") if binding == "rollback" else (),
        processor_pipeline=(
            (("F01", "C0_to_C1"), ("S21", "C1_to_C2"),
             ("S22", "C1_to_C2"), ("S24", "C1_to_C2")) if kid == "D.F01" else ()),
        input_contract={
            "compare_semantic_state": ("source_xml:reference", "candidate_xml:prediction", "provenance:actual_converter_trace"),
            "compare_notation_graphs": ("source:reference_xml", "candidate:prediction_xml"),
            "process": ("text:prediction_abc", "source_group:declared", "task:pinned-development-contract"),
            "restore_run": ("run_directory:archived", "output:new", "expected_result_sha256:pinned", "target:C0_or_C1"),
        }.get(function, ()),
        output_contract={
            "compare_semantic_state": ("fields", "raw_source_declarations", "raw_candidate_declarations", "all_declared_components_complete_equal", "limits"),
            "compare_notation_graphs": ("features", "source_issues", "candidate_issues", "all_edges_complete"),
            "process": ("C0", "C1", "C2", "task", "task_claim", "reader_preserved", "proposals"),
            "restore_run": ("restored_sha256", "all_archived_stages_verified"),
        }.get(function, ()),
        processor_profile="pdmx-faithful-development-v1" if kid == "D.F01" else None,
        processor_options=(("enable_spelling", True),) if kid == "D.F01" else (),
    )

CATALOG = tuple(_build(row) for row in _ROWS)
del _ROWS, _BINDINGS

def query(*, knowledge_id=None, family=None, mechanism=None, role=None):
    """Inspect metadata; absent matches return an empty tuple, never a fallback."""
    return tuple(s for s in CATALOG
                 if (knowledge_id is None or s.knowledge_id == knowledge_id)
                 and (family is None or s.family == family)
                 and (mechanism is None or mechanism in s.mechanisms)
                 and (role is None or s.role == role))

def get(knowledge_id):
    matches = query(knowledge_id=knowledge_id)
    if len(matches) != 1:
        raise KeyError(knowledge_id)
    return matches[0]

def assess_context(spec, *, purpose, evidence_roles):
    """Check declarations only. Ready means ready for caller validation."""
    if not isinstance(spec, KnowledgeSpec) or spec not in CATALOG:
        raise ValueError("Expected an exact catalog spec")
    if isinstance(evidence_roles, (str, bytes)):
        raise TypeError("Evidence roles must be a collection, not text")
    roles = frozenset(evidence_roles)
    if not roles <= EVIDENCE_ROLES:
        raise ValueError("Unknown evidence role")
    missing = tuple(r for r in spec.required_evidence_roles if r not in roles)
    purpose_allowed = purpose in spec.allowed_purposes
    enabled = spec.status == "adopted" and spec.implementation is not None
    return dict(
        knowledge_id=spec.knowledge_id, version=spec.version,
        missing_roles=missing, purpose_allowed=purpose_allowed, enabled=enabled,
        ready_for_caller_validation=enabled and purpose_allowed and not missing,
        evidence_validated=False, training_eligible=False, evaluation_eligible=False,
    )

def validate_implementation(spec, root):
    """Verify versioned source text, normalized only from CRLF to LF.

    This reads the named code file, never a music/reference asset, and does not
    import, resolve dynamically, or execute the callable.
    """
    if not isinstance(spec, KnowledgeSpec) or spec not in CATALOG:
        raise ValueError("Expected an exact catalog spec")
    if spec.implementation is None:
        raise ValueError("No adopted implementation")
    root = Path(root).resolve()
    path = (root / spec.implementation.source_path).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Implementation path escapes source checkout")
    digest = sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if digest != spec.implementation.source_sha256_lf:
        raise ValueError("Implementation version differs from knowledge contract")
    return dict(callable_ref=spec.implementation.callable_ref,
                source_path=spec.implementation.source_path,
                source_sha256_lf=digest, verified=True,
                dependency_validation="caller_required")

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("knowledge-id", "family", "mechanism", "role"):
        parser.add_argument("--" + field)
    args = parser.parse_args(argv)
    specs = query(**vars(args))
    print(json.dumps(dict(catalog_version=CATALOG_VERSION, metadata_only=True,
                          specs=[s.to_dict() for s in specs]), indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
