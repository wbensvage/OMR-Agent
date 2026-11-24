"""Conservative bare part-label syntax proposals; disabled in default processor.
Ambiguous or incomplete quoted input is held unchanged, never partly rewritten.
"""
import re
LABEL=re.compile(r'(?<!\S)(nm|snm)=([^\s"]+)(?=\s|$)')
def protected_spans(line):
    spans=[];start=None;i=0
    while i<len(line):
        c=line[i]
        if start is not None:
            if c=="\\":
                i+=2;continue
            if c=='"':spans.append((start,i+1));start=None
        elif c=="%":
            spans.append((i,len(line)));break
        elif c=='"':start=i
        i+=1
    return None if start is not None else spans
def quote_part_labels(text):
    output=[];edits=[]
    for number,line in enumerate(text.splitlines(keepends=True),1):
        if not re.match(r"^V:\s*\S+",line):
            output.append(line);continue
        protected=protected_spans(line)
        if protected is None:
            output.append(line);continue
        changes=[]
        for m in LABEL.finditer(line):
            if any(m.start()<b and m.end()>a for a,b in protected):continue
            value=m.group(2)
            if value.startswith("'") or '"' in value or "\\" in value or "%" in value:continue
            changes.append((m.start(),m.end(),m.group(1)+'="'+value+'"'))
            edits.append(dict(line=number,field=m.group(1),literal_value=value))
        for a,b,new in reversed(changes):line=line[:a]+new+line[b:]
        output.append(line)
    return "".join(output),edits
