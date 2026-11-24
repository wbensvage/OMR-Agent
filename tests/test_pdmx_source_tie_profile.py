import xml.etree.ElementTree as E
import pytest
from omr_agent.data.pdmx_source_tie_profile import inspect_handoffs,derive_profile
HEADER='<attributes><divisions>1</divisions><key><fifths>0</fifths></key></attributes>'
def n(voice,kind,pitch='C',alter='1',acc=''):
 return '<note><pitch><step>'+pitch+'</step><alter>'+alter+'</alter><octave>4</octave></pitch><duration>1</duration><tie type="'+kind+'"/><voice>'+str(voice)+'</voice><staff>1</staff>'+('<accidental>'+acc+'</accidental>' if acc else '')+'<notations><tied type="'+kind+'"/></notations></note>'
def xml(notes):return '<score-partwise><part id="P1"><measure number="1">'+HEADER+notes+'</measure></part></score-partwise>'
def test_crossvoice_unique():
 s=inspect_handoffs(xml(n(1,'start')+n(2,'stop')));assert len(s['selected'])==1;assert s['selected'][0]['onset']=='1'
def test_samevoice_unchanged():assert inspect_handoffs(xml(n(1,'start')+n(1,'stop')))['selected']==[]
def test_accidental_conflict_held():
 s=inspect_handoffs(xml(n(1,'start')+n(2,'stop',acc='natural')));assert not s['selected'];assert s['tie_stop_ledger'][0]['decision']=='HELD_SOURCE_ACCIDENTAL_PITCH_CONFLICT'
def test_ambiguous_start_held():
 s=inspect_handoffs(xml(n(1,'start')+'<backup><duration>1</duration></backup>'+n(3,'start')+n(2,'stop')));assert not s['selected'];assert s['tie_stop_ledger'][0]['decision']=='HELD_MISSING_OR_AMBIGUOUS_SOURCE_START'
def test_samekey_state_branch_is_explicit_guard():
 from omr_agent.config import REPO_ROOT
 code=derive_profile((REPO_ROOT/'third_party/xml2abc/stock174/xml2abc.py').read_bytes());assert b"_pdmx_acc != _pdmx_cur" in code;assert b"_pdmx_acc == 'natural' and _pdmx_cur == None" in code
