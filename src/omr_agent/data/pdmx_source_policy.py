"""Inspect source metadata without silently treating it as correct display gold.

Returns reviewable proposals only. Does not edit ABC/MXL or infer clef corrections
from note height. Typed credits, semantic metadata and PDF observations are separate.
"""
from omr_agent.data.pdmx import xml_root
PLACEHOLDERS=frozenset(("title","composer","untitled"))
def clean(s):return " ".join((s or "").split())
def useful(s):return bool(clean(s)) and clean(s).casefold() not in PLACEHOLDERS
def inspect_source(xml):
    root=xml_root(xml)
    work=clean(root.findtext("work/work-title"))
    movement=clean(root.findtext("movement-title"))
    creators=[{"type":e.get("type"),"text":clean(e.text)} for e in root.findall("identification/creator")]
    credits=[]
    for c in root.findall("credit"):
        credits.append({"types":[clean(e.text).casefold() for e in c.findall("credit-type")],
                        "text":clean(" ".join(e.text or "" for e in c.findall("credit-words")))})
    titles=[c["text"] for c in credits if "title" in c["types"] and useful(c["text"])]
    composers=[c["text"] for c in credits if "composer" in c["types"] and useful(c["text"])]
    semantic_titles=[s for s in (work,movement) if useful(s)]
    semantic_composers=[c["text"] for c in creators if c["type"]=="composer" and useful(c["text"])]
    proposed_title=semantic_titles[0] if semantic_titles else titles[0] if len(set(titles))==1 else None
    proposed_composer=semantic_composers[0] if semantic_composers else composers[0] if len(set(composers))==1 else None
    notes=[]
    if work and not useful(work):notes.append("placeholder_work_title")
    if any(c["text"] and not useful(c["text"]) for c in creators):notes.append("placeholder_creator")
    if len(set(semantic_titles+titles))>1:notes.append("title_sources_disagree")
    if len(set(semantic_composers+composers))>1:notes.append("composer_sources_disagree")
    if not proposed_title:notes.append("title_unresolved_do_not_invent_from_filename")
    if not proposed_composer:notes.append("composer_unresolved")
    return {"source_work_title":work,"source_movement_title":movement,"source_creators":creators,
            "page_credits":credits,"proposed_title":proposed_title,"proposed_composer":proposed_composer,
            "untyped_page_text":[c["text"] for c in credits if not c["types"] and c["text"]],
            "parts":[{"id":p.get("id"),"name":clean(p.findtext("part-name")),
                      "display":clean(p.findtext("part-name-display/display-text"))}
                     for p in root.findall("part-list/score-part")],
            "flags":notes,"automatic_edit_accepted":False,
            "policy":{"untyped_text":"Do not automatically turn all credits into titles or tempo.",
                      "instrument":"Retain semantic part names; whether to print them is a separate display profile.",
                      "clefs":"Missing PDF-to-MXL clef resets cannot be safely inferred by this inspector.",
                      "acceptance":"Review against independent source; no gold/training qualification."}}
