"""Controlled development probes, not new independent notation ground truth."""
import re
from omr_agent.abc.part_labels import protected_spans
NOTE=re.compile(r"(?<![A-Za-z0-9/_])(?P<atom>(?:\^{1,2}|_{1,2}|=)?[A-Ga-g][,']*)(?P<n>[1-9]\d*|)(?![\d/,'])")
def half_length_probe(text):
    offset=0
    for number,line in enumerate(text.splitlines(keepends=True),1):
        if re.match(r"^\s*(?:[A-Za-z]:|%)",line) or any(c in line for c in "{}"):
            offset+=len(line);continue
        spans=protected_spans(line)
        if spans is None:
            offset+=len(line);continue
        spans += [m.span() for m in re.finditer(r"![^!\n]*!|\+[^+\n]*\+|\[[A-Za-z]:[^\]\n]*\]",line)]
        for m in NOTE.finditer(line):
            if any(m.start()<b and m.end()>a for a,b in spans):continue
            prefix=line[:m.start()]
            if prefix.count("[")!=prefix.count("]"):continue
            n=int(m.group("n") or 1);atom=m.group("atom");a,b=offset+m.start(),offset+m.end()
            def replace(value):return text[:a]+value+text[b:]
            return dict(line=number,original_token=m.group(),equivalent_token=atom+str(2*n)+"/",
                equivalent=replace(atom+str(2*n)+"/"),
                expected_explicit=replace(atom+str(2*n)+"/2"),
                duration_error=replace(atom+str(n+1)),
                expected_equivalent_fields="all compared fields equal",
                expected_error_fields="pitched_events differ")
        offset+=len(line)
    return None
