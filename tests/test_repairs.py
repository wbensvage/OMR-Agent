import pytest
from omr_agent.rules.registry import repair, violations

HEADER = 'X:1\nL:1/4\nM:4/4\nK:C\nV:1 treble\nV:1\n'


@pytest.mark.parametrize('bad,good', [
    ('!courtesy!C4 |', 'C4 |'),
    ('(C4)- | C4 |', '(C4-) | C4 |'),
    ('(C4!<)!) |', '(C4)!<)! |'),
    ('C4!trill)!- | C4 |', 'C4-!trill)! | C4 |'),
])
def test_targeted_repairs(bad, good):
    result, log = repair(HEADER + bad)
    assert result == HEADER + good
    assert log
    assert not any(violations(result).values())
    assert repair(result) == (result, [])


def test_protect_text_and_comments():
    abc = HEADER + '"!courtesy! )-" C4 | % !courtesy! )-\n'
    assert repair(abc) == (abc, [])
