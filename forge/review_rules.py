#!/usr/bin/env python3
"""Targeted rule review: choose which rules to read, batch them, and merge the verdicts.

    python3 forge/review_rules.py select WORKDIR [--sample 200] [--seed 20261202]
    python3 forge/review_rules.py merge WORKDIR          # -> forge/curation/review/
    python3 forge/review_rules.py apply --approved-by "..." [--fixed-in-place ID ...]

Selection, in tiers (a rule is counted in the first tier that holds it):
  1 coding     every rule of the default mode
  2 flagged    every rule forge/rule_quality.py did not mark 'keep'
  3 delivered  every rule the retriever delivers on the benchmark and held-out sets
  4 sample     a seeded random sample of everything else, so the error rate of the rules
               nobody read can be estimated (with a Wilson interval), not assumed

A reviewer writes one JSON line per rule:
  {"id", "verdict": correct|outdated|wrong|harmful|vague|not-checkable,
   "confidence": high|medium|low, "reason", "fix" (optional)}
Verdicts are model reviews unless a person records otherwise; they are stored with the
reviewer and date, kept separate from the human `reviewed` flag, and never change what
the runtime delivers until someone applies them.
"""
import argparse, fnmatch, json, math, random, sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'plugin/skills/skillforge/scripts'))
from retrieval import load_rules, tokens  # noqa: E402

LIB = ROOT / 'plugin/library'
OUT = ROOT / 'forge/curation/review'
VERDICTS = ('correct', 'outdated', 'wrong', 'harmful', 'vague', 'not-checkable')
PROBLEMS = ('outdated', 'wrong', 'harmful', 'vague')
BATCH_TOKENS = 22000


def delivered_rules(index):
    """Rule IDs the current retriever delivers on every labeled set (dev, held-out, modes...)."""
    sys.path.insert(0, str(ROOT / 'forge'))
    from delivery import build_brief  # noqa: E402
    files = sorted((ROOT / 'benchmarks/retrieval').glob('*.jsonl')) + [ROOT / 'benchmarks/heldout/cases.jsonl']
    out = set()
    for f in files:
        for line in f.read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            c = json.loads(line)
            _, _, log = build_brief(index, LIB, c['mode'], [c['task']], budget=2400, split=True)
            out |= {u['id'] for u in log['units'][1:] if u['result'] == 'delivered'}
    return out


def select(workdir, sample, seed):
    index = json.loads((LIB / 'index.json').read_text(encoding='utf-8'))
    modules = {m['name']: m for m in index['modules']}
    rules = load_rules(index, LIB)
    quality = {}
    qfile = ROOT / 'forge/curation/quality/rules.jsonl'
    for line in qfile.read_text(encoding='utf-8').splitlines():
        q = json.loads(line)
        quality[q['id']] = q
    delivered = delivered_rules(index)
    tier = {}
    for r in rules:
        mode = modules[r['module']]['mode']
        if mode == 'coding':
            tier[r['id']] = 'coding'
        elif quality.get(r['id'], {}).get('action', 'keep') != 'keep':
            tier[r['id']] = 'flagged'
        elif r['id'] in delivered:
            tier[r['id']] = 'delivered'
    rest = sorted(r['id'] for r in rules if r['id'] not in tier)
    for i in random.Random(seed).sample(rest, min(sample, len(rest))):
        tier[i] = 'sample'
    chosen = [r for r in rules if r['id'] in tier]
    work = Path(workdir)
    (work / 'batches').mkdir(parents=True, exist_ok=True)
    (work / 'verdicts').mkdir(exist_ok=True)
    batches, current, size = [], [], 0
    order = {'coding': 0, 'flagged': 1, 'delivered': 2, 'sample': 3}
    for r in sorted(chosen, key=lambda r: (order[tier[r['id']]], r['id'])):
        m = modules[r['module']]
        src = m.get('source') or {}
        text = r.get('delivery') or r['text']
        item = dict(id=r['id'], tier=tier[r['id']], mode=m['mode'], title=r['title'],
                    source=('SkillForge-authored' if src.get('kind') == 'authored'
                            else f"{src.get('repo')}@{str(src.get('commit', ''))[:12]} ({src.get('license')})"),
                    quality_flags=quality.get(r['id'], {}).get('flags', []), text=text)
        cost = tokens(text) + 60
        if current and (size + cost > BATCH_TOKENS or tier[current[-1]['id']] != tier[r['id']]):
            batches.append(current)
            current, size = [], 0
        current.append(item)
        size += cost
    if current:
        batches.append(current)
    for n, batch in enumerate(batches, 1):
        with (work / 'batches' / f'batch-{n:02d}.jsonl').open('w', encoding='utf-8') as f:
            for item in batch:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')
    manifest = dict(created=str(date.today()), seed=seed, sample=sample, population=len(rules),
                    tiers=dict(Counter(tier.values())), unsampled_population=len(rest),
                    batches=[dict(file=f'batch-{n:02d}.jsonl', rules=len(b), tier=b[0]['tier'],
                                  est_tokens=sum(tokens(i['text']) for i in b)) for n, b in enumerate(batches, 1)])
    (work / 'manifest.json').write_text(json.dumps(manifest, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in manifest.items() if k != 'batches'}, indent=1))
    print(f"{len(batches)} batches, ~{sum(b['est_tokens'] for b in manifest['batches']):,} estimated tokens")


def wilson(k, n, z=1.96):
    if not n:
        return (float('nan'), float('nan'))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def merge(workdir, reviewer):
    work = Path(workdir)
    manifest = json.loads((work / 'manifest.json').read_text(encoding='utf-8'))
    expected = {}
    for b in manifest['batches']:
        for line in (work / 'batches' / b['file']).read_text(encoding='utf-8').splitlines():
            item = json.loads(line)
            expected[item['id']] = item
    got, problems = {}, []
    for f in sorted((work / 'verdicts').glob('*.jsonl')):
        for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
            if not line.strip():
                continue
            try:
                v = json.loads(line)
            except ValueError:
                problems.append(f'{f.name}:{n}: not JSON')
                continue
            if v.get('id') not in expected:
                problems.append(f"{f.name}:{n}: unknown rule {v.get('id')!r}")
            elif v.get('verdict') not in VERDICTS or v.get('confidence') not in ('high', 'medium', 'low'):
                problems.append(f"{f.name}:{n}: bad verdict/confidence for {v['id']}")
            else:
                got[v['id']] = dict(id=v['id'], tier=expected[v['id']]['tier'], mode=expected[v['id']]['mode'],
                                    verdict=v['verdict'], confidence=v['confidence'],
                                    reason=str(v.get('reason', ''))[:600],
                                    fix=str(v.get('fix', ''))[:1500] or None,
                                    reviewer=reviewer, reviewed_on=str(date.today()))
    missing = sorted(set(expected) - set(got))
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'verdicts.jsonl').open('w', encoding='utf-8') as f:
        for i in sorted(got):
            f.write(json.dumps({k: v for k, v in got[i].items() if v is not None}, ensure_ascii=False) + '\n')
    lines = ['# Targeted rule review', '',
             f"{len(got):,} of {len(expected):,} selected rules reviewed on {date.today()} by {reviewer}. "
             'These are **model reviews**: they are not the human `reviewed` flag, and nothing here changes '
             'what the runtime delivers until someone applies it.', '',
             '| Tier | Reviewed | correct | outdated | wrong | harmful | vague | not-checkable |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for t in ('coding', 'flagged', 'delivered', 'sample'):
        g = [v for v in got.values() if v['tier'] == t]
        c = Counter(v['verdict'] for v in g)
        lines.append(f"| {t} | {len(g):,} | " + ' | '.join(f'{c.get(x, 0):,}' for x in VERDICTS) + ' |')
    sample = [v for v in got.values() if v['tier'] == 'sample']
    checkable = [v for v in sample if v['verdict'] != 'not-checkable']
    k = sum(v['verdict'] in PROBLEMS for v in checkable)
    lo, hi = wilson(k, len(checkable))
    pop = manifest['unsampled_population']
    if checkable:
        lines += ['', '## Rules nobody read (estimate from the random sample)', '',
                  f"{k} of {len(checkable)} checkable sampled rules had a problem ({k / len(checkable):.1%}; "
                  f"95% Wilson interval {lo:.1%}-{hi:.1%}). Applied to the {pop:,} rules outside the reviewed tiers, "
                  f"that suggests roughly {round(lo * pop):,}-{round(hi * pop):,} problem rules there.", '']
    for verdict in ('harmful', 'wrong', 'outdated'):
        rows = sorted((v for v in got.values() if v['verdict'] == verdict),
                      key=lambda v: ({'high': 0, 'medium': 1, 'low': 2}[v['confidence']], v['id']))
        lines += ['', f'## {verdict.capitalize()} ({len(rows)})', '']
        lines += [f"- `{v['id']}` ({v['confidence']}): {v['reason']}" for v in rows] or ['None.']
    if missing:
        lines += ['', f'## Not reviewed ({len(missing)})', '', ', '.join(f'`{m}`' for m in missing[:200])]
    if problems:
        lines += ['', '## Malformed verdict lines', ''] + [f'- {p}' for p in problems[:50]]
    (OUT / 'SUMMARY.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines[:14]))
    print(f'missing {len(missing)}, malformed {len(problems)}')
    return got, missing, problems


DECISIONS = OUT / 'decisions.json'
DEMOTE_VAGUE = 0.5


def apply(approved_by, fixed_in_place, on):
    """Turn merged verdicts into runtime decisions (written to decisions.json and read by
    forge/rule_quality.py when it builds plugin/library/quality.json):

      harmful (any mode, any confidence)             exclude
      wrong outside coding, high/medium confidence   exclude (misinformation is worse than nothing)
      wrong outside coding, low confidence           demote
      wrong/outdated with a proposed fix, imported   erratum: the fix is appended to the delivered text
      wrong/outdated fixed in the source by hand     fixed-in-place (no runtime effect)
      vague                                          demote x0.5

    Nothing is deleted. Each decision keeps the verdict, confidence and reason."""
    rows = [json.loads(l) for l in (OUT / 'verdicts.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    index = json.loads((LIB / 'index.json').read_text(encoding='utf-8'))
    authored = {m['name'] for m in index['modules'] if (m.get('source') or {}).get('kind') == 'authored'}
    fixed = set(fixed_in_place)
    unknown = fixed - {r['id'] for r in rows}
    if unknown:
        sys.exit(f"--fixed-in-place names rules without a verdict: {', '.join(sorted(unknown))}")
    out = {}
    for r in rows:
        v, conf, mod = r['verdict'], r['confidence'], r['id'].split('/', 1)[0]
        base = dict(verdict=v, confidence=conf, reason=r.get('reason', ''))
        if r['id'] in fixed:
            out[r['id']] = dict(base, action='fixed-in-place')
        elif v == 'harmful':
            out[r['id']] = dict(base, action='exclude')
        elif v in ('wrong', 'outdated') and r.get('fix') and (mod not in authored or r['mode'] != 'coding'):
            if v == 'wrong' and r['mode'] != 'coding' and conf in ('high', 'medium'):
                out[r['id']] = dict(base, action='exclude')
            else:
                out[r['id']] = dict(base, action='erratum', erratum=r['fix'])
        elif v == 'wrong' and r['mode'] != 'coding':
            out[r['id']] = dict(base, action='exclude' if conf in ('high', 'medium') else 'demote', factor=DEMOTE_VAGUE)
        elif v == 'vague':
            out[r['id']] = dict(base, action='demote', factor=DEMOTE_VAGUE)
        elif v in ('wrong', 'outdated'):
            out[r['id']] = dict(base, action='review')  # authored coding rule with no fix applied yet
    data = dict(about='Decisions applied from the targeted model review (forge/review_rules.py apply). '
                      'forge/rule_quality.py folds them into plugin/library/quality.json. Nothing is deleted.',
                approved_by=approved_by, applied_on=on, decisions=dict(sorted(out.items())))
    DECISIONS.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print(dict(Counter(d['action'] for d in out.values())))
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('select'); s.add_argument('workdir'); s.add_argument('--sample', type=int, default=200)
    s.add_argument('--seed', type=int, default=20261202)
    m = sub.add_parser('merge'); m.add_argument('workdir')
    m.add_argument('--reviewer', default='Claude Opus 5.5 (model review)')
    p = sub.add_parser('apply'); p.add_argument('--approved-by', required=True)
    p.add_argument('--fixed-in-place', nargs='*', default=[])
    p.add_argument('--on', default=str(date.today()))
    a = ap.parse_args()
    if a.cmd == 'apply':
        apply(a.approved_by, a.fixed_in_place, a.on)
    elif a.cmd == 'select':
        select(a.workdir, a.sample, a.seed)
    else:
        merge(a.workdir, a.reviewer)


if __name__ == '__main__':
    main()
