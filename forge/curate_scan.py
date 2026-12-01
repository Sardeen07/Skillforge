#!/usr/bin/env python3
"""Turn a scanner run into per-mode curation files for `sf.py import`.

Reads the scanner's JSONL (accepted skills only: permissive license, no scripts, no risk
flags, not a duplicate of the library), assigns each source repository to a mode, drops
copies and tool-specific skills, gives every module a unique name and plain-word `applies`
terms, and adds DESIGN.md collections (single markdown files with no SKILL.md), which the
scanner does not see.

Every module is written with status 'provisional' and `"reviewed": false` in its notes: it
is retrievable in its own mode but has not been read by a person. The coding mode is left
alone, so its measured retrieval numbers do not move.

    python3 forge/curate_scan.py forge/curation/scans/2026-11-30.jsonl
"""
import argparse, json, re, subprocess, sys, tempfile
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'forge'))
from scan import risk_flags, normalize_license, SPDX  # noqa: E402

MODE_OF_REPO = {
    'DietrichGebert/ponytail': 'workflow', 'blader/napkin': 'workflow', 'andypitcher/ponytail-sec': 'workflow',
    'obra/superpowers': 'workflow', 'thedotmack/claude-mem': 'workflow', 'HelloRuru/claude-memory-engine': 'workflow',
    'Jakeschincariol/founder-skill': 'founder', 'ognjengt/founder-skills': 'founder',
    'emotixco/claude-skills-founder': 'founder', 'shawnpang/startup-founder-skills': 'founder',
    'whawkinsiv/solo-founder-skills': 'founder',
    'bergside/awesome-design-skills': 'design',
    'github/awesome-copilot': 'community',
}
# claude-mem skills that only drive claude-mem's own service, installer or bots.
TOOL_SPECIFIC = {
    'thedotmack/claude-mem': {'mem-search', 'cloud-sync', 'backup-setup', 'how-it-works', 'claude-mem-install',
                              'knowledge-agent', 'timeline-report', 'weekly-digests', 'host-observer', 'mem-setup',
                              'eve-chat-template-eve', 'wowerpoint', 'smart-explore'},
}
# DESIGN.md collections: (repo, glob). Each file becomes one module whose sections are rules.
DESIGN_COLLECTIONS = [('VoltAgent/awesome-design-md', 'design-md/*/DESIGN.md'),
                      ('Meliwat/awesome-ios-design-md', 'design-md/**/DESIGN.md')]
# Meliwat also ships DESIGN-{android,expo,swiftui}.md per app (600 files, ~3.6M est. tokens);
# only the platform-neutral DESIGN.md is imported to keep the repository and design index small.
MODES = {
    'workflow': ('workflow-core', 'core/workflow.md', 'Agent working habits: planning, scope control, '
                 'handoffs, memory and review loops (ponytail, napkin, superpowers, claude-mem).'),
    'founder': ('founder-core', 'core/founder.md', 'Startup and solo-founder work: positioning, pricing, '
                'fundraising, launch, growth and operations.'),
    'design': ('design-core', 'core/design.md', 'UI and product design: design skills and DESIGN.md '
               'system descriptions of well-known products.'),
    'community': ('community-core', 'core/community.md', 'Broad community skills (github/awesome-copilot): '
                  'languages, frameworks, cloud, testing, docs and tooling.'),
}
# Evidence bar per mode, chosen on benchmarks/retrieval/modes.jsonl (dev set, 2026-11-30): smaller
# modes score lower under BM25, so coding's 12 made them abstain. None keeps the default (12).
MIN_SCORE = {'workflow': 8, 'founder': 8, 'design': 8, 'community': None}
STOP = set('''a an and are as at be by can for from has have how i if in into is it its of on or our so that the
their them then these this those to use used uses using via was we what when where which while who will with
without you your yours any all also more most other own such than too very just only each every both about
after before over under up down out off do does done make makes making help helps get gets need needs want
skill skills claude agent agents use user users based provides provide create creates guide guidance across
including includes include like e g eg etc new way ways one two three'''.split())


def words(text):
    return [w for w in re.findall(r'[a-z][a-z0-9+#.]*[a-z0-9+#]|[a-z]', text.lower().replace('-', ' '))
            if len(w) >= 3 and w not in STOP]


def applies(name, description, extra=(), limit=14):
    out = []
    for w in [*extra, *words(name), *words(description)]:
        if w not in out:
            out.append(w)
    return out[:limit]


def slug(text):
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', text.lower())).strip('-')[:64] or 'module'


def unique(name, owner, taken):
    for cand in (name, f'{slug(owner)}-{name}'):
        cand = slug(cand)
        if cand not in taken:
            taken.add(cand)
            return cand
    n = 2
    while f'{slug(name)[:60]}-{n}' in taken:
        n += 1
    taken.add(f'{slug(name)[:60]}-{n}')
    return f'{slug(name)[:60]}-{n}'


def note(reviewed=False, extra=''):
    return (f"Imported unreviewed 2026-11-30 from a scanner-accepted source (permissive license, no scripts, "
            f"no risk flags). Not yet read by a person.{(' ' + extra) if extra else ''}")


def skill_modules(rows, taken):
    """Accepted SKILL.md skills, one copy each, by mode."""
    by_mode = {m: [] for m in MODES}
    seen_hash, seen_name = set(), set()
    # Prefer the canonical copy: paths without a dot-directory sort first.
    rows = sorted(rows, key=lambda r: (r['repo'], any(p.startswith('.') for p in r['path'].split('/')), r['path']))
    for r in rows:
        mode = MODE_OF_REPO.get(r['repo'])
        if r['verdict'] != 'accept' or not mode:
            continue
        if r['name'] in TOOL_SPECIFIC.get(r['repo'], ()):
            continue
        if r['content_hash'] in seen_hash or (r['repo'], r['name']) in seen_name:
            continue
        seen_hash.add(r['content_hash'])
        seen_name.add((r['repo'], r['name']))
        owner = r['repo'].split('/')[0]
        name = unique(r['name'], owner, taken)
        path = r['path'].rsplit('/', 1)[0] if '/' in r['path'] else '.'
        desc = ' '.join((r.get('description') or '').split())
        by_mode[mode].append(OrderedDict(
            name=name,
            source=dict(repo=r['repo'], commit=r['commit'], path=path, license=SPDX.get(r['license'], r['license'])),
            capability=desc[:160] or r['name'], overlap_group=f"{mode}:{r['name']}",
            applies=applies(r['name'], desc, () if len(set(applies(r['name'], desc))) >= 2 else (mode,)),
            technologies=[], status='provisional',
            notes=note(extra=f"~{r['est_tokens']} est. tokens.")))
    return by_mode


def git(*args, cwd=None):
    r = subprocess.run(['git', '-c', 'core.symlinks=false', '-c', 'core.hooksPath=/dev/null', *args], cwd=cwd,
                       capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[:300])
    return r.stdout.strip()


def design_modules(taken, workdir):
    out, skipped = [], []
    for repo, pattern in DESIGN_COLLECTIONS:
        dest = Path(workdir) / repo.replace('/', '__')
        git('clone', '--quiet', '--depth', '1', '--no-tags', f'https://github.com/{repo}.git', str(dest))
        commit = git('rev-parse', 'HEAD', cwd=dest)
        lic = next((p for p in sorted(dest.glob('*')) if re.fullmatch(r'licen[sc]e(\.\w+)?', p.name.lower())), None)
        key = normalize_license(lic.read_text(encoding='utf-8', errors='replace')[:1500] if lic else '')
        if key not in SPDX:
            print(f'skip {repo}: license {key!r}', file=sys.stderr)
            continue
        for f in sorted(dest.glob(pattern)):
            if f.is_symlink():
                continue
            text = f.read_text(encoding='utf-8', errors='replace')
            rel = f.relative_to(dest).as_posix()
            flags = risk_flags(text)
            if flags:
                skipped.append((rel, [x['id'] for x in flags]))
                continue
            parts = rel.split('/')
            if repo.startswith('VoltAgent'):
                brand, variant, extra = parts[1], '', ['web']
            else:  # design-md/<category>/<app>/DESIGN-<variant>.md
                brand = parts[-2]
                variant = f.stem.split('-', 1)[1] if '-' in f.stem else ''
                extra = [variant, 'ios', 'mobile'] if variant else ['ios', 'mobile']
            base = f'design-{brand}' + (f'-{variant}' if variant else '')
            title = re.search(r'(?m)^# (.+)$', text)
            desc = f"{brand.replace('-', ' ')} design system: colors, typography, spacing, components" + \
                   (f' ({variant})' if variant else '')
            out.append(OrderedDict(
                name=unique(base, repo.split('/')[0], taken),
                source=dict(repo=repo, commit=commit, path=rel, license=SPDX[key], file=True),
                capability=(title[1].strip() if title else desc)[:160], overlap_group=f'design:{brand}',
                applies=applies(brand, 'design system colors typography spacing components ui', extra),
                technologies=[], status='provisional',
                notes=note(extra=f'Single DESIGN.md file, ~{len(text) // 4} est. tokens.')))
    for rel, flags in skipped:
        print(f'skip {rel}: {flags}', file=sys.stderr)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('candidates')
    ap.add_argument('--no-design-md', action='store_true', help='skip cloning the DESIGN.md collections')
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.candidates).read_text(encoding='utf-8').splitlines() if l.strip()]
    index = json.loads((ROOT / 'plugin/library/index.json').read_text(encoding='utf-8'))
    taken = {m['name'] for m in index['modules'] if m['mode'] not in MODES}
    taken |= {core for core, _, _ in MODES.values()}
    by_mode = skill_modules(rows, taken)
    if not a.no_design_md:
        with tempfile.TemporaryDirectory(prefix='skillforge-design-') as work:
            by_mode['design'].extend(design_modules(taken, work))
    for mode, (core, path, scope) in MODES.items():
        cur = OrderedDict(mode=mode, budget_tokens=5000, min_score=MIN_SCORE.get(mode),
                          core=dict(name=core, path=path, status='provisional',
                                    notes=f'Authored for SkillForge. Scope: {scope}'),
                          rules_note='Generated by forge/curate_scan.py from a scanner run; modules are '
                                     'unreviewed imports. Edit applies/technologies by hand when reviewing.',
                          modules=by_mode[mode])
        out = ROOT / 'forge/curation' / f'{mode}.json'
        out.write_text(json.dumps(cur, indent=2) + '\n', encoding='utf-8')
        print(f'{mode:10} {len(by_mode[mode]):4} modules -> {out.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
