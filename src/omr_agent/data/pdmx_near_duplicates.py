"""Source-to-source candidate retrieval, never gold isolation certification."""
import collections,hashlib,json
from fractions import Fraction
def shingles(events,window=8):
    """Events are (measure,onset,midi,duration,multiplicity); ignore voice/staff/ties.
    Concert transposition and enharmonic respelling are deliberately conflated.
    Grace notes must be excluded by caller. Bar transitions are explicit markers;
    rests, written articulation, repeats and tie coalescing are outside this model.
    """
    if window<2:raise ValueError("window must be >=2")
    groups=collections.defaultdict(list)
    for measure,onset,midi,duration,count in events:
        groups[(measure,Fraction(onset))].extend([(int(midi),str(Fraction(duration)))]*count)
    ordered=sorted(groups);tokens=[];previous=None
    for key in ordered:
        chord=sorted(groups[key]);bass=chord[0][0]
        gap="start" if previous is None else str(key[1]-previous[0][1]) if key[0]==previous[0][0] else "bar"
        delta=0 if previous is None else bass-previous[1]
        tokens.append((gap,delta,[(p-bass,d) for p,d in chord]))
        previous=(key,bass)
    result=set()
    for i in range(len(tokens)-window+1):
        block=list(tokens[i:i+window])
        # The first gap/delta is outside this window, hence intentionally omitted.
        block[0]=("start",0,block[0][2])
        result.add(hashlib.blake2b(json.dumps(block,separators=(",",":")).encode(),digest_size=8).hexdigest())
    return result
def sketch(values,size=64):
    return sorted(values)[:size]
def similarity(a,b):
    inter=len(a&b)
    return {"shared":inter,"jaccard":inter/len(a|b) if a or b else 0.0,
            "containment":inter/min(len(a),len(b)) if a and b else 0.0}
def candidate(a,b):
    s=similarity(a,b)
    return min(len(a),len(b))>=32 and s["shared"]>=32 and (s["jaccard"]>=.65 or s["containment"]>=.85)
