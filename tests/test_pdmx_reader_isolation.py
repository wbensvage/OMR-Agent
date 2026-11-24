
import pytest
from omr_agent.abc.tools import abc2xml
from omr_agent.data.pdmx_field_compare import compare
ABC="X:1\nM:4/4\nL:1/4\nK:C\nHC D E F|\n"
@pytest.mark.parametrize("version",["v238","v245"])
def test_user_symbol_definition_does_not_leak_to_next_file(version):
    before=abc2xml(ABC,version)
    custom=abc2xml(ABC.replace("K:C\n","U:H=!tenuto!\nK:C\n"),version)
    after=abc2xml(ABC,version)
    assert before.ok and custom.ok and after.ok
    assert not compare(before.output,custom.output)["all_compared_fields_equal"]
    assert compare(before.output,after.output)["all_compared_fields_equal"]
@pytest.mark.parametrize("version",["v238","v245"])
def test_page_directives_do_not_leak_to_next_file(version):
    before=abc2xml(ABC,version)
    changed=abc2xml(ABC.replace("K:C\n","%%pagewidth 25cm\nK:C\n"),version)
    after=abc2xml(ABC,version)
    assert before.ok and changed.ok and after.ok
    assert before.output==after.output
@pytest.mark.parametrize("version",["v238","v245"])
def test_two_user_macro_files_remain_independent(version):
    a=ABC.replace("K:C\n","U:H=!tenuto!\nK:C\n")
    b=ABC.replace("K:C\n","U:H=!fermata!\nK:C\n")
    first=abc2xml(a,version);abc2xml(b,version);last=abc2xml(a,version)
    assert first.ok and last.ok
    assert compare(first.output,last.output)["all_compared_fields_equal"]
