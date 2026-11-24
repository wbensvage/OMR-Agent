"""Explicit S7-derived invisible dyadic rest spelling proposals only."""
import re
from fractions import Fraction
from omr_agent.abc.part_labels import protected_spans
from omr_agent.abc.text import MASK
REST=re.compile(r"x[0-9/]*")
def fraction_length(s):
    if not s:return Fraction(1)
    if "/" not in s:return Fraction(int(s))
    a,b=s.split("/",1);a=int(a) if a else 1
    if not b:return Fraction(a,2)
    if set(b)=={"/"}:return Fraction(a,2**(len(b)+1))
    if "/" in b:return None
    return Fraction(a,int(b))
def dyadic(q):return q>0 and q.denominator&(q.denominator-1)==0
def ordinary(q):return dyadic(q) and q.numerator in (1,3,7,15) and Fraction(1,1024)<=q<=2
def _write_length(q):
    if q==1:return ""
    if q.denominator==1:return str(q.numerator)
    return (str(q.numerator) if q.numerator!=1 else "")+"/"+str(q.denominator)
def decompose(q,unit):
    left=q*unit;parts=[]
    if not dyadic(left) or left>64 or left<Fraction(1,1024):return None
    while left:
        value=Fraction(2)
        while value>left:value/=2
        if value<Fraction(1,1024):return None
        parts.append(value/unit);left-=value
        if len(parts)>64:return None
    return parts
def propose_hidden_rest_spelling(text):
    # Whole-file conservative exclusions avoid losing tuplet or unit state across lines.
    masked=MASK.sub(lambda m:" "*len(m.group()),text)
    blocked=[]
    if re.search(r"\(\d",masked):blocked.append("tuplet_scope_not_supported")
    if re.search(r"\[L:",text):blocked.append("inline_unit_scope_not_supported")
    if re.search(r"(?m)^\s*U:\s*x\s*=",text):blocked.append("redefined_x_symbol")
    if blocked:return text,[],dict(held_scope=blocked)
    unit=None;output=[];edits=[];held=[]
    for number,line in enumerate(text.splitlines(keepends=True),1):
        if re.match(r"^L:",line):
            try:unit=Fraction(line[2:].strip())
            except (ValueError,ZeroDivisionError):unit=None
            if unit is not None and (not dyadic(unit) or unit.numerator!=1):unit=None
        if re.match(r"^\s*(?:[A-Za-z]:|%)",line) or unit is None:
            output.append(line);continue
        spans=protected_spans(line)
        if spans is None:output.append(line);held.append(dict(line=number,reason="unclosed_quote"));continue
        spans += [m.span() for m in re.finditer(r"![^!\n]*!|\+[^+\n]*\+|\[[A-Za-z]:[^\]\n]*\]",line)]
        temp=list(line)
        for a,b in spans:temp[a:b]=" "*(b-a)
        visible="".join(temp)
        if "!" in visible or "+" in visible or re.search(r"\[[A-Za-z]:",visible) or visible.count("{")!=visible.count("}") or visible.count("[")!=visible.count("]"):
            output.append(line);held.append(dict(line=number,reason="incomplete_or_unknown_syntax"));continue
        if "@" in visible:
            output.append(line);held.append(dict(line=number,reason="unsupported_music_token",tokens=["@"]));continue
        changes=[]
        for m in REST.finditer(line):
            if any(m.start()<b and m.end()>a for a,b in spans):continue
            if m.start()>0 and (line[m.start()-1].isalnum() or line[m.start()-1] in "_/"):continue
            prefix=visible[:m.start()]
            if prefix.count("{")>prefix.count("}") or prefix.count("[")>prefix.count("]"):continue
            try:q=fraction_length(m.group()[1:])
            except (ValueError,ZeroDivisionError):q=None
            if q is None or not dyadic(q*unit) or ordinary(q*unit):continue
            parts=decompose(q,unit)
            if not parts:continue
            replacement=" ".join("x"+_write_length(p) for p in parts)
            if replacement==m.group():continue
            changes.append((m.start(),m.end(),replacement))
            edits.append(dict(line=number,start=m.start(),end=m.end(),before=m.group(),after=replacement,unit=str(unit),multiplier_before=str(q),multipliers_after=[str(p) for p in parts],exact_sum=sum(parts,Fraction(0))==q))
        for a,b,replacement in reversed(changes):line=line[:a]+replacement+line[b:]
        output.append(line)
    return "".join(output),edits,dict(held_scope=blocked,held_lines=held)
