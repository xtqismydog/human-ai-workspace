"""Exercise published work sessions through the same files a reader can open."""

import copy
import re
import unittest
from unittest import mock

if __package__:
    from . import test_review_catalogue as catalogue
else:
    import test_review_catalogue as catalogue

helper = catalogue.helper


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.project = catalogue.CatalogueTests()
        self.project.setUp()
        self.addCleanup(self.project.tearDown)
        self.root = self.project.root
        self.entry = self.root / helper.ENTRY

    def plan(self, session_id, summary, cover=False):
        plan = copy.deepcopy(self.project.plan)
        plan.update(summary=summary, next_action='Review the print proof.')
        if session_id is not None:
            plan['session'] = dict(id=session_id, why='The layout changed.',
                                   how='Check the margins.')
        if cover:
            plan['artifacts'][0].update(artifact_id='cover', label='Jacket', source='cover.md')
        else:
            plan['artifacts'][0]['label'] = 'Field guide'
        return plan

    def test_legacy_rounds_stay_independent_after_a_session_is_added(self):
        for title in ('Notes', 'Illustrations'):
            self.project.apply(self.plan(None, title))
        self.project.apply(self.plan('proof', 'Corrections'))
        result = helper.recall(self.root)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual([s['summary'] for s in result['sessions']],
                         ['Corrections', 'Illustrations', 'Notes'])
        self.assertEqual([len(s['rounds']) for s in result['sessions']], [1, 1, 1])

    def test_reusing_an_id_after_a_different_session_starts_a_new_group(self):
        for sid, title in [('edit', 'Outline'), ('edit', 'Chapters'),
                           ('art', 'Drawings'), ('edit', 'Index')]:
            self.project.apply(self.plan(sid, title))
        sessions = helper.recall(self.root)['sessions']
        self.assertEqual([s['summary'] for s in sessions], ['Index', 'Drawings', 'Chapters'])
        self.assertCountEqual([r['summary'] for r in sessions[-1]['rounds']],
                              ['Outline', 'Chapters'])

    def test_matching_an_earlier_round_returns_its_whole_session(self):
        first = self.plan('layout', 'Widened gutters')
        first['session'].update(why='The binding hides text.', how='Read the center spread.')
        self.project.apply(first)
        self.project.apply(self.plan('layout', 'Added page numbers'))
        self.project.apply(self.plan('press', 'Sent for review', cover=True))
        for query in ('gUtTeR', 'bINdin', 'nter Spr'):
            with self.subTest(query=query):
                found = helper.recall(self.root, query=query, limit=1)['sessions']
                self.assertEqual([s['summary'] for s in found], ['Added page numbers'])
                self.assertCountEqual([r['summary'] for r in found[0]['rounds']],
                                      ['Widened gutters', 'Added page numbers'])

    def test_inherited_files_remain_current_without_polluting_later_search_results(self):
        self.project.apply(self.plan('text', 'Rewrote introduction'))
        self.project.apply(self.plan('art', 'Recolored border', cover=True))
        for query in ('FIELD gu', 'PorT.m'):
            with self.subTest(query=query):
                result = helper.recall(self.root, query=query)
                self.assertEqual([s['summary'] for s in result['sessions']], ['Rewrote introduction'])
        current = helper.recall(self.root)['current']
        self.assertCountEqual([item['label'] for item in current], ['Field guide', 'Jacket'])
        for item in current:
            target = self.root / item['target']
            self.assertTrue(target.is_file())
            self.assertIn(target.resolve(), self.project.local_links(self.entry))

    def test_date_search_uses_the_recorded_utc_day(self):
        published = self.project.apply(self.plan('map', 'Foldout map'))
        day = self.project.manifest(published)['created_at_utc'][:10]
        self.assertEqual([s['summary'] for s in helper.recall(self.root, query=day)['sessions']],
                         ['Foldout map'])
        self.assertEqual(helper.recall(self.root, query='No such topic')['sessions'], [])

    def test_recall_is_read_only_before_and_after_publication(self):
        for populated in (False, True):
            if populated:
                self.project.apply(self.plan('read', 'Reader feedback'))
            before = self.project.snapshot()
            paths = set(self.root.rglob('*'))
            result = helper.recall(self.root)
            self.assertIs(result['mutations'], False)
            self.assertEqual(len(result['sessions']), int(populated))
            self.assertEqual(set(self.root.rglob('*')), paths)
            self.assertEqual(self.project.snapshot(), before)

    def test_invalid_session_fields_do_not_replace_the_entry(self):
        self.project.apply(self.plan('intro', 'Preface'))
        before = self.project.snapshot()
        for field in ('id', 'why', 'how'):
            for value in (None, '   '):
                with self.subTest(field=field, value=value):
                    bad = self.plan('proof', 'Proof')
                    if value is None:
                        del bad['session'][field]
                    else:
                        bad['session'][field] = value
                    with self.assertRaises(helper.WorkspaceError):
                        self.project.apply(bad)
        self.assertEqual(self.project.snapshot(), before)

    def test_times_require_a_pair_and_chronological_timezone_aware_instants(self):
        start = '2025-05-04T09:00:00+02:00'
        end = '2025-05-04T07:30:00Z'
        valid = self.plan('proof', 'Margin review')
        valid['session'].update(started_at=start, ended_at=end)
        self.project.apply(valid)
        before = self.project.snapshot()
        for times in ({'started_at': start}, {'ended_at': end},
                      {'started_at': end, 'ended_at': start},
                      {'started_at': '2025-05-04T07:00:00', 'ended_at': end},
                      {'started_at': start, 'ended_at': '2025-05-04T10:00:00'}):
            with self.subTest(times=times):
                invalid = self.plan('proof', 'Altered margins')
                invalid['session'].update(times)
                with self.assertRaises(helper.WorkspaceError):
                    self.project.apply(invalid)
        self.assertEqual(self.project.snapshot(), before)

    def test_latest_three_sessions_are_visible_and_every_round_has_a_direct_link(self):
        for sid, title in [('a', 'Sketches'), ('b', 'Maps'), ('c', 'Captions'),
                           ('d', 'Footnotes'), ('d', 'Bibliography')]:
            self.project.apply(self.plan(sid, title))
        text = self.entry.read_text(encoding='utf-8')
        visible = re.sub(r'<details[^>]*>\s*(<summary>.*?</summary>)?.*?</details>',
                         r'\1', text, flags=re.DOTALL | re.IGNORECASE)
        for title in ('Maps', 'Captions', 'Bibliography'):
            self.assertIn(title, visible)
        links = self.project.local_links(self.entry)
        sessions = helper.recall(self.root)['sessions']
        pages = {(self.root / r['page']).resolve() for s in sessions for r in s['rounds']}
        self.assertEqual(len(pages), 5)
        for page in pages:
            self.assertIn(page, links)
            self.assertTrue(page.is_file())
        latest = helper.recall(self.root, limit=1)['sessions']
        self.assertEqual(len(latest), 1)
        self.assertEqual(len(latest[0]['rounds']), 2)

    def test_english_review_explains_the_change_and_the_verification_limit(self):
        plan = self.plan('print', 'Adjusted margins')
        plan['language'] = 'en'
        plan['verification'].update(status='partial', limit='No physical print yet.')
        self.project.apply(plan)
        text = self.entry.read_text(encoding='utf-8')
        for detail in (plan['session']['why'], plan['summary'], plan['session']['how'],
                       plan['verification']['limit']):
            self.assertIn(detail, text)
        self.assertNotRegex(text, r'[\u4e00-\u9fff]')

    def test_failed_switch_does_not_appear_in_recall_or_split_a_session(self):
        self.project.apply(self.plan('edit', 'First pass'))
        with mock.patch.object(helper.os, 'replace', side_effect=OSError('switch failed')):
            with self.assertRaises(helper.WorkspaceError):
                self.project.apply(self.plan('other', 'Rejected sketch', cover=True))
        self.project.apply(self.plan('edit', 'Second pass'))
        result = helper.recall(self.root)
        self.assertEqual(len(result['sessions']), 1)
        self.assertCountEqual([r['summary'] for r in result['sessions'][0]['rounds']],
                              ['First pass', 'Second pass'])
        self.assertEqual([item['label'] for item in result['current']], ['Field guide'])
        self.assertEqual(helper.recall(self.root, query='Rejected sketch')['sessions'], [])


if __name__ == '__main__':
    unittest.main()
