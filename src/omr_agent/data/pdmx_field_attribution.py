"""Topic attribution of raw XML differences, never an acceptance/equivalence gate."""
from collections import Counter,defaultdict
import json
from omr_agent.data.pdmx_field_compare import collect,compare
LAYOUT_ATTRS={"default-x","default-y","relative-x","relative-y"}
def topic_features(xml):
    fields=collect(xml);out=defaultdict(Counter)
    def add(topic,value,count):
        out[topic][json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))]+=count
    for field,values in fields.items():
        for encoded,count in values.items():
            value=json.loads(encoded)
            if field=="ties_and_notation":
                base=value[:7];attrs=value[7];children=value[8]
                add("note_presence",base,count)
                for key,item in attrs.items():
                    topic="note_layout_coordinates" if key in LAYOUT_ATTRS else ("note_visibility" if key=="print-object" else "other_note_attributes")
                    add(topic,[base,key,item],count)
                for child in children:
                    tag=child[0]
                    topic=("beaming_and_stems" if tag in ("beam","stem") else
                           "musical_notation_and_ties" if tag in ("notations","tie") else
                           "duration_spelling_and_accidentals" if tag in ("type","dot","accidental","time-modification") else
                           "other_note_children")
                    add(topic,[base,child],count)
            elif field=="key_meter_attributes":
                prefix=value[:3];node=value[3];tag=node[0]
                if tag=="key":
                    if node[1] or node[2]:add("key_scope_and_print_attributes",[prefix,node[:3]],count)
                    for child in node[3]:
                        add("key_mode" if child[0]=="mode" else "key_signature",[prefix,child],count)
                else:
                    topic="meter" if tag=="time" else "transposition" if tag=="transpose" else "staff_and_other_attributes"
                    add(topic,value,count)
            elif field=="barlines_harmony":
                add("barlines" if value[3][0]=="barline" else "harmony",value,count)
            else:add(field,value,count)
    return out
def attribute_differences(source,candidate,max_examples=2):
    a,b=topic_features(source),topic_features(candidate);report={}
    for key in sorted(set(a)|set(b)):
        removed=a[key]-b[key];added=b[key]-a[key]
        report[key]=dict(equal=not removed and not added,removed=sum(removed.values()),added=sum(added.values()),
           removed_examples=[dict(value=json.loads(k),count=v) for k,v in list(removed.items())[:max_examples]],
           added_examples=[dict(value=json.loads(k),count=v) for k,v in list(added.items())[:max_examples]])
    return dict(topics=report,raw_field_report=compare(source,candidate,max_examples=max_examples),
        training_eligible=False,evaluation_eligible=False,
        limits=["Attribution does not discard any raw difference or grant equivalence",
                "Note subfeature counts are topic diagnostics; raw note-tree report remains authoritative",
                "Added key mode when source is unspecified is recorded, not assumed equivalent",
                "Beam/stem/layout changes may alter visible notation; they are not auto-accepted"])
