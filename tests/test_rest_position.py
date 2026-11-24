import hashlib,pytest
from omr_agent.abc.rest_position import reposition_rest
SVG='<svg><use x="10" y="5" href="#r4"/><use x="10" y="20" href="#Hd"/><use x="10" y="26" href="#Hd"/><path d="M1 2"/></svg>'
def run(text=SVG,**kw):
    args=dict(expected_sha256=hashlib.sha256(text.encode()).hexdigest(),x=10,old_y=5,new_y=44,chord_y=[20.,26.])
    args.update(kw)
    return reposition_rest(text,**args)
def test_only_bound_rest_y_changes():
    assert run()==SVG.replace('y="5"','y="44.00"')
def test_hash_binding():
    with pytest.raises(ValueError):run(expected_sha256="0"*64)
def test_must_be_below_chord():
    with pytest.raises(ValueError):run(new_y=25)
def test_duplicate_target_rejected():
    with pytest.raises(ValueError):run(SVG.replace("</svg>",'<use x="10" y="5" href="#r4"/></svg>'))
def test_chord_binding_required():
    with pytest.raises(ValueError):run(chord_y=[20.])
def test_invalid_unbounded_displacement():
    with pytest.raises(ValueError):run(new_y=1000)
