"""Derived page excerpt with explicit context; never independent gold."""
import copy,xml.etree.ElementTree as ET
from omr_agent.data.pdmx import xml_root
from omr_agent.data.pdmx_layout import source_page_ranges,boundary_contexts
def build_page_excerpt(xml,page):
    root=xml_root(xml);layout=source_page_ranges(xml)
    if len(layout["parts"])!=1 or layout["flags"]:raise ValueError("Requires unambiguous single-part source")
    pages=layout["parts"][0]["pages"]
    if isinstance(page,bool) or not isinstance(page,int) or not 1<=page<=len(pages):raise ValueError("Invalid source page")
    contexts=boundary_contexts(xml)["boundaries"]
    if root.findall(".//repeat") or root.findall(".//ending"):raise ValueError("Repeat/ending context requires independent page interpretation")
    entry=next((c for c in contexts if c["page"]==page),None)
    exit_context=next((c for c in contexts if c["page"]==page+1),None)
    if any(c and c["flags"] for c in (entry,exit_context)):raise ValueError("Open or timed boundary context requires independent interpretation")
    selected=pages[page-1];part=root.find("part")
    original=part.findall("measure")
    kept=original[selected["start_measure_index"]-1:selected["end_measure_index"]]
    note_before=[ET.tostring(n,encoding="unicode") for m in kept for n in m.findall("note")]
    result=copy.deepcopy(root);target=result.find("part")
    for m in list(target):target.remove(m)
    for m in kept:target.append(copy.deepcopy(m))
    first=target.find("measure");defined=set()
    for e in first:
        if e.tag in ("note","forward","backup"):break
        if e.tag=="attributes":
            defined.update(c.tag+":"+c.get("number","1") for c in e)
    inherited=ET.Element("attributes");carried=[]
    for key,value in (entry or {}).get("inherited_attributes",{}).items():
        if key not in defined:
            inherited.append(ET.fromstring(value));carried.append(key)
    if len(inherited):first.insert(0,inherited)
    for p in first.findall("print"):p.attrib.pop("new-page",None)
    for credit in list(result.findall("credit")):
        if credit.get("page","1")!=str(page):result.remove(credit)
        else:credit.set("page","1")
    note_after=[ET.tostring(n,encoding="unicode") for m in target.findall("measure") for n in m.findall("note")]
    if note_before!=note_after:raise ValueError("Source note content changed during extraction")
    return ET.tostring(result,encoding="utf-8"),dict(source_page=page,source_measure_start=selected["start_measure_index"],source_measure_end=selected["end_measure_index"],carried_attribute_keys=carried,note_nodes_unchanged=True,original_note_nodes=len(note_before),tempo_or_dynamic_directions_injected=False,entry_context=entry,exit_context=exit_context,formal_use_cleared=False,scope="Derived XML excerpt; inherited attributes explicit, no source/PDF correspondence acceptance")
