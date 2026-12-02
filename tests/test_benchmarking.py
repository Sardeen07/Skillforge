"""Benchmark tooling: the A/B report's statistics, the baseline arm, and the task manifest."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'forge'))
import ab  # noqa: E402
import ab_report  # noqa: E402


def row(arm, task, ok, cost=0.1, tokens=1000, delivered=None, status='ok'):
    return dict(arm=arm, task=f'/x/{task}', status=status, score='3/3' if ok else '1/3', cost=cost,
                input_tokens=tokens, output_tokens=0, cache_read=0, cache_write=0, turns=4,
                elapsed_seconds=10, delivered_rules=delivered)


class Statistics(unittest.TestCase):
    def test_wilson_interval(self):
        lo, hi = ab_report.wilson(11, 15)
        self.assertAlmostEqual(lo, 0.48, places=2)
        self.assertAlmostEqual(hi, 0.89, places=2)
        lo, hi = ab_report.wilson(0, 15)
        self.assertEqual(lo, 0.0)
        self.assertLess(hi, 0.25)

    def test_harness_errors_are_excluded_from_rates(self):
        rows = [row('a', 't', True), row('a', 't', False), row('a', 't', False, status='harness_error')]
        s = ab_report.summarize(rows, {})
        self.assertEqual((s['valid'], s['attempts'], s['errors'], s['completed']), (2, 3, 1, 1))
        self.assertAlmostEqual(s['completion'], 0.5)

    def test_permutation_sees_no_effect_when_arms_are_equal(self):
        a = [row('a', f't{i}', i % 2 == 0) for i in range(10)]
        b = [row('b', f't{i}', i % 2 == 0) for i in range(10)]
        self.assertGreater(ab_report.permutation_p(a, b, iters=2000), 0.5)

    def test_permutation_detects_a_consistent_effect(self):
        a = [row('a', f't{i}', True) for i in range(8) for _ in range(5)]
        b = [row('b', f't{i}', False) for i in range(8) for _ in range(5)]
        self.assertLess(ab_report.permutation_p(a, b, iters=2000), 0.01)

    def test_tasks_every_arm_solves_carry_no_evidence(self):
        a = [row('a', 'easy', True) for _ in range(5)]
        b = [row('b', 'easy', True) for _ in range(5)]
        self.assertEqual(ab_report.permutation_p(a, b, iters=500), 1.0)

    def test_bootstrap_interval_contains_the_point_estimate(self):
        a = [row('a', f't{i}', True, cost=0.2) for i in range(6) for _ in range(3)]
        b = [row('b', f't{i}', i < 3, cost=0.1) for i in range(6) for _ in range(3)]
        d, (lo, hi) = ab_report.bootstrap_diff(a, b, lambda r: float(ab_report.completed(r)), iters=500)
        self.assertAlmostEqual(d, 0.5)
        self.assertLessEqual(lo, d)
        self.assertGreaterEqual(hi, d)

    def test_retrieval_metrics_only_for_hook_arms(self):
        needs = [['security/path-traversal']]
        hooked = dict(row('sf-hook', 't', True, delivered=['security/path-traversal', 'x/y']))
        native = dict(row('native', 't', True, delivered=[]))
        self.assertEqual(ab_report.retrieval(hooked, needs), (1.0, 1, 2))
        self.assertIsNone(ab_report.retrieval(native, needs))

    def test_report_runs_on_recorded_evidence(self):
        rows = json.loads((ROOT / 'docs/evidence/ab-compare-3-2026-11-18.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'r.jsonl'
            path.write_text('\n'.join(json.dumps(r) for r in rows) + '\n', encoding='utf-8')
            out = Path(tmp) / 'r.json'
            proc = subprocess.run([sys.executable, str(ROOT / 'forge/ab_report.py'), str(path), '--reference',
                                   'native', '--json', str(out)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual(data['arms']['sf-hook']['completed'], 11)
        self.assertEqual(data['arms']['native']['completed'], 5)


class BaselineArm(unittest.TestCase):
    def test_needs_a_ref(self):
        proc = subprocess.run([sys.executable, str(ROOT / 'forge/ab.py'), '--dry-run', '--arms', 'sf-hook-base',
                               '--task', str(ROOT / 'benchmarks/tasks/roman-numerals')],
                              capture_output=True, text=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('--baseline-ref', proc.stderr)

    def test_extracts_the_committed_plugin(self):
        try:
            ref = ab.resolve_ref('HEAD')
        except ValueError:
            self.skipTest('not a git checkout')
        with tempfile.TemporaryDirectory() as tmp:
            plugin = ab.baseline_plugin(Path(tmp), ref)
            self.assertTrue((plugin / 'skills/skillforge/scripts/retrieval.py').exists())
            self.assertTrue((plugin / 'hooks').is_dir())

    def test_experiment_switches_do_not_leak_into_arms(self):
        for name in ('SKILLFORGE_MODE', 'SKILLFORGE_SUPPORT', 'SKILLFORGE_CACHE_DIR', 'SKILLFORGE_FILE_SIGNAL'):
            self.assertIn(name, ab.SWITCHES)

    def test_hook_latency_is_read_from_the_log(self):
        log = '\n'.join([json.dumps({'source': 'hook', 'elapsed_ms': 80.5}), 'not json',
                         json.dumps({'source': 'cli', 'elapsed_ms': 5}), json.dumps({'source': 'hook'})])
        self.assertEqual(ab.hook_latency(log), [80.5])


class Manifest(unittest.TestCase):
    def test_every_task_is_described(self):
        meta = json.loads((ROOT / 'benchmarks/tasks/manifest.json').read_text(encoding='utf-8'))['tasks']
        tasks = {d.name for d in (ROOT / 'benchmarks/tasks').iterdir() if (d / 'task.txt').exists()}
        self.assertEqual(tasks, set(meta))
        for name, info in meta.items():
            self.assertIn(info['difficulty'], ('easy', 'easy?', 'medium', 'hard', 'unknown'), name)
            self.assertIn(info['kind'], ('single', 'multi', 'trap', 'adversarial', 'unrelated'), name)

    def test_new_tasks_cover_the_required_kinds(self):
        meta = json.loads((ROOT / 'benchmarks/tasks/manifest.json').read_text(encoding='utf-8'))['tasks']
        self.assertTrue({'adversarial', 'unrelated', 'multi', 'trap'} <= {m['kind'] for m in meta.values()})
        self.assertGreaterEqual(len({m['language'] for m in meta.values()}), 3)

    def test_retrieval_labels_exist_for_new_tasks(self):
        labels = ab_report.labels()
        for name in ('js-bounded-concurrency', 'js-settings-merge', 'orders-endpoint', 'store-day-totals',
                     'roman-numerals'):
            self.assertIn(name, labels)
        self.assertEqual(labels['roman-numerals'], [])


if __name__ == '__main__':
    unittest.main()
