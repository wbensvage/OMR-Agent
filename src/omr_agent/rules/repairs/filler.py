"""Narrow source-free R51/S17: repair a single invisible-rest bar from peer consensus.

Never changes a visible event. Abstains on tuplets, unsupported lengths, incomplete
voice mappings, boundary bars or disagreeing peers. Both readers must preserve all
pitched events before a repair is returned. No reference answer is used.
"""
from collections import Counter
from fractions import Fraction as F
import re

from omr_agent.abc import text as T,tools,musicxml
from omr_agent.eval.metrics import note_error


def length(value):
    m=re.fullmatch(r'(\d*)(/*)(\d*)',value)
    if not m: raise ValueError(value)
    a,slashes,b=m.groups()
    return F(int(a or 1),int(b) if b else 2**len(slashes))


def spell(value):
    if value.denominator & (value.denominator-1) or value.numerator not in {1,2,3,4,6,7,8,12,14,16,24,28,32}:
        return None
    return ('' if value==1 else str(value.numerator) if value.denominator==1
            else ('' if value.numerator==1 else str(value.numerator))+'/'+('' if value.denominator==2 else str(value.denominator)))


def bars(body):
    start=0; active=False
    for token in T.tokens(body):
        active |= token.kind in ('note','rest')
        if token.kind=='bar' and active:
            yield start,token.end,body[start:token.end]
            start=token.end; active=False


def inspect(abc):
    doc=T.split(abc)
    result=tools.abc2xml(abc)
    if not result.ok or not doc.header_field('L'):
        return []
    view=musicxml.parse(result.output)
    counts=[len(list(bars(doc.body(v)))) for v in doc.voices]
    if len(doc.voices)<2 or not counts or len(set(counts))!=1 or counts[0]!=view.n_measures:
        return []
    found=[]
    segments={v:list(bars(doc.body(v))) for v in doc.voices}
    for vid in doc.voices:
        unit=F(doc.header_field('L'))*4
        for mi,(start,end,segment) in enumerate(bars(doc.body(vid)),1):
            fields=list(re.finditer(r'\[L:\s*([^\]]+)\]',segment))
            if fields:
                unit=F(fields[-1].group(1))*4
                continue
            if mi in (1,view.n_measures): continue
            clean=T.MASK.sub(' ',segment)
            # Strict single invisible rest; the rest of the bar may only be its barline.
            if not re.fullmatch(r'\s*x\d*(?:/+\d*)?\s*\|\]?\s*',clean): continue
            token=next(t for t in T.tokens(segment) if t.kind=='rest')
            own=length(token.groups['len'])*unit
            if not all(any(t.kind=='note' or (t.kind=='rest' and t.groups['rest']=='z')
                           for t in T.tokens(segments[peer][mi-1][2]))
                       for peer in doc.voices if peer!=vid):
                continue
            durations=Counter(d for (_,_,m),d in view.voice_bar_dur.items() if m==mi and d>0)
            # abc2xml often omits an all-x voice-bar entirely. In that case the
            # remaining visible peer bars already are the consensus evidence.
            if sum(durations.values())==len(doc.voices) and durations[own]:
                durations[own]-=1
            elif sum(durations.values())!=len(doc.voices)-1:
                continue
            peers=[d for d,n in durations.items() if n]
            if len(peers)!=1: continue
            desired=peers[0]
            suffix=spell(desired/unit)
            if suffix is None: continue
            found.append({'voice':vid,'measure':mi,'start':start+token.start,'end':start+token.end,
                          'before':segment[token.start:token.end],'after':'x'+suffix,
                          'expected_quarters':str(desired),'actual_quarters':str(own)})
    return found


def check(abc):
    return [r for r in inspect(abc) if r['before']!=r['after']]


def repair(abc):
    changes=check(abc)
    if not changes: return abc,[]
    doc=T.split(abc)
    for vid in doc.voices:
        body=doc.body(vid)
        for r in sorted([r for r in changes if r['voice']==vid],key=lambda r:-r['start']):
            body=body[:r['start']]+r['after']+body[r['end']:]
        doc.set_body(vid,body)
    fixed=T.serialize(doc)
    for version in ('v238','v245'):
        before,after=tools.abc2xml(abc,version),tools.abc2xml(fixed,version)
        if not before.ok or not after.ok or note_error(musicxml.parse(after.output),musicxml.parse(before.output))!=0:
            return abc,[{'abstain':'reader_semantics_changed','rule':'R51'}]
    return fixed,[{'rule':'R51',**r} for r in changes]
