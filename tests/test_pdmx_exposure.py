import pytest
from omr_agent.data.pdmx_exposure import metadata_numeric_key,external_filename_key
def test_exact_id_from_metadata_path():
    assert metadata_numeric_key("./metadata/5/5740212.json")=="5740212"
@pytest.mark.parametrize("p",["../metadata/5/12.json","/metadata/12.json","C:/metadata/12.json","mxl/12.json","metadata/12a.json",None])
def test_unsafe_or_ambiguous_metadata_not_linked(p):
    assert metadata_numeric_key(p) is None
def test_external_filename_never_fuzzy_normalized():
    assert external_filename_key("0012")=="0012"
    assert external_filename_key("12.abc") is None
    assert external_filename_key(12) is None
