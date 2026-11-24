# Opt-in spelling proposals for ABC letter decorations; no deletion or instrument inference.
import re
from omr_agent.abc.part_labels import protected_spans
LETTER={"H":"!fermata!","P":"!uppermordent!","M":"!lowermordent!","S":"!segno!","L":"!emphasis!","u":"!upbow!","v":"!downbow!"}
PATTERN=re.compile(r"(?:(?<![A-Za-z!])|(?<=(?<![A-Za-z!])T))([HPMSLuv])(?=(?:[.~_^=({\[T]|![^!\s]*![ \t]*)*[A-Ga-gxyzZ\[])")
def redefined_letter_symbols(text):
    return set(re.findall(r"(?m)^\s*U:\s*([HPMSLuv])\s*=",text)) | set(re.findall(r"\[U:\s*([HPMSLuv])\s*=",text))
def propose_letter_decorations(text,*,include_segno=False):
    blocked=redefined_letter_symbols(text)
    if not include_segno:blocked.add("S")
    output=[];edits=[]
    for number,line in enumerate(text.splitlines(keepends=True),1):
        if re.match(r"^\s*(?:[A-Za-z]:|%)",line):
            output.append(line);continue
        protected=protected_spans(line)
        if protected is None:
            output.append(line);continue
        protected += [m.span() for m in re.finditer(r"![^!\n]*!|\+[^+\n]*\+|\[[A-Za-z]:[^\]\n]*\]",line)]
        visible=list(line)
        for a,b in protected:visible[a:b]=" "*(b-a)
        remainder="".join(visible)
        if "!" in remainder or "+" in remainder or re.search(r"\[[A-Za-z]:",remainder):
            output.append(line);continue
        hits=[m for m in PATTERN.finditer(line) if m.group(1) not in blocked and not any(m.start()<b and m.end()>a for a,b in protected)]
        for m in hits:edits.append(dict(line=number,before=m.group(1),after=LETTER[m.group(1)]))
        for m in reversed(hits):line=line[:m.start()]+LETTER[m.group(1)]+line[m.end():]
        output.append(line)
    return "".join(output),edits
