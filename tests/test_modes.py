"""Library modes beyond coding: per-mode evidence bar, hook mode switch, loader hygiene."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'plugin/skills/skillforge/scripts'
sys.path.insert(0, str(SCRIPTS))
import retrieval  # noqa: E402
from delivery import build_brief, library  # noqa: E402
from retrieval import load_rules, section_title  # noqa: E402

LIB = ROOT / 'plugin/library'
INDEX = json.loads((LIB / 'index.json').read_text(encoding='utf-8'))


class Modes(unittest.TestCase):
    def test_every_mode_has_a_core_and_rules(self):
        for mode, cfg in INDEX['modes'].items():
            _, rules = library(INDEX, LIB, mode)
            self.assertTrue(rules, mode)
            self.assertIn(cfg['core'], {m['name'] for m in INDEX['modules'] if m['kind'] == 'core'})

    def test_modes_do_not_share_rules(self):
        seen = {}
        for mode in INDEX['modes']:
            for r in load_rules(INDEX, LIB, mode):
                self.assertNotIn(r['id'], seen, f"{r['id']} in {mode} and {seen.get(r['id'])}")
                seen[r['id']] = mode

    def test_mode_min_score_reaches_ranking(self):
        prompt = ['write a handoff note so another agent can resume this session']
        _, _, log = build_brief(INDEX, LIB, 'workflow', prompt, split=True)
        delivered = [u['id'] for u in log['units'][1:] if u['result'] == 'delivered']
        self.assertTrue(any(d.startswith('handoff/') for d in delivered), delivered)
        with unittest.mock.patch.dict(os.environ, {'SKILLFORGE_MIN_SCORE': '50'}):
            _, _, log = build_brief(INDEX, LIB, 'workflow', prompt, split=True)
        self.assertEqual([u for u in log['units'][1:] if u['result'] == 'delivered'], [])

    def test_unrelated_prompt_abstains_in_new_modes(self):
        for mode in ('workflow', 'founder', 'design'):
            _, _, log = build_brief(INDEX, LIB, mode, ["what's the weather tomorrow"], split=True)
            self.assertEqual([u['id'] for u in log['units'][1:] if u['result'] == 'delivered'], [], mode)


class Loader(unittest.TestCase):
    def test_long_merged_titles_are_capped(self):
        title = section_title('Guide', [f'Heading number {i}' for i in range(40)])
        self.assertLessEqual(len(title), 180)
        self.assertIn('Heading number 0', title)
        self.assertIn('(+39 more)', title)
        self.assertEqual(section_title('Guide', ['A', 'B']), 'Guide: A; B')

    def test_duplicate_sections_and_same_named_docs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            body = 'Shared section text that two upstream skills repeat word for word. ' * 3
            for name in ('one', 'two'):
                folder = root / 'modules' / name
                (folder / 'a').mkdir(parents=True)
                (folder / 'b').mkdir()
                (folder / 'MODULE.md').write_text(f'# Guide\n\n## Shared\n{body}\n')
                for sub in ('a', 'b'):
                    (folder / sub / 'SKILL.md').write_text(f'# {sub}\n\n## Part\n{name} {sub} ' + 'x ' * 80)
            index = {'modules': [dict(name=n, kind='module', status='provisional', mode='m', applies=['x', 'y'],
                                      path=f'modules/{n}/MODULE.md',
                                      references=[f'modules/{n}/a/SKILL.md', f'modules/{n}/b/SKILL.md'])
                                 for n in ('one', 'two')]}
            ids = [r['id'] for r in load_rules(index, root)]
        self.assertIn('one/shared', ids)
        self.assertNotIn('two/shared', ids)  # exact copy of one/shared
        self.assertIn('one/a-skill#part', ids)
        self.assertIn('one/b-skill#part', ids)
        self.assertEqual(len(ids), len(set(ids)))


class HookMode(unittest.TestCase):
    def run_hook(self, env, prompt):
        payload = json.dumps({'hook_event_name': 'UserPromptSubmit', 'session_id': 'modes',
                              'cwd': tempfile.gettempdir(), 'prompt': prompt}).encode()
        with tempfile.TemporaryDirectory() as d:
            full = {**os.environ, 'SKILLFORGE_LOG': str(Path(d) / 'log'), 'SKILLFORGE_STATE_DIR': d,
                    'SKILLFORGE_HOOK': 'brief', **env}
            r = subprocess.run([sys.executable, str(SCRIPTS / 'hook.py')], input=payload, capture_output=True,
                               env=full, timeout=120)
            log = (Path(d) / 'log').read_text() if (Path(d) / 'log').exists() else ''
        self.assertEqual(r.returncode, 0)
        out = r.stdout.decode().strip()
        return (json.loads(out)['hookSpecificOutput']['additionalContext'] if out else ''), log

    def test_mode_switch(self):
        text, _ = self.run_hook({'SKILLFORGE_MODE': 'founder'}, 'write a pitch deck for investors')
        self.assertIn('# SkillForge brief: founder', text)
        self.assertIn('pitch-deck', text)

    def test_unknown_mode_is_logged_not_raised(self):
        text, log = self.run_hook({'SKILLFORGE_MODE': 'nope'}, 'write a pitch deck for investors')
        self.assertEqual(text, '')
        self.assertIn("unknown SKILLFORGE_MODE 'nope'", log)


if __name__ == '__main__':
    unittest.main()
