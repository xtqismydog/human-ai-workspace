import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock
from urllib.parse import unquote

HELPER = Path(__file__).resolve().parents[1] / 'skills/human-ai-workspace/scripts/workspace_helper.py'
SPEC = importlib.util.spec_from_file_location('review_catalogue_helper', HELPER)
helper = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helper)


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='review-catalogue-')
        self.root = Path(self.temp.name) / '中文项目'
        self.root.mkdir()
        (self.root / 'report.md').write_text('First report\n', encoding='utf-8')
        (self.root / 'cover.md').write_text('Cover directions\n', encoding='utf-8')
        (self.root / 'checks.json').write_text('{"checks":"first"}', encoding='utf-8')
        self.plan = {'task_id': 'project', 'summary': '主报告',
                     'verification': {'status': 'passed', 'evidence': ['checks.json']},
                     'artifacts': [{'artifact_id': 'report', 'source': 'report.md',
                                    'label': '主报告', 'delivery': 'link'}],
                     'next_action': '人工复核'}

    def tearDown(self):
        self.temp.cleanup()

    def apply(self, plan=None):
        return helper.publish(self.root, plan or self.plan, apply=True)

    def manifest(self, result):
        return json.loads((self.root / result['manifest']).read_text(encoding='utf-8'))

    def snapshot(self):
        return {str(p.relative_to(self.root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.rglob('*') if p.is_file()}

    def local_links(self, page):
        return [(page.parent / unquote(link)).resolve()
                for link in re.findall(r'\]\(([^)]+)\)', page.read_text(encoding='utf-8'))
                if '://' not in link and not link.startswith('#')]

    def test_related_material_does_not_hide_main_result(self):
        first = self.apply()
        cover = copy.deepcopy(self.plan)
        cover.update(summary='只更新配套封面')
        cover['artifacts'] = [{'artifact_id': 'cover', 'source': 'cover.md', 'label': '封面', 'delivery': 'link'}]
        second = self.apply(cover)
        current = (self.root / helper.ENTRY).read_text(encoding='utf-8')
        data = self.manifest(second)
        self.assertEqual({x['artifact_id'] for x in data['artifacts']}, {'report', 'cover'})
        self.assertIn('主报告', current)
        self.assertIn('封面', current)
        self.assertIn('沿用成果', current)
        self.assertTrue((self.root / first['manifest']).is_file())

    def test_stable_id_replaces_only_that_result(self):
        self.apply()
        cover = copy.deepcopy(self.plan)
        cover['artifacts'] = [{'artifact_id': 'cover', 'source': 'cover.md', 'label': '封面', 'delivery': 'link'}]
        self.apply(cover)
        (self.root / 'report-v2.md').write_text('Second report\n', encoding='utf-8')
        changed = copy.deepcopy(self.plan)
        changed['artifacts'][0]['source'] = 'report-v2.md'
        latest = self.manifest(self.apply(changed))
        self.assertEqual(len(latest['artifacts']), 2)
        by_id = {x['artifact_id']: x for x in latest['artifacts']}
        self.assertEqual(by_id['report']['source'], 'report-v2.md')
        self.assertEqual(by_id['cover']['source'], 'cover.md')

    def test_fallback_identity_uses_normalized_source(self):
        plan = copy.deepcopy(self.plan)
        plan['artifacts'][0].pop('artifact_id')
        self.apply(plan)
        plan['artifacts'][0]['source'] = './report.md'
        result = self.apply(plan)
        self.assertEqual(len(self.manifest(result)['artifacts']), 1)
        plan['artifacts'][0]['source'] = 'cover.md'
        result = self.apply(plan)
        self.assertEqual(len(self.manifest(result)['artifacts']), 2)

    def test_history_pages_have_valid_links_at_their_own_depth(self):
        self.apply()
        self.apply()
        pages = list((self.root / helper.HISTORY).rglob('REVIEW.md'))
        self.assertEqual(len(pages), 2)
        self.assertFalse((self.root / 'review/versions').exists())
        for page in pages:
            for target in self.local_links(page):
                self.assertTrue(target.is_file(), str(page) + ' -> ' + str(target))
        for target in self.local_links(self.root / helper.ENTRY):
            self.assertTrue(target.is_file(), str(target))

    def test_small_artifact_and_evidence_survive_in_place_rewrite(self):
        first = self.apply()
        manifest = self.manifest(first)
        item = manifest['artifacts'][0]
        evidence = manifest['verification']['evidence'][0]
        self.assertEqual(item['retention'], 'snapshot')
        self.assertEqual(evidence['retention'], 'snapshot')
        (self.root / 'report.md').write_text('Second report\n', encoding='utf-8')
        (self.root / 'checks.json').write_text('{"checks":"second"}', encoding='utf-8')
        self.apply()
        self.assertEqual((self.root / item['history_path']).read_text(encoding='utf-8'), 'First report\n')
        self.assertEqual((self.root / evidence['history_path']).read_text(encoding='utf-8'), '{"checks":"first"}')
        page = (self.root / first['manifest']).parent / 'REVIEW.md'
        links = self.local_links(page)
        self.assertIn((self.root / item['history_path']).resolve(), links)
        self.assertIn((self.root / evidence['history_path']).resolve(), links)
        self.assertNotIn((self.root / 'report.md').resolve(), links)

    def test_large_default_reference_is_not_copied_or_called_retained(self):
        large = self.root / 'large.bin'
        large.write_bytes(b'x' * (helper.SNAPSHOT_LIMIT + 1))
        plan = copy.deepcopy(self.plan)
        plan['artifacts'] = [{'artifact_id': 'large', 'source': 'large.bin', 'label': '大产物', 'delivery': 'link'}]
        result = self.apply(plan)
        record = self.manifest(result)['artifacts'][0]
        self.assertEqual(record['retention'], 'reference')
        self.assertEqual(list(self.root.rglob('*.bin')), [large])
        page = (self.root / result['manifest']).parent / 'REVIEW.md'
        self.assertIn('未保存旧内容', page.read_text(encoding='utf-8'))
        self.assertNotEqual(record.get('history_sha256'), hashlib.sha256(large.read_bytes()).hexdigest())

    def test_explicit_large_snapshot_is_preserved(self):
        large = self.root / 'large.bin'
        large.write_bytes(b'x' * (helper.SNAPSHOT_LIMIT + 1))
        plan = copy.deepcopy(self.plan)
        plan['artifacts'] = [{'source': 'large.bin', 'label': '明确快照', 'delivery': 'link', 'retention': 'snapshot'}]
        result = self.apply(plan)
        record = self.manifest(result)['artifacts'][0]
        self.assertEqual(record['retention'], 'snapshot')
        self.assertEqual((self.root / record['history_path']).read_bytes(), large.read_bytes())

    def test_failed_staging_is_not_successful_history(self):
        self.apply()
        old = (self.root / helper.ENTRY).read_bytes()
        with mock.patch.object(helper.os, 'replace', side_effect=OSError('injected commit failure')):
            with self.assertRaises(helper.WorkspaceError):
                self.apply()
        self.assertEqual((self.root / helper.ENTRY).read_bytes(), old)
        result = helper.browse(self.root)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(len(result['history']), 1)
        self.assertEqual(len(list((self.root / helper.HISTORY).rglob('manifest.json'))), 1)
        self.assertEqual(len(list((self.root / 'review/.failed').rglob('manifest.json'))), 1)
        self.assertFalse(list((self.root / helper.HISTORY).rglob('FAILED_PUBLICATION.txt')))
        failed = copy.deepcopy(self.plan)
        failed['verification']['status'] = 'failed'
        with self.assertRaises(helper.WorkspaceError):
            self.apply(failed)
        self.assertEqual(len(helper.browse(self.root)['history']), 1)

    def test_browse_is_read_only_and_lists_all_current_and_rounds(self):
        before = self.snapshot()
        self.assertEqual(helper.browse(self.root)['status'], 'no_entry')
        self.assertEqual(self.snapshot(), before)
        self.apply()
        self.apply()
        before = self.snapshot()
        result = helper.browse(self.root)
        self.assertEqual(result['mutations'], False)
        self.assertEqual(len(result['history']), 2)
        self.assertEqual(len(result['current']), 1)
        self.assertEqual(self.snapshot(), before)

    def test_legacy_versions_chain_is_discovered_without_using_broken_body(self):
        # Build authentic legacy manifests/entry pointers, including the old
        # broken relative body. No legacy content snapshot is fabricated.
        entries = []
        previous = None
        for index in (1, 2):
            folder = self.root / 'review/versions/project' / str(index)
            folder.mkdir(parents=True)
            artifact = dict(source='report.md', label='旧报告', delivery='link', published='report.md',
                            **helper._identity(self.root / 'report.md', False))
            manifest = {'schema': helper.SCHEMA, 'project_root': str(self.root), 'task_id': 'project',
                        'created_at_utc': '2026-11-01T00:00:00Z', 'summary': '旧轮次'+str(index),
                        'next_action': '复核', 'verification': {'status': 'passed', 'evidence': []},
                        'artifacts': [artifact]}
            path = folder / 'manifest.json'
            path.write_bytes(helper._json_bytes(manifest))
            meta = {'schema': helper.SCHEMA, 'task_id': 'project', 'manifest': helper._rel(self.root, path),
                    'manifest_sha256': helper._sha(path)}
            raw = (helper.MARKER + json.dumps(meta) + ' -->\n[旧链接](../../report.md)\n').encode('utf-8')
            if previous:
                (folder / 'previous_entry.md').write_bytes(previous)
            entries.append((path, raw))
            previous = raw
        current = self.root / helper.ENTRY
        current.parent.mkdir(parents=True)
        current.write_bytes(previous)
        before = self.snapshot()
        legacy = helper.browse(self.root)
        self.assertEqual(len(legacy['history']), 2)
        self.assertEqual(self.snapshot(), before)
        self.apply()
        catalogue = helper.browse(self.root)
        self.assertEqual(len(catalogue['history']), 3)
        for ref in catalogue['history']:
            self.assertTrue((self.root / ref['page']).is_file())
            for target in self.local_links(self.root / ref['page']):
                self.assertTrue(target.is_file(), str(target))
        for path, _ in entries:
            record = json.loads(path.read_text(encoding='utf-8'))['artifacts'][0]
            self.assertNotIn('history_path', record)

    def test_duplicate_artifact_id_and_invalid_retention_are_rejected(self):
        duplicate = copy.deepcopy(self.plan)
        duplicate['artifacts'].append(dict(duplicate['artifacts'][0], source='cover.md'))
        with self.assertRaisesRegex(helper.WorkspaceError, 'Duplicate artifact'):
            self.apply(duplicate)
        for location in ('artifact', 'evidence'):
            invalid = copy.deepcopy(self.plan)
            target = invalid['artifacts'][0] if location == 'artifact' else invalid['verification']
            target['retention'] = 'pretend-copy'
            with self.assertRaisesRegex(helper.WorkspaceError, 'retention'):
                self.apply(invalid)

    def test_retained_small_result_uses_last_delivery_if_source_changed(self):
        first = self.apply()
        original = self.manifest(first)['artifacts'][0]
        (self.root / 'report.md').write_text('Unpublished later edit\n', encoding='utf-8')
        cover = copy.deepcopy(self.plan)
        cover['artifacts'] = [{'source': 'cover.md', 'label': '封面', 'delivery': 'link'}]
        self.apply(cover)
        entry = self.root / helper.ENTRY
        self.assertIn((self.root / original['history_path']).resolve(), self.local_links(entry))
        self.assertIn('尚未重新交付', entry.read_text(encoding='utf-8'))
        checked = helper.audit(self.root, hash_files=True)
        self.assertEqual(checked['status'], 'ok', checked)
        self.assertTrue(any('Original source changed' in w for w in checked['warnings']))

    def test_retained_snapshot_and_original_evidence_survive_missing_source(self):
        first = self.apply()
        original = self.manifest(first)
        old_evidence = original['verification']['evidence'][0]
        (self.root / 'report.md').unlink()
        (self.root / 'checks.json').write_text('{"checks":"cover only"}', encoding='utf-8')
        cover = copy.deepcopy(self.plan)
        cover['artifacts'] = [{'source': 'cover.md', 'label': '封面', 'delivery': 'link'}]
        self.apply(cover)
        checked = helper.audit(self.root, hash_files=True)
        self.assertEqual(checked['status'], 'ok', checked)
        self.assertTrue(any('Original source is missing' in w for w in checked['warnings']))
        self.assertTrue(any('Original source changed' in w and 'checks.json' in w for w in checked['warnings']))
        # The retained result is still certified only by its original evidence.
        old_snapshot = self.root / old_evidence['history_path']
        old_snapshot.write_text('damaged original evidence', encoding='utf-8')
        checked = helper.audit(self.root, hash_files=True)
        self.assertEqual(checked['status'], 'issues')
        self.assertTrue(any('Delivered snapshot content digest mismatch' in e for e in checked['errors']))

    def test_failed_isolation_failure_has_explicit_marker(self):
        self.apply()
        old = (self.root / helper.ENTRY).read_bytes()
        with mock.patch.object(helper.os, 'replace', side_effect=OSError('injected switch failure')):
            with mock.patch.object(helper.os, 'rename', side_effect=OSError('injected move denial')):
                with self.assertRaisesRegex(helper.WorkspaceError, 'isolation also failed'):
                    self.apply()
        self.assertEqual((self.root / helper.ENTRY).read_bytes(), old)
        markers = list((self.root / helper.HISTORY).rglob('FAILED_PUBLICATION.txt'))
        self.assertEqual(len(markers), 1)
        self.assertIn('FAILED', markers[0].read_text(encoding='utf-8'))
        self.assertEqual(len(helper.browse(self.root)['history']), 1)


if __name__ == '__main__':
    unittest.main()
