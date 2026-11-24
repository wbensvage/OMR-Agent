"""Opt-in project spelling aliases, not universal notation requirements.
Unlike the historical piano formatter, never drop breath/fingering/stemless marks.
"""
import re
from omr_agent.abc.part_labels import protected_spans
ALIASES={"!accent!":"!>!","!^!":"!marcato!","!arpe!":"!arpeggio!"}
def propose_decoration_aliases(text):
    out=[];edits=[]
    for number,line in enumerate(text.splitlines(keepends=True),1):
        if re.match(r"^\s*(?:[A-Za-z]:|%)",line):
            out.append(line);continue
        spans=protected_spans(line)
        if spans is None:
            out.append(line);continue
        spans += [m.span() for m in re.finditer(r"\[[A-Za-z]:[^\]\n]*\]",line)]
        tokens=[m for m in re.finditer(r"![^!\n]*!",line) if not any(m.start()<b and m.end()>a for a,b in spans)]
        # Hold unmatched decoration delimiters; do not guess repair.
        masked=list(line)
        for a,b in spans:masked[a:b]=" "*(b-a)
        if "".join(masked).count("!")%2:
            out.append(line);continue
        changes=[m for m in tokens if m.group() in ALIASES]
        for m in changes:edits.append(dict(line=number,before=m.group(),after=ALIASES[m.group()]))
        for m in reversed(changes):line=line[:m.start()]+ALIASES[m.group()]+line[m.end():]
        out.append(line)
    return "".join(out),edits
