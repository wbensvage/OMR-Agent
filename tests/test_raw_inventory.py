"""Raw handoff counts are filesystem metadata, never music or use qualification."""
import csv
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from omr_agent.delivery.contracts import ContractError
from omr_agent.delivery.contracts import contained
from omr_agent.delivery.raw_inventory import RawAssetInventory


class RawInventoryTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.raw = self.base/'raw'
        self.raw.mkdir()
        (self.raw/'a.mxl').write_bytes(b'abc')
        (self.raw/'a.pdf').write_bytes(b'12345')
        self.rows = [dict(row_ordinal=1, paths=dict(mxl='a.mxl', pdf='a.pdf', mid='missing.mid')),
                     dict(row_ordinal=2, paths=dict(mxl='a.mxl', pdf=None, mid=None))]

    def task(self, expected_sha256=None):
        metadata = self.base/'metadata'
        metadata.mkdir(exist_ok=True)
        self.ledger = metadata/'ledger.jsonl'
        self.ledger.write_text(''.join(json.dumps(row)+'\n' for row in self.rows), encoding='utf8')
        return RawAssetInventory(self.ledger,
            expected_sha256=expected_sha256 or hashlib.sha256(self.ledger.read_bytes()).hexdigest(),
            raw_root=self.raw, expected_rows=2, budget_seconds=60)

    def test_stat_denominator_deduplicates_bytes_without_reading_raw_payload(self):
        task = self.task()
        original_open = Path.open
        ledger_opens = []
        def guarded(path, *args, **kwargs):
            if path.resolve().is_relative_to(self.raw):
                raise AssertionError('raw music payload opened')
            if path == self.ledger:
                ledger_opens.append(path)
            return original_open(path, *args, **kwargs)
        with patch.object(Path, 'open', guarded):
            result = task.run(self.base/'out')
        self.assertEqual(result['state'], 'COMPLETE')
        self.assertEqual(result['rows_observed'], 2)
        self.assertEqual(result['present_unique_path_counts'], {'mxl':1, 'pdf':1})
        self.assertEqual(result['total_present_bytes'], 8)
        self.assertEqual(result['pointer_status_counts']['mxl:present_stat_only'], 2)
        self.assertEqual(result['pointer_status_counts']['mid:missing'], 1)
        self.assertEqual(result['qualified_pairs'], 0)
        self.assertEqual(len(ledger_opens), 1)
        self.assertTrue(result['ledger_pin_verified'])
        self.assertFalse(result['formal_evaluation_eligible'])
        with (self.base/'out/asset_stat.csv').open(newline='') as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 6)

    def test_invalid_paths_cannot_escape_root(self):
        self.rows[0]['paths']['pdf'] = '../outside.pdf'
        (self.base/'outside.pdf').write_bytes(b'not part of this input root')
        result = self.task().run(self.base/'out')
        self.assertEqual(result['pointer_status_counts']['pdf:invalid_path'], 1)
        self.assertEqual(result['total_present_bytes'], 3)

    def test_shared_parent_is_validated_and_scanned_once(self):
        sub = self.raw/'sub'
        sub.mkdir()
        (self.raw/'a.mxl').replace(sub/'a.mxl')
        (self.raw/'a.pdf').replace(sub/'a.pdf')
        self.rows[0]['paths'] = dict(mxl='sub/a.mxl', pdf='sub/a.pdf', mid=None)
        self.rows[1]['paths'] = dict(mxl='sub/a.mxl', pdf=None, mid=None)
        task = self.task()
        with patch('omr_agent.delivery.raw_inventory.contained', wraps=contained) as resolve, \
                patch('omr_agent.delivery.raw_inventory.os.scandir', wraps=os.scandir) as scan:
            result = task.run(self.base/'out')
        self.assertEqual(result['state'], 'COMPLETE')
        self.assertEqual(result['total_present_bytes'], 8)
        self.assertEqual(resolve.call_count, 1)
        self.assertEqual(scan.call_count, 1)

    def test_wrong_metadata_pin_preserves_failed_full_frame(self):
        task = self.task('f'*64)
        with self.assertRaisesRegex(ContractError, 'SHA mismatch'):
            task.run(self.base/'out')
        result = json.loads((self.base/'out/result.json').read_bytes())
        self.assertEqual(result['state'], 'FAILED')
        self.assertEqual(result['not_started_rows'], 0)
        self.assertFalse(result['ledger_pin_verified'])
        with self.assertRaisesRegex(ContractError, 'output exists'):
            task.run(self.base/'out')

    def test_leaf_symlink_is_not_followed(self):
        target = self.base/'outside.mxl'
        target.write_bytes(b'outside the permitted root')
        link = self.raw/'link.mxl'
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest('platform does not permit creating a symbolic-link fixture')
        self.rows[0]['paths']['mxl'] = 'link.mxl'
        result = self.task().run(self.base/'out')
        self.assertEqual(result['pointer_status_counts']['mxl:invalid_path'], 1)

    def test_budget_failure_retains_not_started_denominator(self):
        task = self.task()
        with patch('omr_agent.delivery.raw_inventory.time.monotonic', side_effect=[0,61,62]):
            with self.assertRaises(TimeoutError):
                task.run(self.base/'out')
        result = json.loads((self.base/'out/result.json').read_bytes())
        self.assertEqual(result['state'], 'STOP_BUDGET')
        self.assertEqual(result['not_started_rows'], 2)


if __name__ == '__main__':
    unittest.main()
