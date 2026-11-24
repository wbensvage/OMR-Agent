import copy,pytest
from omr_agent.data.pdmx_processor import inspect,equivalent
ABC="X:1\nM:4/4\nL:1/4\nK:C\nC D E F|\n"
@pytest.mark.parametrize("field",["per_note_voices","ties_and_notation","clefs","key_meter_attributes","barlines_harmony","part_metadata"])
def test_old_signature_alone_cannot_clear_extra_field_change(field):
    a=inspect(ABC);b=copy.deepcopy(a)
    for v in ("v238","v245"):b[v]["field_signatures"][field]["sha256"]="changed"
    assert not equivalent(a,b)
def test_equal_fields_pass():
    a=inspect(ABC)
    assert equivalent(a,copy.deepcopy(a))
def test_missing_field_inventory_cannot_grant_equivalence():
    a=inspect(ABC);b=copy.deepcopy(a)
    for v in ("v238","v245"):b[v].pop("field_signatures")
    assert not equivalent(a,b)
