"""Legacy source evidence cannot silently become a current checker execution."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from omr_agent.data import pdmx_knowledge_execution as archive


class SourceKnowledgeArchiveTests(unittest.TestCase):
    def test_topics_preserve_incompatible_execution_status(self):
        topics=archive.source_topic_associations()
        self.assertEqual({row['knowledge_id'] for row in topics},{'D.STAFF01','D.RHYTHM01','D.TIES01'})
        self.assertTrue(all(row['not_equivalent_to_current_api'] for row in topics))
        self.assertTrue(all(row['current_checker_execution']=='UNSUPPORTED_NOT_EXECUTED' for row in topics))

    def test_no_formal_use_before_any_metadata_read(self):
        with patch.object(archive,'pinned_json',side_effect=AssertionError('read reached')):
            for purpose in ('formal_evaluation','training','development_processing'):
                with self.subTest(purpose=purpose),self.assertRaises(ValueError):
                    archive.bind_archived_source_diagnostic('missing.json',expected_receipt_sha256='a'*64,root=Path.cwd(),purpose=purpose)

    def test_payload_receipt_path_rejected_without_open(self):
        with patch.object(archive,'pinned_json',side_effect=AssertionError('payload reached')):
            with self.assertRaises(ValueError):
                archive.bind_archived_source_diagnostic(Path.cwd()/'source.xml',expected_receipt_sha256='a'*64,root=Path.cwd())

    def test_wrong_metadata_pin_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'receipt.json';path.write_text('{}',encoding='utf8')
            with self.assertRaises(ValueError):
                archive.bind_archived_source_diagnostic(path,expected_receipt_sha256='a'*64,root=folder)

    def test_semantic_role_refused_before_read(self):
        with patch.object(archive,'pinned_json',side_effect=AssertionError('read reached')):
            for purpose in ('formal_evaluation','training','development_processing'):
                with self.subTest(purpose=purpose),self.assertRaises(ValueError):
                    archive.bind_archived_semantic_diagnostic('missing.json',
                        expected_review_sha256='a'*64,root=Path.cwd(),purpose=purpose)

    def test_semantic_payload_path_refused_before_read(self):
        with patch.object(archive,'pinned_json',side_effect=AssertionError('payload reached')):
            with self.assertRaises(ValueError):
                archive.bind_archived_semantic_diagnostic('source.xml',
                    expected_review_sha256='a'*64,root=Path.cwd())

    def test_semantic_nonpass_review_refused(self):
        with patch.object(archive,'pinned_json',return_value={'reviewer':'B','verdict':'HOLD'}):
            with self.assertRaises(ValueError):
                archive.bind_archived_semantic_diagnostic('receipt.json',
                    expected_review_sha256='a'*64,root=Path.cwd())

    def test_semantic_review_hash_drift_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'review.json';path.write_text('{}',encoding='utf8')
            with self.assertRaises(ValueError):
                archive.bind_archived_semantic_diagnostic(path,expected_review_sha256='a'*64,root=folder)

if __name__=='__main__':unittest.main()
