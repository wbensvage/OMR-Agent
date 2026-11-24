from omr_agent.data.pdmx_near_duplicates import shingles,sketch,similarity,candidate
def events(shift=0):
    return [(1,i,60+shift+(i*i%17),1,1) for i in range(64)]
def test_concert_transposition_is_candidate_equivalent():
    assert shingles(events())==shingles(events(5))
def test_input_order_does_not_change_grouping():
    assert shingles(events())==shingles(list(reversed(events())))
def test_duration_change_changes_fingerprint():
    e=events();e[22]=(1,22,60,2,1)
    assert shingles(e)!=shingles(events())
def test_short_material_never_qualifies():
    assert not candidate({"a"},{"a"})
def test_subset_candidate_reports_containment():
    a={str(i) for i in range(50)};b={str(i) for i in range(100)}
    assert candidate(a,b) and similarity(a,b)["containment"]==1
def test_sketch_is_order_independent_and_bounded():
    assert sketch(set(map(str,range(100))),8)==sketch(set(reversed(list(map(str,range(100))))),8)
    assert len(sketch(set(map(str,range(100))),8))==8
