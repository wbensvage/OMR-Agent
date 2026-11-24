"""Evidence for invisible timing padding only, never source/visual acceptance."""
from fractions import Fraction
def classify_padding(onset,duration,*,visible,measure_end,occupied):
    start=Fraction(onset);length=Fraction(duration);end=start+length
    if visible:return dict(status="held_visible_symbol",formal_use_cleared=False)
    if start<0 or length<=0 or end>Fraction(measure_end):
        return dict(status="held_outside_observed_measure_span",formal_use_cleared=False)
    overlaps=[]
    for a,b in occupied:
        a,b=Fraction(a),Fraction(b)
        if max(a,start)<min(b,end):overlaps.append([str(a),str(b)])
    if overlaps:
        return dict(status="held_overlap_source_voice_event",overlaps=overlaps,formal_use_cleared=False)
    return dict(status="candidate_implicit_voice_gap_padding",interval=[str(start),str(end)],
        formal_use_cleared=False,limits="Absence of source voice events supports silence only; not notation/engraving equivalence")
