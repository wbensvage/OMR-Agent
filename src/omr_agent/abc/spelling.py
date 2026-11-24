"""Opt-in spelling proposals, separate from source repairs and engraving.
Only legal integer-numerator trailing slash is made explicit (c3/ -> c3/2).
No orphan slash deletion, tuplet repair or speculative grammar correction.
"""
import re
from omr_agent.abc.part_labels import protected_spans
HALF=re.compile(r"(?:(?<![A-Za-z0-9/_])(?:(?:\^{1,2}|_{1,2}|=)?[A-Ga-g][,\x27]*|[zx])|\])(?P<n>[1-9]\d*)/(?![\d/])")
def explicit_half_lengths(text):
    out=[];edits=[]
    for number,line in enumerate(text.splitlines(keepends=True),1):
        if re.match(r"^\s*(?:[A-Za-z]:|%)",line) or "{" in line or "}" in line:
            out.append(line);continue
        protected=protected_spans(line)
        if protected is None:
            out.append(line);continue
        extra=[m.span() for m in re.finditer(r"![^!\n]*!|\+[^+\n]*\+|\[[A-Za-z]:[^\]\n]*\]",line)]
        protected+=extra
        # Incomplete decoration or inline field: hold the whole line.
        masked=list(line)
        for a,b in protected:masked[a:b]=" "*(b-a)
        visible="".join(masked)
        if "!" in visible or "+" in visible or re.search(r"\[[A-Za-z]:",visible):
            out.append(line);continue
        hits=[m for m in HALF.finditer(line) if not any(m.start()<b and m.end()>a for a,b in protected)]
        for m in hits:edits.append(dict(line=number,before=m.group(),after=m.group()+"2"))
        for m in reversed(hits):line=line[:m.end()]+"2"+line[m.end():]
        out.append(line)
    return "".join(out),edits
