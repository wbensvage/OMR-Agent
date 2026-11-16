from omr_agent.rules.repairs import filler
from omr_agent.abc import tools,musicxml
from omr_agent.eval.metrics import note_error

HEADER='X:1\n%%score {* 1 | 2 }\nM:4/4\nL:1/4\nK:C\nV:1 treble\nV:2 bass\n'


def test_peer_duration_repairs_only_invisible_rest():
    gold=HEADER+'V:1\nC4 | C4 | D4 |\nV:2\nC,4 | x4 | D,4 |\n'
    broken=gold.replace('x4','x2')
    fixed,log=filler.repair(broken)
    assert fixed==gold and log
    assert not filler.check(fixed)
    assert filler.repair(gold)==(gold,[])
    a,b=tools.abc2xml(broken),tools.abc2xml(fixed)
    assert note_error(musicxml.parse(a.output),musicxml.parse(b.output))==0
    visible=broken.replace('x2','z2')
    assert filler.repair(visible)==(visible,[])


def test_disagreeing_peers_and_tuplets_abstain():
    abc=HEADER.replace('{* 1 | 2 }','{* ( 1 3 ) | 2 }')+'V:3 treble\nV:1\nC4 | C4 | C4 |\nV:2\nC,4 | x2 | C,4 |\nV:3\nG4 | G3 | G4 |\n'
    assert filler.repair(abc)==(abc,[])
    tuplet=HEADER+'V:1\nC4 | C4 | C4 |\nV:2\nC,4 | (3x2 | C,4 |\n'
    assert filler.repair(tuplet)==(tuplet,[])
