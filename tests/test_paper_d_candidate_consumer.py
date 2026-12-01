"""Processing authorization must reject misuse before payload loading."""
import copy
import hashlib
import os
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('candidate_consumer', ROOT/'examples/paper_d_candidate_consumer.py')
consumer=importlib.util.module_from_spec(spec)
spec.loader.exec_module(consumer)

class AuthorizationTest(unittest.TestCase):
    def setUp(self):
        asset=dict(asset_id='prediction',role='input',sha256='a'*64,bytes=1,held=False)
        record=dict(record_id='model-page',split='dev',smoke={'input_asset_id':'prediction'},
                    exposure='development_exposed',held=False)
        self.bundle=SimpleNamespace(manifest_sha256='b'*64,manifest={'records':[record]},files={'prediction':asset})
        self.contract=dict(schema='paper-d-single-prediction-processing-v1',purpose='development_processing',
            candidate_role='historical_model_prediction',case_count=1,
            selection='lexicographically_first_verified_dev_model_page',replacement_allowed=False,
            reference_use='not_used',image_use='not_used',training_eligible=False,evaluation_eligible=False,
            manifest_sha256='b'*64,record_id='model-page',candidate_sha256='a'*64,candidate_bytes=1,
            caller_sha256=hashlib.sha256(Path(consumer.__file__).read_bytes()).hexdigest(),
            budget={'cases':1,'reader_calls':18,'seconds':120},source_group='instrument_unconfirmed',
            metadata_bindings=[])

    def rejects(self):
        with patch.object(consumer,'PortableDataset') as loader:
            with self.assertRaises((ValueError,KeyError)):
                consumer.authorize(self.contract,self.bundle,ROOT)
            loader.assert_not_called()

    def test_purpose_and_role(self):
        for key,value in [('purpose','formal_evaluation'),('candidate_role','development_label')]:
            old=copy.deepcopy(self.contract)
            self.contract[key]=value
            self.rejects()
            self.contract=old

    def test_reference_image_and_grants(self):
        for key,value in [('reference_use','external_reference'),('image_use','consume'),('training_eligible',True),('evaluation_eligible',True)]:
            old=copy.deepcopy(self.contract)
            self.contract[key]=value
            self.rejects()
            self.contract=old

    def test_candidate_hash_and_manifest(self):
        for key in ['candidate_sha256','manifest_sha256','caller_sha256']:
            old=self.contract[key]
            self.contract[key]='c'*64
            self.rejects()
            self.contract[key]=old

    def test_reserved_or_label_input(self):
        self.bundle.manifest['records'][0]['split']='test'
        self.rejects()
        self.bundle.manifest['records'][0]['split']='dev'
        self.bundle.files['prediction']['role']='development_label'
        self.rejects()

    def test_budget_and_replacement(self):
        self.contract['budget']['reader_calls']=19
        self.rejects()
        self.contract['budget']['reader_calls']=18
        self.contract['replacement_allowed']=True
        self.rejects()

    def test_missing_reader_is_unknown(self):
        self.assertEqual(consumer.preservation_status({},{}),'UNKNOWN')

    def test_complete_equal_and_changed_readers(self):
        from omr_agent.data.pdmx_field_compare import FIELDS
        snapshot=dict(ok=True,signature={'notes':1},field_signatures={
            name:dict(count=1,sha256='a'*64) for name in FIELDS})
        before={version:copy.deepcopy(snapshot) for version in ('v238','v245')}
        after=copy.deepcopy(before)
        self.assertEqual(consumer.preservation_status(before,after),'PASS')
        after['v245']['field_signatures'][FIELDS[0]]['sha256']='b'*64
        self.assertEqual(consumer.preservation_status(before,after),'FAIL')
        del after['v245']['field_signatures'][FIELDS[0]]
        self.assertEqual(consumer.preservation_status(before,after),'UNKNOWN')

    def test_process_creation_identity(self):
        identity=consumer.process_creation_identity()
        expected='windows_filetime' if os.name=='nt' else 'linux_proc_start_ticks'
        self.assertEqual(identity['kind'],expected)
        self.assertGreater(identity['value'],0)
        self.assertEqual(consumer.process_creation_filetime(),identity['value'])

if __name__=='__main__':
    unittest.main()
