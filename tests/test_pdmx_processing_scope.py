import pytest
from omr_agent.data.pdmx_processing_scope import build_scope,validate_executed_operations
from omr_agent.data.pdmx_processor import process,COMPATIBILITY
def test_default_scope_only_actual_compatibility_rules():
 s=build_scope("instrument_unconfirmed")
 assert {r["id"] for r in s["operations"]}==set(COMPATIBILITY)
 assert not s["lossy_task_target_included"] and not s["source_repairs_included"] and not s["engraving_adapter_included"]
def test_structural_scope_rejects_unconfirmed_instrument():
 with pytest.raises(ValueError):build_scope("instrument_unconfirmed",enable_structural=True)
def test_explicit_piano_adds_restricted_structure():
 s=build_scope("source_piano_solo_2staff",enable_structural=True)
 assert next(r for r in s["operations"] if r["id"]=="R51")["assumption"]=="single_part_two_staff_piano"
def test_flags_are_strict_boolean():
 with pytest.raises(TypeError):build_scope("piano",enable_spelling="false")
def test_combined_scope_keeps_layers_and_f03_strict_gate():
 s=build_scope("instrument_unconfirmed",enable_spelling=True,enable_decoration_aliases=True,enable_letter_decorations=True)
 assert next(r for r in s["operations"] if r["id"]=="F03")["gate"].endswith("strict_svg")
 assert not s["training_eligible"] and not s["evaluation_eligible"]
def test_real_default_processor_matches_declared_scope():
 s=build_scope("instrument_unconfirmed");r=process("X:1\nM:4/4\nL:1/4\nK:C\nC D E F|\n","instrument_unconfirmed")
 assert validate_executed_operations(s,r)
def test_undeclared_operation_and_formal_claim_rejected():
 s=build_scope("instrument_unconfirmed")
 with pytest.raises(ValueError):validate_executed_operations(s,dict(source_group="instrument_unconfirmed",rules=[dict(rule="R51")],training_eligible=False,evaluation_eligible=False))
 with pytest.raises(ValueError):validate_executed_operations(s,dict(source_group="instrument_unconfirmed",rules=[],training_eligible=True,evaluation_eligible=False))
