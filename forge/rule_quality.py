#!/usr/bin/env python3
"""Score every rule in the library and say which to review, merge, rewrite or remove.

    python3 forge/rule_quality.py                 # print a summary
    python3 forge/rule_quality.py --write         # also write the report and the runtime file
    python3 forge/rule_quality.py --check         # fail if plugin/library/quality.json is stale

Per rule (plugin/skills/skillforge/scripts/quality.py): instruction density, concrete
examples, stated rationale, size, specificity (terms that are rare in its mode),
provenance (authored, reviewed import, unreviewed import), README boilerplate, link
lists, risky commands in imported text, and text addressed to the agent (prompt
injection). Library-wide (here): near-duplicates (word 5-gram MinHash, verified by exact
containment) and conflict candidates (closely related rules in one mode where one says
to use something the other says to avoid).

Outputs, with --write:
  forge/curation/quality/rules.jsonl   every rule: score, action, flags, signals (in SIGNALS order)
  forge/curation/quality/SUMMARY.md    counts per mode and action, and the worst rules
  plugin/library/quality.json          what the runtime needs: rules kept out of briefs
                                       (injection) and rules demoted in ranking (boilerplate,
                                       link lists, exact-duplicate fragments)
Nothing is deleted. 'remove-candidate' is a recommendation for a person.
"""
import argparse, hashlib, json, re, sys, zlib
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'plugin/skills/skillforge/scripts'))
from retrieval import Index, load_rules, terms  # noqa: E402
import quality  # noqa: E402

LIB = ROOT / 'plugin/library'
OUT = ROOT / 'forge/curation/quality'
RUNTIME = LIB / 'quality.json'
DUPLICATE = 0.8          # containment of word 5-grams for a near-duplicate
DEMOTE = 0.5             # ranking multiplier for boilerplate / link-list rules
NEIGHBOURS = 5           # related rules checked per rule for conflicts
POSITIVE = re.compile(r"\b(?:always use|use|prefer|should use|must use|enable|turn on)\s+(?:a\s+|an\s+|the\s+)?([a-z][\w.+#-]{2,})", re.I)
NEGATIVE = re.compile(r"\b(?:never use|never|avoid|don't use|do not use|should not use|must not use|disable|turn off)"
                      r"\s+(?:using\s+)?(?:a\s+|an\s+|the\s+)?([a-z][\w.+#-]{2,})", re.I)


def shingles(text, n=5):
    words = re.findall(r'[a-z0-9]+', text.lower())
    return {zlib.crc32(' '.join(words[i:i + n]).encode('utf-8')) for i in range(max(len(words) - n + 1, 0))}


def minhash(sh, seeds):
    return tuple(min(((x * a + b) % 4294967311) for x in sh) for a, b in seeds) if sh else None


def near_duplicates(rules):
    """{rule id: id of an earlier rule it nearly repeats} (same mode only)."""
    seeds = [(1 + 2 * i * 7919, 3 + i * 104729) for i in range(24)]
    sigs, buckets, out = {}, defaultdict(list), {}
    for r in rules:
        sh = shingles(r.get('delivery') or r['text'])
        if len(sh) < 8:
            continue
        sig = minhash(sh, seeds)
        sigs[r['id']] = sh
        for band in range(8):
            buckets[(r['mode'], band, sig[band * 3:band * 3 + 3])].append(r['id'])
    order = {r['id']: i for i, r in enumerate(rules)}
    pairs = {tuple(sorted(ids[i:i + 2], key=order.get)) for ids in buckets.values() if len(ids) > 1
             for i in range(len(ids) - 1)}
    pairs |= {(ids[0], x) for ids in buckets.values() if len(ids) > 2 for x in ids[2:]}
    for a, b in sorted(pairs, key=lambda p: (order[p[0]], order[p[1]])):
        if b in out or a == b:
            continue
        sa, sb = sigs[a], sigs[b]
        if len(sa & sb) / min(len(sa), len(sb)) >= DUPLICATE:
            first, second = sorted((a, b), key=order.get)
            out.setdefault(second, first)
    return out


def polarity(text):
    """({terms it recommends}, {terms it warns against}), stemmed."""
    body = re.sub(r'```.*?```', ' ', text, flags=re.S)
    pos = {t for m in POSITIVE.findall(body) for t in terms(m)}
    neg = {t for m in NEGATIVE.findall(body) for t in terms(m)}
    return pos - neg, neg - pos


def conflict_candidates(rules_by_mode):
    """{rule id: [(other id, term)]}: related rules giving opposite advice about one term.
    Candidates only: 'avoid X in loops' and 'use X for batches' can both be right."""
    out = defaultdict(list)
    for mode, rules in rules_by_mode.items():
        idx = Index(rules)
        pol = {r['id']: polarity(r.get('delivery') or r['text']) for r in rules}
        for i, r in enumerate(rules):
            pos, neg = pol[r['id']]
            if not (pos or neg):
                continue
            doc = idx.docs[i]
            top = sorted(doc, key=lambda t: -idx.idf.get(t, 0) * doc[t])[:12]
            scored = sorted(idx.scores(' '.join(top)), key=lambda x: -x[0])
            for _, other in scored[:NEIGHBOURS + 1]:
                if other['id'] == r['id'] or other['module'] == r['module']:
                    continue
                opos, oneg = pol[other['id']]
                for t in sorted((pos & oneg) | (neg & opos)):
                    if idx.idf.get(t, 0) < 2.0:  # too common to be a real disagreement
                        continue
                    pair = (other['id'], t)
                    if pair not in out[r['id']]:
                        out[r['id']].append(pair)
    return out


REVIEWS = ROOT / 'forge/curation/review/verdicts.jsonl'
# What a reviewer should do with a rule, given its model-review verdict (forge/review_rules.py).
REVIEW_ACTION = {'correct': 'keep', 'not-checkable': 'keep', 'vague': 'remove-candidate',
                 'outdated': 'rewrite', 'wrong': 'rewrite', 'harmful': 'remove-candidate'}


DECISIONS = ROOT / 'forge/curation/review/decisions.json'


def decisions():
    """Approved runtime decisions from the targeted review (forge/review_rules.py apply)."""
    try:
        return json.loads(DECISIONS.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def model_reviews():
    """{rule id: verdict record} from the targeted review, if one has been merged."""
    if not REVIEWS.exists():
        return {}
    out = {}
    for line in REVIEWS.read_text(encoding='utf-8').splitlines():
        if line.strip():
            v = json.loads(line)
            out[v['id']] = v
    return out


def evaluate(index, root=LIB):
    modules = {m['name']: m for m in index['modules']}
    rules = load_rules(index, root)
    for r in rules:
        r['mode'] = modules[r['module']]['mode']
    by_mode = defaultdict(list)
    for r in rules:
        by_mode[r['mode']].append(r)
    distinct = {}
    for mode, group in by_mode.items():
        idx = Index(group)
        rare = max(3, len(group) // 100)  # in at most ~1% of the mode's rules
        df = Counter(t for d in idx.docs for t in d)
        for r, d in zip(group, idx.docs):
            distinct[r['id']] = sum(1 for t in d if df[t] <= rare)
    dups = near_duplicates(rules)
    conflicts = conflict_candidates(by_mode)
    rows = []
    for r in rules:
        m = modules[r['module']]
        src = dict(m.get('source') or {})
        res = quality.analyze(r, src, distinct[r['id']])
        dup = dups.get(r['id'])
        if dup:
            res['flags'].append('near-duplicate')
        con = conflicts.get(r['id'], [])
        if con:
            res['flags'].append('conflict-candidate')
        rows.append(dict(id=r['id'], mode=r['mode'], module=r['module'], title=r['title'][:120],
                         score=res['score'], action=quality.action(res, dup, con), flags=res['flags'],
                         duplicate_of=dup, conflicts=[{'rule': o, 'term': t} for o, t in con[:5]],
                         signals=res['signals'], source=src.get('repo') or src.get('kind') or 'unknown',
                         reviewed=bool(src.get('reviewed'))))
    verdicts = model_reviews()
    for row in rows:
        v = verdicts.get(row['id'])
        if v:
            # Recorded next to the heuristic action, never instead of it: the runtime file is
            # built from the heuristics, so a model review changes no brief until applied.
            row['model_review'] = {k: v[k] for k in ('verdict', 'confidence') if k in v}
            row['review_action'] = REVIEW_ACTION.get(v['verdict'])
    return rows


def runtime_file(rows, index):
    """The part the runtime reads: excluded and demoted rules, with the library they were
    computed for, so a stale file is detectable."""
    exclude = {r['id']: [f[6:] for f in r['flags'] if f.startswith('block:')] for r in rows
               if any(f.startswith('block:') for f in r['flags'])}
    demote = {r['id']: DEMOTE for r in rows if r['id'] not in exclude
              and r['action'] == 'remove-candidate'}
    errata, applied = {}, decisions()
    ids = {r['id'] for r in rows}
    for rid, d in (applied.get('decisions') or {}).items():
        if rid not in ids:
            continue  # the rule left the library; the decision stays on record
        if d['action'] == 'exclude':
            exclude.setdefault(rid, []).append(f"review:{d['verdict']}")
            demote.pop(rid, None)
        elif d['action'] == 'demote' and rid not in exclude:
            demote[rid] = min(demote.get(rid, 1.0), float(d.get('factor', DEMOTE)))
        elif d['action'] == 'erratum' and rid not in exclude:
            errata[rid] = d['erratum']
    return {'version': 2, 'library': library_digest(index), 'generated': str(date.today()),
            'about': 'Generated by forge/rule_quality.py. exclude: never delivered (text addressed to the '
                     'agent, or judged harmful or wrong in the approved review). demote: ranking multiplier '
                     '(README boilerplate, link lists, vague rules). errata: a correction appended to the '
                     'delivered text of an imported rule whose original wording is kept. '
                     'Rules are never deleted; see forge/curation/quality/.',
            'review': {'approved_by': applied.get('approved_by'), 'applied_on': applied.get('applied_on')}
            if applied else None,
            'exclude': dict(sorted(exclude.items())), 'demote': dict(sorted(demote.items())),
            'errata': dict(sorted(errata.items()))}


SIGNALS = ('instruct', 'concrete', 'rationale', 'size_tokens', 'distinctive_terms', 'trust')


def compact(row):
    """One report line: empty fields dropped, signals as a list in SIGNALS order."""
    out = {k: row[k] for k in ('id', 'mode', 'score', 'action')}
    for k in ('flags', 'duplicate_of', 'conflicts', 'model_review', 'review_action'):
        if row.get(k):
            out[k] = row[k]
    out['signals'] = [row['signals'][k] for k in SIGNALS]
    return out


def library_digest(index):
    return hashlib.sha256(json.dumps(index['modules'], sort_keys=True).encode('utf-8')).hexdigest()[:16]


def summary(rows):
    lines = ['# Rule quality report', '',
             f'Generated {date.today()} by `forge/rule_quality.py` over {len(rows):,} rules. Scores are '
             'heuristic (0-100); actions are recommendations for a person. Nothing is deleted.', '',
             '| Mode | Rules | Median score | keep | review | rewrite | merge | remove-candidate |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    for mode in sorted({r['mode'] for r in rows}):
        g = [r for r in rows if r['mode'] == mode]
        c = Counter(r['action'] for r in g)
        med = sorted(r['score'] for r in g)[len(g) // 2]
        lines.append(f"| {mode} | {len(g):,} | {med} | " + ' | '.join(
            f"{c.get(a, 0):,}" for a in ('keep', 'review', 'rewrite', 'merge', 'remove-candidate')) + ' |')
    flags = Counter(f.split(':')[0] if f.startswith(('block', 'risk')) else f for r in rows for f in r['flags'])
    reviewed = [r for r in rows if r.get('model_review')]
    if reviewed:
        c = Counter(r['model_review']['verdict'] for r in reviewed)
        lines += ['', f'## Model review ({len(reviewed):,} rules, forge/curation/review/)', '',
                  '| Verdict | Rules |', '|---|---:|'] + [f'| {k} | {n:,} |' for k, n in c.most_common()]
        agree = sum(1 for r in reviewed if (r['action'] == 'keep') == (r['review_action'] == 'keep'))
        lines += ['', f'Heuristic and model review agree on keep vs act for {agree:,} of {len(reviewed):,} '
                      'reviewed rules.']
    lines += ['', '## Flags', '', '| Flag | Rules |', '|---|---:|']
    lines += [f'| {f} | {n:,} |' for f, n in flags.most_common()]
    blocked = [r for r in rows if any(f.startswith('block:') for f in r['flags'])]
    lines += ['', '## Kept out of briefs (text addressed to the agent)', '']
    lines += [f"- `{r['id']}` ({r['mode']}): {', '.join(f for f in r['flags'] if f.startswith('block:'))}"
              for r in blocked] or ['None.']
    lines += ['', '## Conflict candidates (first 25)', '']
    con = [r for r in rows if r['conflicts']]
    lines += [f"- `{r['id']}` vs `{c['rule']}` on \"{c['term']}\"" for r in con[:25] for c in r['conflicts'][:1]] or ['None.']
    lines += ['', '## Lowest-scoring rules per mode (first 10)', '']
    for mode in sorted({r['mode'] for r in rows}):
        g = sorted((r for r in rows if r['mode'] == mode), key=lambda r: (r['score'], r['id']))[:10]
        lines += [f'**{mode}**', ''] + [f"- {r['score']} `{r['id']}` {r['action']}: {', '.join(r['flags']) or '-'}"
                                        for r in g] + ['']
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true', help='fail if quality.json was built for another library')
    a = ap.parse_args()
    index = json.loads((LIB / 'index.json').read_text(encoding='utf-8'))
    if a.check:
        try:
            have = json.loads(RUNTIME.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            sys.exit(f'{RUNTIME.relative_to(ROOT)} is missing; run forge/rule_quality.py --write')
        if have.get('library') != library_digest(index):
            sys.exit(f'{RUNTIME.relative_to(ROOT)} is stale; run forge/rule_quality.py --write')
        print('quality.json matches the library')
        return
    rows = evaluate(index)
    text = summary(rows)
    if a.write:
        OUT.mkdir(parents=True, exist_ok=True)
        with (OUT / 'rules.jsonl').open('w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(compact(r), ensure_ascii=False, separators=(',', ':')) + '\n')
        (OUT / 'SUMMARY.md').write_text(text, encoding='utf-8')
        RUNTIME.write_text(json.dumps(runtime_file(rows, index), indent=1) + '\n', encoding='utf-8')
        print(f'wrote {OUT.relative_to(ROOT)}/rules.jsonl, SUMMARY.md and {RUNTIME.relative_to(ROOT)}')
    print(text[:4000])


if __name__ == '__main__':
    main()
