from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as E
import pytest
from omr_agent.data.pdmx_source_fingering_profile import derive_profile,preflight,convert_source_fingerings
from omr_agent.config import REPO_ROOT
from omr_agent.abc.tools import abc2xml
from omr_agent.data.pdmx_field_compare import compare
def xml(text="1\n2\n",upper=True):
 a='<note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration></note>'
 b='<note>'+('<chord/>' if upper else '')+'<pitch><step>E</step><octave>4</octave></pitch><duration>1</duration><notations><technical><fingering>'+text+'</fingering></technical></notations></note>'
 return '<score-partwise><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions><key><fifths>0</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>'+a+b+'</measure></part></score-partwise>'
def fingers(text):
 r=E.fromstring(text);out=[]
 for n in r.findall(".//note"):
  for f in n.findall("notations/technical/fingering"):out.append((n.findtext("pitch/step"),n.findtext("pitch/octave"),f.text))
 return out
def test_unique_context_guard():
 with pytest.raises(ValueError):derive_profile(b"not stock")
def test_real_high_chord_note_numeric_sequence_preserved(tmp_path):
 p=tmp_path/"source.xml";p.write_text(xml(),encoding="utf-8");o=tmp_path/"converted";convert_source_fingerings(p,o,enable_source_assisted_fingerings=True)
 abc=(o/"source_assisted_fingerings.abc").read_text(encoding="utf-8")
 assert "!12!" not in abc and "!1!!2!E" in abc
 for v in ("v238","v245"):
  r=abc2xml(abc,v,preserve_merged_rests=True);assert r.ok
  assert fingers(r.output)==[("E","4","1"),("E","4","2")]
def test_wrong_anchor_and_dropped_finger_negative():
 base="X:1\nL:1/4\nM:4/4\nK:C\n[C!1!!2!E] |\n"
 wrong="X:1\nL:1/4\nM:4/4\nK:C\n!1!!2![CE] |\n"
 dropped=base.replace("!1!!2!","")
 for v in ("v238","v245"):
  a=abc2xml(base,v).output;b=abc2xml(wrong,v).output;c=abc2xml(dropped,v).output
  assert Counter(fingers(a))!=Counter(fingers(b)) and Counter(fingers(a))!=Counter(fingers(c))
def test_duration_damage_negative():
 for v in ("v238","v245"):
  a=abc2xml("X:1\nL:1/4\nM:4/4\nK:C\n!1!C |\n",v).output;b=abc2xml("X:1\nL:1/4\nM:4/4\nK:C\n!1!C2 |\n",v).output
  assert not compare(a,b)["fields"]["pitched_events"]["equal"]
def test_unknown_or_concatenated_digits_not_guessed():
 for value in ("12","1-2","?"):
  with pytest.raises(ValueError):preflight(xml(value))
def test_whitespace_preserved_but_typed_semantics_NA():
 r=preflight(xml("\n",upper=False));assert r[0]["raw_fingering_text"]=="\n" and r[0]["typed_semantic_coverage"].startswith("NA")
 with pytest.raises(ValueError):preflight(xml("\n",upper=True))
def test_explicit_optin_required(tmp_path):
 with pytest.raises(PermissionError):convert_source_fingerings(tmp_path/"none.xml",tmp_path/"out")
