"""Reference contamination and mismatched submissions must stop before projection."""
import copy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from omr_agent.data import pdmx_knowledge_delivery as delivery
from omr_agent.data.pdmx_knowledge import get


def fixture():
    spec=get('D.F01')
    return dict(schema=delivery.SCHEMA,purpose='development_processing',
        task_id='abc-reader-field-preservation',run_id='existing-run',
        profile_id='pdmx-faithful-development-v1',profile_version='1',
        Candidate=dict(candidate_id='prediction',version='1',
            asset=dict(path='candidate.abc',sha256=sha256(b'X:1\nK:C\nC|\n').hexdigest(),bytes=len(b'X:1\nK:C\nC|\n'),role='historical_model_prediction'),
            native=dict(format='musicxml',sha256_raw='a'*64,producer='model',identity_origin='previously_verified_historical_native'),
            conversion=dict(cached_abc_sha256=sha256(b'X:1\nK:C\nC|\n').hexdigest(),source_rows_sha256='b'*64,losslessness='UNKNOWN')),
        KnowledgeBinding=dict(knowledge_id=spec.knowledge_id,version=spec.version,
            decision_version=spec.decision_version,callable_ref=spec.implementation.callable_ref,
            source_sha256_lf=spec.implementation.source_sha256_lf,allowed_purpose='development_processing',
            visible_fields=['prediction_abc','operation_outcomes']),
        ToolResult=dict(result_sha256='c'*64,receipt_sha256='d'*64,
            operation_outcomes=dict(F01='unchanged',S21='unchanged',S22='unchanged',S24='unchanged'),
            change_status='unchanged',seconds=2.3705398,reader_calls=8,
            incomplete_scope=['independent_content','whole_score_completeness','display']))


class DeliveryTests(unittest.TestCase):
    def receiver_fixture(self,base):
        package=base/'package';package.mkdir()
        (package/'candidate.abc').write_bytes(b'X:1\nK:C\nC|\n')
        manifest=package/'handoff.json';manifest.write_text(json.dumps(fixture()),encoding='utf8')
        output=base/'output'
        delivery.receive(package,expected_manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),output=output,root=Path.cwd())
        return output

    def test_actual_receiver_submission(self):
        with tempfile.TemporaryDirectory() as directory:
            output=self.receiver_fixture(Path(directory))
            submission=json.loads((output/'submission.json').read_text())
            self.assertEqual(submission['candidate_sha256'],sha256((output/'submitted.abc').read_bytes()).hexdigest())
            self.assertEqual(json.loads((output/'terminal.json').read_text())['state'],'COMPLETE')

    def test_actual_submission_or_projection_drift_rejected(self):
        for name in ('submitted.abc','runtime.json','terminal.json'):
            with self.subTest(name=name),tempfile.TemporaryDirectory() as directory:
                base=Path(directory);output=self.receiver_fixture(base)
                path=output/name
                if name=='terminal.json':path.write_text(json.dumps(dict(state='RUNNING')),encoding='utf8')
                else:path.write_bytes(path.read_bytes()+b' ')
                sub=output/'submission.json'
                with self.assertRaises(ValueError):delivery.join_cached_evaluation(sub,
                    expected_submission_sha256=sha256(sub.read_bytes()).hexdigest(),evaluation_manifest=base/'does_not_exist.json',
                    expected_evaluation_manifest_sha256='a'*64,root=base)

    def test_valid_closed_projection(self):
        self.assertEqual(delivery.validate_runtime(fixture())['purpose'],'development_processing')

    def test_reference_or_scores_rejected_at_every_container(self):
        for location in ('top','Candidate','asset','native','conversion','KnowledgeBinding','ToolResult','operation_outcomes'):
            for key in ('ReferencePrivate','reference_abc','score','omr_ned'):
                doc=fixture()
                target=doc if location=='top' else doc['Candidate'][location] if location in ('asset','native','conversion') else doc['ToolResult'][location] if location=='operation_outcomes' else doc[location]
                target[key]='SENTINEL_PRIVATE'
                with self.subTest(location=location,key=key),self.assertRaises(ValueError):
                    delivery.validate_runtime(doc)

    def test_nested_payload_in_scalar_rejected(self):
        doc=fixture()
        doc['Candidate']['candidate_id']={'reference_abc':'SENTINEL'}
        with self.assertRaises(ValueError):delivery.validate_runtime(doc)

    def test_purpose_role_version_rejected(self):
        for field,value in [('purpose','formal_evaluation'),('profile_version','2')]:
            doc=fixture();doc[field]=value
            with self.assertRaises(ValueError):delivery.validate_runtime(doc)
        doc=fixture();doc['Candidate']['asset']['role']='development_label'
        with self.assertRaises(ValueError):delivery.validate_runtime(doc)

    def test_contamination_rejected_before_asset_open(self):
        with tempfile.TemporaryDirectory() as directory:
            package=Path(directory)/'package';package.mkdir()
            doc=fixture();doc['ToolResult']['score']=1
            manifest=package/'handoff.json';manifest.write_text(json.dumps(doc),encoding='utf8')
            output=Path(directory)/'output'
            with patch.object(delivery,'contained',side_effect=AssertionError('payload reached')):
                with self.assertRaises(ValueError):delivery.receive(package,expected_manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),output=output,root=Path.cwd())
            self.assertFalse(output.exists())

    def test_missing_candidate_is_preserved_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            package=Path(directory)/'package';package.mkdir()
            manifest=package/'handoff.json';manifest.write_text(json.dumps(fixture()),encoding='utf8')
            output=Path(directory)/'output'
            with self.assertRaises(ValueError):delivery.receive(package,expected_manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),output=output,root=Path.cwd())
            self.assertEqual(json.loads((output/'terminal.json').read_text())['state'],'FAILED')

    def test_wrong_handoff_rejected_before_evaluation_reads(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory)
            output=self.receiver_fixture(base)
            sub=output/'submission.json'
            manifest=base/'evaluation.json';manifest.write_text(json.dumps(dict(schema='paper-d-evaluation-cache-join-v1',receipt={},result={},post_submission={},authorization={},handoff_sha256='b'*64,handoff={})),encoding='utf8')
            with self.assertRaises(ValueError):delivery.join_cached_evaluation(sub,expected_submission_sha256=sha256(sub.read_bytes()).hexdigest(),evaluation_manifest=manifest,expected_evaluation_manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),root=base)

if __name__=='__main__':unittest.main()
