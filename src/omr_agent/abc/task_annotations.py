"""Explicitly lossy task targets, separate from lossless spelling and source repair.
Not enabled by the processor. Pure numeric text/parts are deliberately not inferred.
"""
import re
from omr_agent.abc.part_labels import protected_spans
PROFILE = "task-target-optional-fingering-removal-v1"

def propose_task_annotations(text, *, remove_fingerings=False):
    if not remove_fingerings:
        return text, []
    # U macros can redefine digits, including numeric bang decoration meanings.
    if re.search(r"(?m)^\s*U:\s*[0-5]\s*=|\[U:\s*[0-5]\s*=", text):
        return text, []
    output, edits = [], []
    for number, line in enumerate(text.splitlines(keepends=True), 1):
        if re.match(r"^\s*(?:[A-Za-z]:|%)", line):
            output.append(line)
            continue
        spans = protected_spans(line)
        if spans is None:
            output.append(line)
            continue
        spans += [m.span() for m in re.finditer(r"\[[A-Za-z]:[^\]\n]*\]", line)]
        masked = list(line)
        for a, b in spans:
            masked[a:b] = " " * (b-a)
        if "".join(masked).count("!") % 2:
            output.append(line)
            continue
        # Tokenize ALL decorations first so nested bang boundaries cannot match.
        hits = [m for m in re.finditer(r"![^!\n]*!", line)
                if re.fullmatch(r"![0-5]!", m.group())
                and not any(m.start() < b and m.end() > a for a,b in spans)]
        for m in hits:
            edits.append(dict(line=number, column=m.start()+1, before=m.group(),
                              after="", kind="task_target_fingering_omission"))
        for m in reversed(hits):
            line = line[:m.start()] + line[m.end():]
        output.append(line)
    return "".join(output), edits
