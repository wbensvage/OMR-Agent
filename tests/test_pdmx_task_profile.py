"""Task contracts: real caller/registry, synthetic literals and mocked readers only."""
from contextlib import ExitStack
import copy,json,socket,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from omr_agent.abc import tools
from omr_agent.data import pdmx_processor as P
from omr_agent.data import pdmx_processing_scope as S
TEXT='X:1\nM:4/4\nL:1/4\nK:C\nC D E F|\n'
GROUP='instrument_unconfirmed'
def snapshot(_):
 return {v:dict(ok=True,signature='synthetic-only',field_signatures={f:dict(count=1,sha256='0'*64) for f in P.FIELDS}) for v in ('v238','v245')}
class TaskProfileTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.reader=self.stack.enter_context(patch.object(P,'inspect',side_effect=snapshot))
  self.stack.enter_context(patch.object(S,'implementation_manifest',return_value={}))
  self.stack.enter_context(patch.object(P,'implementation_manifest',return_value={}))
  self.guards=[self.stack.enter_context(patch.object(obj,name,side_effect=AssertionError('external tool forbidden'))) for obj,name in [(P,'abc2xml'),(tools,'abc2xml'),(tools,'abcm2ps'),(subprocess,'Popen'),(socket.socket,'connect')]]
 def tearDown(self):
  for g in self.guards:self.assertEqual(g.call_count,0)
 def context(self):return P.prepare_task_context(GROUP)
 def run_pair(self,task=None,profile=P.PROFILE):
  scope=S.build_scope(GROUP,task=task,profile=profile);result=P.process(TEXT,GROUP,task=task,profile=profile)
  self.assertTrue(S.validate_executed_operations(scope,result));return scope,result
 def test_default_unknown_image_and_actual_gate_stage(self):
  scope,r=self.run_pair();self.assertEqual(r['task']['image_tier'],'unknown');self.assertIsNone(r['task']['image'])
  self.assertEqual(r['task']['gate_stage'],'C1_to_C2');self.assertEqual(r['task_claim']['status'],'established')
  self.assertEqual(scope['task_sha256'],P.task_fingerprint(r['task']))
 def test_focus_subset_never_relaxes_nine_field_gate(self):
  t=self.context();t['requested_fields']=[P.FIELDS[1],P.FIELDS[0]]
  t=P.prepare_task_context(GROUP,task=t);scope,r=self.run_pair(t)
  self.assertEqual(t['requested_fields'],list(P.FIELDS[:2]));self.assertEqual(r['gate_fields'],list(P.FIELDS))
  self.assertEqual(scope['task']['gate_fields'],list(P.FIELDS))
 def test_invalid_task_rejected_before_reader(self):
  for key,value in [('role','training'),('role','final_test'),('claim','whole_score_gold'),('claim','source_truth'),('task_id','other'),('version','2'),('requested_fields',[]),('requested_fields',[P.FIELDS[0]]*2),('requested_fields',['clef_signature']),('image_tier','guessed'),('source_mode','automatic'),('source_group','other')]:
   with self.subTest(key=key,value=value):
    t=self.context();t[key]=value;self.reader.reset_mock()
    with self.assertRaises((ValueError,TypeError)):P.process(TEXT,GROUP,task=t)
    self.reader.assert_not_called()
 def test_unknown_keys_and_unsupported_gate_stage_rejected(self):
  for key,value in [('extra_claim',True),('gate_stage','C0_to_C2'),('gate_fields',[P.FIELDS[0]]),('external_checks',{})]:
   t=self.context();t[key]=value
   with self.assertRaises(ValueError):P.process(TEXT,GROUP,task=t)
 def test_non_boolean_flags_refused_before_reader(self):
  for flag in P.PROCESS_FLAGS:
   self.reader.reset_mock()
   with self.assertRaises(TypeError):P.process(TEXT,GROUP,**{flag:1})
   self.reader.assert_not_called()
 def test_image_tiers_are_declarations_not_visual_verification(self):
  for tier in ('original_pdf','synthetic','symbol_only','unknown'):
   t=self.context();t['image_tier']=tier;scope,r=self.run_pair(t)
   self.assertEqual(r['task']['binding_state'],'declared_unverified')
   self.assertEqual(r['external_checks']['original_pdf_visual']['status'],'not_executed')
   self.assertFalse(r['training_eligible']);self.assertFalse(r['evaluation_eligible'])
 def test_symbol_only_rejects_image_payload_descriptor(self):
  t=self.context();t.update(image_tier='symbol_only',image=dict(path='absent.pdf',sha256='a'*64,claimed_role='visual',validation_owner='caller'))
  with self.assertRaises(ValueError):P.process(TEXT,GROUP,task=t)
 def test_external_reference_never_read_or_promoted_to_source_authority(self):
  t=self.context();t.update(source_mode='external_reference',reference_descriptors=[dict(path='absent-source.xml',sha256='a'*64,claimed_role='source',validation_owner='caller')])
  with patch.object(Path,'read_bytes',side_effect=AssertionError('reference read')),patch.object(Path,'read_text',side_effect=AssertionError('reference read')):
   scope,r=self.run_pair(t)
  self.assertEqual(r['task']['external_validation']['reference_descriptors'],'not_checked_by_processor')
  self.assertEqual(r['external_checks']['source_bound_semantic13']['status'],'not_executed')
 def test_partial_or_malformed_snapshots_never_establish_raw9_claim(self):
  variants=[];bad=snapshot('');del bad['v238']['field_signatures'][P.FIELDS[0]];variants.append(bad)
  bad=snapshot('');bad['v245']['field_signatures'][P.FIELDS[0]]['count']=True;variants.append(bad)
  bad=snapshot('');bad['v245']['field_signatures'][P.FIELDS[0]]['sha256']='not-a-sha';variants.append(bad)
  for bad in variants:
   with self.subTest(snapshot=bad):
    self.reader.side_effect=lambda _,b=bad:copy.deepcopy(b)
    scope,r=self.run_pair();self.assertFalse(r['reader_preserved']);self.assertEqual(r['task_claim']['status'],'not_established')
 def test_failed_readers_not_established(self):
  self.reader.side_effect=lambda _: {v:dict(ok=False) for v in ('v238','v245')}
  _,r=self.run_pair();self.assertEqual(r['task_claim']['status'],'not_established')
 def test_scope_or_result_contract_tampering_refused(self):
  scope,r=self.run_pair()
  for key,value in [('task_sha256','0'*64),('gate_fields',[P.FIELDS[0]]),('task_claim',dict(claim=P.TASK_CLAIM,status='established',gate_stage='C0_to_C2'))]:
   forged=copy.deepcopy(r);forged[key]=value
   with self.assertRaises(ValueError):S.validate_executed_operations(scope,forged)
  forged=copy.deepcopy(r);forged['task']['role']='training';forged['task_sha256']=P.task_fingerprint(forged['task'])
  with self.assertRaises(ValueError):S.validate_executed_operations(scope,forged)
 def test_different_valid_task_cannot_label_another_execution(self):
  t=self.context();t['requested_fields']=[P.FIELDS[0]];s=S.build_scope(GROUP,task=t);r=P.process(TEXT,GROUP)
  with self.assertRaises(ValueError):S.validate_executed_operations(s,r)
 def test_faithful_identity_and_courtesy_protection_survive_contract(self):
  s=S.build_scope(GROUP,profile=P.FAITHFUL_PROFILE);r=P.process(TEXT.replace('C D','C !courtesy! D'),GROUP,profile=P.FAITHFUL_PROFILE)
  self.assertTrue(S.validate_executed_operations(s,r));self.assertIn('!courtesy!',r['C2']);self.assertNotIn('R21',r['task']['processor_rules'])
 def test_cli_task_context_forwarded_and_output_bound(self):
  with tempfile.TemporaryDirectory() as tmp:
   tmp=Path(tmp);i=tmp/'synthetic.abc';i.write_text(TEXT,encoding='utf8');t=self.context();t['requested_fields']=[P.FIELDS[0]];meta=tmp/'task.json';meta.write_text(json.dumps(t),encoding='utf8')
   with patch.object(sys,'argv',['processor',str(i),str(tmp/'run'),'--source-group',GROUP,'--task-context',str(meta)]):P.main()
   r=json.loads((tmp/'run/result.json').read_text(encoding='utf8'))
   with patch.object(sys,'argv',['scope','--source-group',GROUP,'--output',str(tmp/'scope.json'),'--task-context',str(meta)]):S.main()
   s=json.loads((tmp/'scope.json').read_text(encoding='utf8'));self.assertEqual(s['task_sha256'],r['task_sha256']);self.assertTrue(S.validate_executed_operations(s,r))
 def test_cli_unsupported_claim_refused_before_input_and_output(self):
  with tempfile.TemporaryDirectory() as tmp:
   tmp=Path(tmp);t=self.context();t['claim']='original_pdf_correctness';m=tmp/'task.json';m.write_text(json.dumps(t),encoding='utf8')
   with patch.object(Path,'read_bytes',side_effect=AssertionError('music input read')) as read,patch.object(sys,'argv',['processor',str(tmp/'missing.abc'),str(tmp/'run'),'--source-group',GROUP,'--task-context',str(m)]):
    with self.assertRaises(ValueError):P.main()
   read.assert_not_called();self.assertFalse((tmp/'run').exists());self.reader.assert_not_called()
 def test_cli_duplicate_json_key_rejected(self):
  with tempfile.TemporaryDirectory() as tmp:
   tmp=Path(tmp);raw=json.dumps(self.context());m=tmp/'task.json';m.write_text(raw[:-1]+',"claim":"reader-field-preservation"}',encoding='utf8')
   with patch.object(sys,'argv',['scope','--source-group',GROUP,'--output',str(tmp/'result.json'),'--task-context',str(m)]):
    with self.assertRaises(ValueError):S.main()
   self.assertFalse((tmp/'result.json').exists())
if __name__=='__main__':unittest.main()
