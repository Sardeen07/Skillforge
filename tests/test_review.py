"""Targeted rule review: verdict merging, the sample estimate, and that reviews never
change what the runtime delivers."""
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'forge'))
import review_rules  # noqa: E402
import rule_quality  # noqa: E402


class Merge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.work = Path(self.tmp.name) / 'w'
        (self.work / 'batches').mkdir(parents=True)
        (self.work / 'verdicts').mkdir()
        items = [dict(id=f'm/r{i}', tier='sample' if i < 6 else 'coding', mode='coding', text='x') for i in range(8)]
        (self.work / 'batches' / 'batch-01.jsonl').write_text('\n'.join(json.dumps(i) for i in items) + '\n')
        (self.work / 'manifest.json').write_text(json.dumps(dict(
            batches=[dict(file='batch-01.jsonl')], unsampled_population=1000)))
        self.out = Path(self.tmp.name) / 'out'
        self.patch = unittest.mock.patch.object(review_rules, 'OUT', self.out)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def write(self, lines):
        (self.work / 'verdicts' / 'batch-01.jsonl').write_text('\n'.join(lines) + '\n')

    def test_merge_validates_and_estimates(self):
        v = lambda i, verdict: json.dumps(dict(id=f'm/r{i}', verdict=verdict, confidence='high', reason='r'))
        self.write([v(0, 'correct'), v(1, 'wrong'), v(2, 'correct'), v(3, 'not-checkable'), v(4, 'vague'),
                    v(5, 'correct'), v(6, 'correct'), 'not json',
                    json.dumps(dict(id='m/unknown', verdict='correct', confidence='high')),
                    json.dumps(dict(id='m/r7', verdict='great', confidence='high'))])
        got, missing, problems = review_rules.merge(self.work, 'tester')
        self.assertEqual(missing, ['m/r7'])
        self.assertEqual(len(problems), 3)
        self.assertEqual(got['m/r1']['reviewer'], 'tester')
        summary = (self.out / 'SUMMARY.md').read_text()
        # 2 problems (wrong, vague) of 5 checkable sampled rules
        self.assertIn('2 of 5 checkable sampled rules had a problem (40.0%', summary)
        self.assertIn('model reviews', summary)


class RuntimeUnaffected(unittest.TestCase):
    def test_runtime_file_ignores_model_reviews(self):
        rows = [dict(id='a/x', action='keep', flags=[], model_review={'verdict': 'harmful'},
                     review_action='remove-candidate'),
                dict(id='a/y', action='remove-candidate', flags=['boilerplate'])]
        index = {'modules': []}
        out = rule_quality.runtime_file(rows, index)
        self.assertNotIn('a/x', out['exclude'])
        self.assertNotIn('a/x', out['demote'])
        self.assertIn('a/y', out['demote'])

    def test_every_verdict_maps_to_an_action(self):
        self.assertEqual(set(rule_quality.REVIEW_ACTION), set(review_rules.VERDICTS))



class AppliedDecisions(unittest.TestCase):
    """The approved review as the runtime sees it (plugin/library/quality.json)."""

    @classmethod
    def setUpClass(cls):
        cls.q = json.loads((ROOT / 'plugin/library/quality.json').read_text(encoding='utf-8'))
        cls.d = json.loads((ROOT / 'forge/curation/review/decisions.json').read_text(encoding='utf-8'))

    def test_decisions_record_the_approval(self):
        self.assertIn('Yes, apply them', self.d['approved_by'])
        self.assertEqual(self.q['review']['applied_on'], self.d['applied_on'])

    def test_harmful_rules_are_excluded(self):
        for rid in ('anti-ui-slop/uizze-reference-policy#overview', 'learn-codebase/note-for-reviewers'):
            self.assertIn(rid, self.q['exclude'])

    def test_errata_only_for_rules_whose_text_was_not_fixed(self):
        fixed = {k for k, v in self.d['decisions'].items() if v['action'] == 'fixed-in-place'}
        self.assertEqual(len(fixed), 6)
        self.assertFalse(fixed & set(self.q['errata']))
        self.assertIn('systematic-debugging/phase-1-root-cause-investigation', self.q['errata'])

    def test_correction_is_appended_to_delivered_text(self):
        sys.path.insert(0, str(ROOT / 'plugin/skills/skillforge/scripts'))
        from delivery import get_rules  # noqa: E402
        index = json.loads((ROOT / 'plugin/library/index.json').read_text(encoding='utf-8'))
        text, missing = get_rules(index, ROOT / 'plugin/library', 'coding',
                                  ['systematic-debugging/phase-1-root-cause-investigation'])
        self.assertEqual(missing, [])
        self.assertIn('**SkillForge correction (', text)
        self.assertLess(text.index('${IDENTITY:+SET}${IDENTITY:-UNSET}'), text.index('SkillForge correction'),
                        'the original wording is kept and the correction follows it')

    def test_authored_fix_is_in_the_source(self):
        text = (ROOT / 'plugin/library/modules/python/RULES.md').read_text(encoding='utf-8')
        self.assertIn('officially supported but optional since 3.14', text)
        self.assertNotIn('Free-threaded 3.13 builds are experimental; do not assume them.', text)


if __name__ == '__main__':
    unittest.main()
