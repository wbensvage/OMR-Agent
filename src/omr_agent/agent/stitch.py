"""Join uncompleted model page transcriptions with stable voice IDs.

Continuation headers become inline state changes. Cross-page ties/slurs already
observed in the text are kept. Missing marks and artificial page completions
cannot be inferred here and are deliberately outside this operator's scope.
"""
from __future__ import annotations

from omr_agent.abc import text as T
from omr_agent.env.state import ScoreState, _CLEF


def stitch(pages: list[str], use_state: bool = True):
    if not pages:
        raise ValueError("At least one page required")
    state = ScoreState()
    result = T.split(pages[0])
    state.observe(pages[0])
    logs = []
    for page in pages[1:]:
        restored, log = state.restore_missing(page) if use_state else (page, [])
        doc = T.split(restored)
        if set(doc.voices) != set(result.voices):
            raise ValueError("Voice mapping differs; explicit mapping required")
        defs = doc.voice_decls()
        for vid in doc.voices:
            prefix = []
            previous_offset=state.voices[vid].staff_offset
            if previous_offset:
                # Standalone pages start from the voice's declared staff. Reset the
                # running offset before applying that next page's explicit prefix.
                prefix.append(f'[I:staff {-previous_offset:+d}]')
            for tag in ("K", "M", "L"):
                value = doc.header_field(tag)
                if value:
                    prefix.append(f"[{tag}:{value}]")
            clef = _CLEF.search(defs.get(vid, ""))
            if clef:
                prefix.append(f"[K:{clef.group(1)}]")
            # Ensure a trailing % comment cannot swallow the next page.
            result.set_body(vid, result.body(vid).rstrip() + "\n" + " ".join(prefix) + "\n" + doc.body(vid))
        state.observe(restored)
        logs.append(log)
    return T.serialize(result), logs
