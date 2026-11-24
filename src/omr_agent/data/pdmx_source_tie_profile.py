"""Source-assisted, opt-in cross-voice tie-stop accidental export fork."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
import hashlib,json,os,subprocess,sys,xml.etree.ElementTree as E
STOCK_SHA="34d4f0c91cf735345249fbb8b8886babdf68c1c2feb1240f822495fdfff1aec4"
def digest(b):return hashlib.sha256(b).hexdigest()
def inspect_handoffs(xml):
 root=E.fromstring(xml);events=[]
 for pi,p in enumerate(root.findall('part')):
  divisions=1;base=Fraction(0)
  for mi,m in enumerate(p.findall('measure')):
   pos=last=end=Fraction(0)
   for ni,n in enumerate(m):
    if n.tag=='attributes':divisions=int(n.findtext('divisions',str(divisions)))
    elif n.tag in ('backup','forward'):pos+=(-1 if n.tag=='backup' else 1)*Fraction(int(n.findtext('duration','0')),divisions)
    elif n.tag=='note':
     chord=n.find('chord') is not None;grace=n.find('grace') is not None;at=last if chord else pos;dur=Fraction(int(n.findtext('duration','0')),divisions)
     pitch=n.find('pitch')
     if pitch is not None:
      alter=Fraction(pitch.findtext('alter','0'));roles=set(x.get('type') for x in n.findall('tie'));nroles=set(x.get('type') for x in n.findall('notations/tied'))
      events.append(dict(part=pi,measure=mi+1,printed_measure=m.get('number'),XML_child_ordinal=ni,onset=str(at),absolute_onset=str(base+at),end=str(base+at+dur),duration=str(dur),staff=n.findtext('staff','1'),voice=n.findtext('voice','1'),pitch=[pitch.findtext('step'),str(alter),pitch.findtext('octave')],tie_roles=sorted(roles),notation_tie_roles=sorted(nroles),accidental=n.findtext('accidental'),grace=grace,note_sha256=digest(E.tostring(n))))
     end=max(end,at+dur)
     if not chord:
      last=pos
      if not grace:pos+=dur
   base+=end
 hashes=Counter(e['note_sha256'] for e in events);selected=[];ledger=[]
 acc={'double-flat':-2,'flat-flat':-2,'flat':-1,'natural':0,'sharp':1,'double-sharp':2,'sharp-sharp':2}
 for stop in [e for e in events if 'stop' in e['tie_roles'] or 'stop' in e['notation_tie_roles']]:
  candidates=[e for e in events if e['part']==stop['part'] and e['staff']==stop['staff'] and e['pitch']==stop['pitch'] and e['end']==stop['absolute_onset'] and 'start' in e['tie_roles']]
  row=dict(stop=stop,possible_starts=candidates)
  if len(candidates)!=1:row['decision']='HELD_MISSING_OR_AMBIGUOUS_SOURCE_START'
  elif candidates[0]['voice']==stop['voice']:row['decision']='UNCHANGED_SAME_SOURCE_VOICE'
  else:
   before=candidates[0]
   colliding=[e for e in events if e['part']==stop['part'] and e['staff']==stop['staff'] and e['absolute_onset']==stop['absolute_onset'] and e['pitch'][0::2]==stop['pitch'][0::2] and e['pitch']!=stop['pitch']]
   if stop['grace'] or before['grace'] or stop['tie_roles']!=stop['notation_tie_roles'] or before['tie_roles']!=before['notation_tie_roles']:row['decision']='HELD_TIE_ROLE_OR_GRACE_SCOPE'
   elif colliding:row['decision']='HELD_CONFLICTING_SIMULTANEOUS_WRITTEN_PITCH'
   elif hashes[stop['note_sha256']]!=1:row['decision']='HELD_NONUNIQUE_ELEMENT_HASH'
   elif stop['pitch'][1] not in ('-2','-1','0','1','2'):row['decision']='HELD_UNSUPPORTED_ALTER'
   elif any(e['accidental'] is not None and (e['accidental'] not in acc or Fraction(acc[e['accidental']])!=Fraction(e['pitch'][1])) for e in [before,stop]):row['decision']='HELD_SOURCE_ACCIDENTAL_PITCH_CONFLICT'
   else:row['decision']='SOURCE_PROVEN_UNIQUE_CROSSVOICE_HANDOFF';selected.append(stop)
  ledger.append(row)
 return dict(selected=selected,tie_stop_ledger=ledger,total_pitched_events=len(events))
def derive_profile(stock):
 if digest(stock)!=STOCK_SHA:raise ValueError('stock SHA mismatch')
 text=stock.decode('latin1');nl='\r\n' if '\r\n' in text else '\n'
 anchor='        p = addoct (ptc, oct)'+nl+'        if acc != None:'
 addition='''        p = addoct (ptc, oct)
        _pdmx_key = _pdmx_hashlib.sha256(E.tostring(note)).hexdigest()
        if _pdmx_key in _PDMX_TIE_TARGETS:
            _pdmx_target = _PDMX_TIE_TARGETS[_pdmx_key]
            if Fraction(note.findtext('pitch/alter', '0')) != Fraction(_pdmx_target['pitch'][1]):
                raise ValueError('source-bound tie-stop pitch changed')
            if isTab or ntrec.tab: raise ValueError('TAB outside crossvoice profile')
            _pdmx_acc = s.alt2acc(note.findtext('pitch/alter', '0'))
            _pdmx_cur = s.getcuralt(p, v, stf, ptc)
            _pdmx_emit = _pdmx_acc != _pdmx_cur and not (_pdmx_acc == 'natural' and _pdmx_cur == None)
            _PDMX_TIE_ACTIONS.append(dict(note_sha256=_pdmx_key, source_anchor=_pdmx_target, part=s.msr.ixp+1, measure=s.msr.ixm+1, converter_voice=v, staff=stf, old_effective_accidental=_pdmx_cur, source_accidental=_pdmx_acc, explicit_token=s.acc2abc(_pdmx_acc) if _pdmx_emit else '', print_change_possible=_pdmx_emit))
            if _pdmx_emit:
                s.curalts[(p,v,stf)] = _pdmx_acc
                return s.acc2abc(_pdmx_acc) + p
        if acc != None:'''.replace('\n',nl)
 if text.count(anchor)!=1:raise ValueError('unique ntAbc anchor absent')
 setup="""
import json as _pdmx_json, hashlib as _pdmx_hashlib, atexit as _pdmx_atexit
from fractions import Fraction
_PDMX_TIE_TARGETS={x['note_sha256']:x for x in _pdmx_json.load(open(os.environ['PDMX_TIE_TARGETS'],'r',encoding='utf8'))}
_PDMX_TIE_ACTIONS=[]
def _pdmx_write_actions():
    with open(os.environ['PDMX_TIE_ACTIONS'],'w',encoding='utf8') as _f: _pdmx_json.dump(_PDMX_TIE_ACTIONS,_f,ensure_ascii=False,indent=2)
_pdmx_atexit.register(_pdmx_write_actions)
""".replace('\n',nl)
 text=text.replace(anchor,addition,1);head='import os, sys, types, re, math'+nl
 if text.count(head)!=1:raise ValueError('unique import anchor absent')
 return text.replace(head,head+setup,1).encode('latin1')
def convert_source_ties(source,output,*,enable_source_assisted_crossvoice_ties=False):
 if enable_source_assisted_crossvoice_ties is not True:raise PermissionError('explicit source-assisted opt-in required')
 from omr_agent.config import REPO_ROOT,load_yaml
 source=Path(source).resolve();output=Path(output).resolve()
 if output.exists():raise ValueError('new output required')
 raw=source.read_bytes();scope=inspect_handoffs(raw);cfg=load_yaml(REPO_ROOT/'configs/pdmx.yaml');stock=REPO_ROOT/cfg['stock_converter'];code=stock.read_bytes();derived=derive_profile(code)
 output.mkdir(parents=True);engine=output/'profile_converter.py';engine.write_bytes(derived);(output/'SCOPE.json').write_text(json.dumps(scope,indent=2),encoding='utf8');targets=output/'TARGETS.json';targets.write_text(json.dumps(scope['selected'],indent=2),encoding='utf8')
 env=dict(os.environ);env['PDMX_TIE_TARGETS']=str(targets);env['PDMX_TIE_ACTIONS']=str(output/'ACTIONS.json')
 flags=[*cfg['converter_flags'],'--wev'];cp=subprocess.run([sys.executable,'-I','-X','utf8',str(engine),*flags,str(source)],capture_output=True,env=env,timeout=120)
 (output/'conversion.stdout.raw').write_bytes(cp.stdout);(output/'conversion.stderr.log').write_bytes(cp.stderr)
 if cp.stdout:(output/'source_assisted_crossvoice_ties.abc').write_bytes(cp.stdout)
 if cp.returncode:raise RuntimeError('derived conversion failed; retain stderr')
 actions=json.loads((output/'ACTIONS.json').read_text(encoding='utf8'))
 if Counter(x['note_sha256'] for x in actions)!=Counter(x['note_sha256'] for x in scope['selected']):raise RuntimeError('selected source anchors not called exactly once')
 result=dict(profile='source-assisted-crossvoice-tie-stop-explicit-accidental-v1',source_sha256=digest(raw),stock_sha256=digest(code),derived_converter_sha256=digest(derived),flags=flags,selected_handoffs=len(scope['selected']),explicit_tokens_added=sum(bool(x['explicit_token']) for x in actions),returncode=cp.returncode,training_eligible=False,evaluation_eligible=False,default_unchanged=True,printed_accidentals_may_change=True)
 (output/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8');return result