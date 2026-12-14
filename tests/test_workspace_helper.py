import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from unittest import mock

HELPER = Path(__file__).resolve().parents[1] / 'skills/human-ai-workspace/scripts/workspace_helper.py'
SPEC = importlib.util.spec_from_file_location('workspace_helper', HELPER)
helper = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helper)


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='human-ai-workspace-test-')
        self.root = Path(self.temp.name) / '中文项目'
        self.root.mkdir()
        (self.root / 'result.bin').write_bytes(bytes(range(256)) * 8192)
        (self.root / 'checks.json').write_text('{"tests":"passed"}', encoding='utf-8')
        self.plan = {'task_id': 'monthly', 'summary': '十一月月报',
                     'verification': {'status': 'passed', 'evidence': ['checks.json']},
                     'artifacts': [{'source': 'result.bin', 'label': '主产物', 'delivery': 'link'}],
                     'next_action': '请检查当前产物'}

    def tearDown(self):
        self.temp.cleanup()

    def files(self):
        return {str(p.relative_to(self.root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.rglob('*') if p.is_file()}

    def apply(self, plan=None, hashes=False):
        return helper.publish(self.root, plan or self.plan, apply=True, hash_files=hashes)

    def directory_link(self, link, outside):
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            if os.name != 'nt':
                self.skipTest('Directory symlinks unavailable: ' + str(exc))
            # Windows junctions do not require symbolic-link privilege. Both
            # endpoints are disposable fixtures inside this test's temp folder.
            env = dict(os.environ, HAW_TEST_LINK=str(link), HAW_TEST_TARGET=str(outside))
            result = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                                     'New-Item -ItemType Junction -Path $env:HAW_TEST_LINK -Target $env:HAW_TEST_TARGET -ErrorAction Stop | Out-Null'],
                                    env=env, capture_output=True, text=True)
            if result.returncode:
                self.skipTest('Neither directory symlinks nor junctions are available')

    def entry(self):
        return (self.root / helper.ENTRY).read_bytes()

    def test_audit_and_dry_run_have_no_side_effects(self):
        before = self.files()
        self.assertEqual(helper.audit(self.root)['status'], 'no_entry')
        self.assertEqual(helper.publish(self.root, self.plan)['status'], 'dry_run')
        self.assertEqual(before, self.files())
        self.assertFalse((self.root / 'review').exists())

    def test_link_does_not_duplicate_large_file(self):
        self.apply()
        self.assertEqual(list(self.root.rglob('*.bin')), [self.root / 'result.bin'])
        self.assertEqual(helper.audit(self.root)['status'], 'ok')
        result = helper.audit(self.root, hash_files=True)
        self.assertTrue(any('Digest not recorded' in warning for warning in result['warnings']))
        self.assertFalse(result['errors'])

    def test_copy_digest_matches_and_audits(self):
        plan = copy.deepcopy(self.plan)
        plan['artifacts'][0]['delivery'] = 'copy'
        result = self.apply(plan)
        manifest = json.loads((self.root / result['manifest']).read_text(encoding='utf-8'))
        artifact = manifest['artifacts'][0]
        self.assertEqual((self.root / artifact['source']).read_bytes(), (self.root / artifact['published']).read_bytes())
        self.assertEqual(helper.audit(self.root, hash_files=True)['status'], 'ok')

    def test_unknown_memo_is_preserved_across_publications(self):
        current = self.root / 'review/current'
        current.mkdir(parents=True)
        memo = current / '用户便笺.md'
        memo.write_bytes(b'user-owned memo')
        self.apply()
        old = self.entry()
        self.apply()
        self.assertEqual(memo.read_bytes(), b'user-owned memo')
        backups = list((self.root / helper.HISTORY).rglob('previous_entry.raw.txt'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), old)
        self.assertTrue(any(x['path'].endswith('用户便笺.md') and x['action'] == 'preserve'
                            for x in helper.audit(self.root)['unmanaged_current']))

    def test_unmanaged_entry_is_not_taken_over(self):
        current = self.root / helper.ENTRY
        current.parent.mkdir(parents=True)
        current.write_bytes(b'Human-created current entry')
        before = self.files()
        with self.assertRaisesRegex(helper.WorkspaceError, 'unmanaged'):
            self.apply()
        self.assertEqual(before, self.files())
        self.assertEqual(helper.audit(self.root)['status'], 'unmanaged_entry')

    def test_failed_verification_or_missing_artifact_leaves_old_entry(self):
        self.apply()
        old = self.entry()
        failed = copy.deepcopy(self.plan)
        failed['verification']['status'] = 'failed'
        missing = copy.deepcopy(self.plan)
        missing['artifacts'][0]['source'] = 'missing.bin'
        for plan in (failed, missing):
            with self.assertRaises(helper.WorkspaceError):
                self.apply(plan)
            self.assertEqual(self.entry(), old)

    def test_passed_requires_actual_evidence_path(self):
        for evidence in ([], ['missing-evidence.json']):
            plan = copy.deepcopy(self.plan)
            plan['verification']['evidence'] = evidence
            with self.assertRaises(helper.WorkspaceError):
                self.apply(plan)
        self.assertFalse((self.root / 'review').exists())

    def test_other_task_cannot_overwrite_current(self):
        self.apply()
        old = self.entry()
        different = dict(self.plan, task_id='another-task')
        with self.assertRaisesRegex(helper.WorkspaceError, 'scope conflict'):
            self.apply(different)
        self.assertEqual(self.entry(), old)

    def test_current_entry_cannot_be_artifact_or_evidence(self):
        self.apply()
        old = self.entry()
        for source in (helper.ENTRY, 'review/current/./ACCEPTANCE_NOTE.md'):
            for field in ('artifact', 'evidence'):
                with self.subTest(source=source, field=field):
                    plan = copy.deepcopy(self.plan)
                    if field == 'artifact':
                        plan['artifacts'][0]['source'] = source
                    else:
                        plan['verification']['evidence'] = [source]
                    with self.assertRaisesRegex(helper.WorkspaceError, 'Entry/lock cannot be used'):
                        self.apply(plan)
                    self.assertEqual(self.entry(), old)

    def test_lock_cannot_be_artifact_or_evidence(self):
        self.apply()
        old = self.entry()
        lock = self.root / helper.LOCK
        lock.write_bytes(b'existing lock owner')
        for field in ('artifact', 'evidence'):
            plan = copy.deepcopy(self.plan)
            if field == 'artifact':
                plan['artifacts'][0]['source'] = helper.LOCK
            else:
                plan['verification']['evidence'] = [helper.LOCK]
            with self.assertRaisesRegex(helper.WorkspaceError, 'Entry/lock cannot be used'):
                self.apply(plan)
            self.assertEqual(self.entry(), old)
            self.assertEqual(lock.read_bytes(), b'existing lock owner')

    def test_parent_and_absolute_path_escape_rejected(self):
        for path in ('../outside.bin', str(self.root / 'result.bin'), 'C:/outside.bin'):
            plan = copy.deepcopy(self.plan)
            plan['artifacts'][0]['source'] = path
            with self.assertRaises(helper.WorkspaceError):
                self.apply(plan)
        self.assertFalse((self.root / 'review').exists())

    def test_directory_link_escape_rejected(self):
        outside = Path(self.temp.name) / 'outside'
        outside.mkdir()
        (outside / 'outside.bin').write_bytes(b'outside data')
        link = self.root / 'escape'
        self.directory_link(link, outside)
        plan = copy.deepcopy(self.plan)
        plan['artifacts'][0]['source'] = 'escape/outside.bin'
        with self.assertRaisesRegex(helper.WorkspaceError, 'escapes'):
            self.apply(plan)
        self.assertEqual((outside / 'outside.bin').read_bytes(), b'outside data')

    def test_output_directory_escape_rejected(self):
        outside = Path(self.temp.name) / 'outside'
        outside.mkdir()
        link = self.root / 'review'
        self.directory_link(link, outside)
        with self.assertRaisesRegex(helper.WorkspaceError, 'escapes'):
            self.apply()
        self.assertEqual(list(outside.iterdir()), [])

    def test_existing_lock_is_neither_overwritten_nor_removed(self):
        self.apply()
        old = self.entry()
        lock = self.root / helper.LOCK
        lock.write_bytes(b'another publisher')
        with self.assertRaisesRegex(helper.WorkspaceError, 'lock exists'):
            self.apply()
        self.assertEqual(lock.read_bytes(), b'another publisher')
        self.assertEqual(self.entry(), old)

    def test_switch_failure_preserves_current_and_releases_own_lock(self):
        self.apply()
        old = self.entry()
        with mock.patch.object(helper.os, 'replace', side_effect=OSError('injected entry-switch failure')):
            with self.assertRaisesRegex(helper.WorkspaceError, 'injected'):
                self.apply()
        self.assertEqual(self.entry(), old)
        self.assertFalse((self.root / helper.LOCK).exists())
        self.assertTrue(list((self.root / 'review/current').glob('*.tmp')))

    def test_current_changed_during_copy_is_not_overwritten(self):
        self.apply()
        replacement = b'Concurrent human edit'
        real_copy = helper.shutil.copyfile
        def concurrent_copy(source, destination):
            result = real_copy(source, destination)
            (self.root / helper.ENTRY).write_bytes(replacement)
            return result
        plan = copy.deepcopy(self.plan)
        plan['artifacts'][0]['delivery'] = 'copy'
        with mock.patch.object(helper.shutil, 'copyfile', side_effect=concurrent_copy):
            with self.assertRaisesRegex(helper.WorkspaceError, 'changed before switch'):
                self.apply(plan)
        self.assertEqual(self.entry(), replacement)

    def test_earlier_link_changed_during_later_copy_leaves_old_entry(self):
        self.apply()
        old = self.entry()
        linked = self.root / 'other.txt'
        linked.write_text('original', encoding='utf-8')
        real_copy = helper.shutil.copyfile
        def changing_copy(source, destination):
            result = real_copy(source, destination)
            if Path(destination).name.endswith('result.bin'):
                linked.write_text('changed during later copy', encoding='utf-8')
            return result
        plan = copy.deepcopy(self.plan)
        plan['artifacts'] = [{'source': 'other.txt', 'label': '链接', 'delivery': 'link'},
                             {'source': 'result.bin', 'label': '副本', 'delivery': 'copy'}]
        with mock.patch.object(helper.shutil, 'copyfile', side_effect=changing_copy):
            with self.assertRaisesRegex(helper.WorkspaceError, 'changed before publication'):
                self.apply(plan)
        self.assertEqual(self.entry(), old)

    def test_current_changed_during_temp_write_is_not_overwritten(self):
        self.apply()
        replacement = b'External edit while temporary entry was being written'
        real_fsync = helper.os.fsync
        def concurrent_fsync(descriptor):
            result = real_fsync(descriptor)
            (self.root / helper.ENTRY).write_bytes(replacement)
            return result
        with mock.patch.object(helper.os, 'fsync', side_effect=concurrent_fsync):
            with self.assertRaisesRegex(helper.WorkspaceError, 'changed before final switch'):
                self.apply()
        self.assertEqual(self.entry(), replacement)
        self.assertFalse((self.root / helper.LOCK).exists())

    def test_hash_audit_detects_same_size_same_mtime_tampering(self):
        self.apply(hashes=True)
        target = self.root / 'result.bin'
        before = target.stat()
        original = target.read_bytes()
        target.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
        self.assertEqual(helper.audit(self.root)['status'], 'ok')
        checked = helper.audit(self.root, hash_files=True)
        self.assertEqual(checked['status'], 'issues')
        self.assertTrue(any('digest mismatch' in error for error in checked['errors']))

    def test_hash_audit_downgrades_unchanged_source_touch_to_warning(self):
        self.apply(hashes=True)
        target = self.root / 'result.bin'
        before = target.stat()
        os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))
        self.assertEqual(helper.audit(self.root)['status'], 'issues')
        checked = helper.audit(self.root, hash_files=True)
        self.assertEqual(checked['status'], 'ok')
        self.assertFalse(checked['errors'])
        self.assertTrue(any('Source metadata changed' in warning and 'digest still matches' in warning
                            for warning in checked['warnings']))

    def test_hash_audit_downgrades_unchanged_evidence_touch_to_warning(self):
        self.apply(hashes=True)
        target = self.root / 'checks.json'
        before = target.stat()
        os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))
        self.assertEqual(helper.audit(self.root)['status'], 'issues')
        checked = helper.audit(self.root, hash_files=True)
        self.assertEqual(checked['status'], 'ok')
        self.assertFalse(checked['errors'])
        self.assertTrue(any('checks.json' in warning and 'digest still matches' in warning
                            for warning in checked['warnings']))

    def test_hash_audit_treats_copy_and_source_touches_consistently(self):
        plan = copy.deepcopy(self.plan)
        plan['artifacts'][0]['delivery'] = 'copy'
        for which in ('source', 'published'):
            with self.subTest(which=which):
                published = self.apply(plan)
                manifest = json.loads((self.root / published['manifest']).read_text(encoding='utf-8'))
                record = manifest['artifacts'][0]
                target = self.root / record[which]
                before = target.stat()
                os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))
                self.assertEqual(helper.audit(self.root)['status'], 'issues')
                checked = helper.audit(self.root, hash_files=True)
                self.assertEqual(checked['status'], 'ok')
                self.assertFalse(checked['errors'])
                self.assertTrue(any('metadata changed' in warning and 'digest still matches' in warning
                                    for warning in checked['warnings']))

    def test_hash_audit_detects_same_stat_review_copy_tampering(self):
        plan = copy.deepcopy(self.plan)
        plan['artifacts'][0]['delivery'] = 'copy'
        published = self.apply(plan)
        manifest = json.loads((self.root / published['manifest']).read_text(encoding='utf-8'))
        target = self.root / manifest['artifacts'][0]['published']
        before = target.stat()
        original = target.read_bytes()
        target.write_bytes(bytes([original[0] ^ 1]) + original[1:])
        os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
        self.assertEqual(helper.audit(self.root)['status'], 'ok')
        checked = helper.audit(self.root, hash_files=True)
        self.assertEqual(checked['status'], 'issues')
        self.assertTrue(any('Review copy content digest mismatch' in error for error in checked['errors']))

    def test_manifest_tampering_is_detected(self):
        published = self.apply()
        target = self.root / published['manifest']
        target.write_bytes(target.read_bytes() + b' ')
        self.assertEqual(helper.audit(self.root)['status'], 'issues')
        with self.assertRaisesRegex(helper.WorkspaceError, 'digest mismatch'):
            self.apply()

    def test_corrupt_metadata_shapes_return_issues_without_traceback(self):
        published = self.apply()
        entry = self.root / helper.ENTRY
        original_entry = entry.read_text(encoding='utf-8')
        first, body = original_entry.split('\n', 1)
        meta = json.loads(first[len(helper.MARKER):-4])
        manifest_path = self.root / published['manifest']
        original_manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        entry.write_text(helper.MARKER + '[] -->\n' + body, encoding='utf-8')
        self.assertEqual(helper.audit(self.root)['status'], 'issues')
        bad_records = [[], dict(original_manifest, verification=[]),
                       dict(original_manifest, artifacts=[None]),
                       dict(original_manifest, verification={'status': 'passed', 'evidence': None})]
        for malformed in bad_records:
            with self.subTest(malformed=malformed):
                manifest_path.write_text(json.dumps(malformed), encoding='utf-8')
                updated = dict(meta, manifest_sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest())
                entry.write_text(helper.MARKER + json.dumps(updated) + ' -->\n' + body, encoding='utf-8')
                checked = helper.audit(self.root)
                self.assertEqual(checked['status'], 'issues')
                self.assertTrue(checked['errors'])


if __name__ == '__main__':
    unittest.main()
