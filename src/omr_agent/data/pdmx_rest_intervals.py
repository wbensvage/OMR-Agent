"""Rest interval diagnostics, never an equivalence acceptance or label rewrite."""
from collections import defaultdict,Counter
from fractions import Fraction
import json
def interval_union(intervals):
    pairs=sorted((Fraction(a),Fraction(b)) for a,b in intervals)
    merged=[];overlap=False
    for a,b in pairs:
        if a<0 or b<=a:raise ValueError("Invalid rest interval")
        if merged and a<=merged[-1][1]:
            overlap=overlap or a<merged[-1][1]
            merged[-1][1]=max(merged[-1][1],b)
        else:merged.append([a,b])
    return [[str(a),str(b)] for a,b in merged],overlap
def compare_rest_sequences(source,candidate):
    def group(rows):
        out=defaultdict(list)
        for r in rows:
            key=(r["part"],str(r["staff"]),str(r["voice"]),r["measure"])
            out[key].append(r)
        return out
    a,b=group(source),group(candidate);contexts=[]
    for key in sorted(set(a)|set(b),key=str):
        x,y=a.get(key,[]),b.get(key,[])
        def coverage(rows,visible=None):
            return interval_union([(r["onset"],str(Fraction(r["onset"])+Fraction(r["duration"]))) for r in rows if visible is None or r["visible"]==visible])
        xu,xover=coverage(x);yu,yover=coverage(y)
        xv,_=coverage(x,True);yv,_=coverage(y,True)
        xi,_=coverage(x,False);yi,_=coverage(y,False)
        def tokens(rows):
            return Counter((str(Fraction(r["onset"])),str(Fraction(r["duration"])),r["visible"]) for r in rows)
        contexts.append(dict(context=list(key),source_count=len(x),candidate_count=len(y),exact_rest_sequence_equal=tokens(x)==tokens(y),
            all_coverage_equal=xu==yu,visible_coverage_equal=xv==yv,invisible_coverage_equal=xi==yi,
            source_union=xu,candidate_union=yu,source_overlap=xover,candidate_overlap=yover,
            source_events=x,candidate_events=y))
    return dict(contexts=contexts,all_interval_coverage_equal=all(x["all_coverage_equal"] for x in contexts),
       all_visible_coverage_equal=all(x["visible_coverage_equal"] for x in contexts),
       all_invisible_coverage_equal=all(x["invisible_coverage_equal"] for x in contexts),
       all_rest_sequences_equal=all(x["exact_rest_sequence_equal"] for x in contexts),
       any_overlap=any(x["source_overlap"] or x["candidate_overlap"] for x in contexts),
       training_eligible=False,evaluation_eligible=False,
       limits=["Equal interval coverage does not certify identical rest symbols or source-PDF display",
               "Adjacent merging is diagnostic only; original events remain in the report",
               "Voice mapping must be independently supplied; no splitting/merging labels is performed"])
