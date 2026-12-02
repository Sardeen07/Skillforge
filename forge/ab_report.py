#!/usr/bin/env python3
"""Statistical report over forge/ab.py results: one table per arm, comparisons with intervals.

    python3 forge/ab_report.py data/ab-results.jsonl [more.jsonl ...] --reference sf-hook-base
    python3 forge/ab_report.py results.jsonl --by difficulty      # or category, language, kind
    python3 forge/ab_report.py results.jsonl --markdown report.md --json report.json

Per arm: attempts and harness errors; task completion (full hidden-test pass) with a 95% Wilson
interval; hidden-check pass rate; tokens (input + output + cache read + cache write); API
requests (turns reported by Claude Code); wall time; hook latency; cost; cost per completed
task; and, where the hook logged what it delivered, retrieval quality against the labeled
rules in benchmarks/retrieval/*.jsonl (relevant-rule recall and false-positive rate).

Comparisons (each arm against --reference) never pool attempts across tasks as if they were
independent: the completion-rate difference gets a cluster bootstrap interval (resampling
tasks, then attempts within each task) and a permutation p-value that shuffles arm labels
within each task. Cost and token differences get the same bootstrap. Small samples are
reported as they are; nothing here makes a result significant that is not.

Harness errors are excluded from rates and counted separately: an attempt that never ran
says nothing about the arm.
"""
import argparse, fnmatch, json, math, random, statistics, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'benchmarks/tasks/manifest.json'


def wilson(k, n, z=1.96):
    """95% Wilson score interval for k successes in n trials."""
    if n == 0:
        return (float('nan'), float('nan'))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def task_name(row):
    return Path(str(row.get('task', ''))).name


def completed(row):
    if row.get('status') != 'ok':
        return None
    score = row.get('score')
    if isinstance(score, str) and '/' in score:
        n, d = score.split('/')
        return n == d
    return bool(row.get('passed'))


def checks(row):
    """(passed, total) hidden checks for a valid attempt."""
    score = row.get('score')
    if isinstance(score, str) and '/' in score:
        n, d = map(int, score.split('/'))
        return n, d
    return (1, 1) if row.get('passed') else (0, 1)


def total_tokens(row):
    parts = [row.get(k) for k in ('input_tokens', 'output_tokens', 'cache_read', 'cache_write')]
    return sum(p for p in parts if p is not None) if any(p is not None for p in parts) else None


def labels():
    """{task name: [[acceptable rule patterns], ...]} from the retrieval sets (by task text)."""
    by_text = {}
    for f in sorted((ROOT / 'benchmarks/retrieval').glob('*.jsonl')):
        for line in f.read_text(encoding='utf-8').splitlines():
            if line.strip():
                c = json.loads(line)
                by_text[' '.join(c['task'].split())] = c.get('rules', [])
    out = {}
    for d in (ROOT / 'benchmarks/tasks').iterdir():
        t = d / 'task.txt'
        if t.exists():
            key = ' '.join(t.read_text(encoding='utf-8').split())
            if key in by_text:
                out[d.name] = by_text[key]
    return out


def retrieval(row, needs):
    """(recall, false positives, delivered) for one attempt's delivered rules, or None."""
    got = row.get('delivered_rules')
    hooked = (row.get('settings') or {}).get('SKILLFORGE_HOOK') in ('brief', 'fixed') or \
        str(row.get('arm', '')).startswith(('sf-hook', 'sf-expert'))
    if got is None or needs is None or not hooked:
        return None
    hit = lambda rule: any(fnmatch.fnmatch(rule, w) for need in needs for w in need)
    met = sum(any(fnmatch.fnmatch(r, w) for r in got for w in need) for need in needs)
    return (met / len(needs) if needs else None, sum(not hit(r) for r in got), len(got))


def summarize(rows, needs):
    valid = [r for r in rows if completed(r) is not None]
    done = [r for r in valid if completed(r)]
    k, n = len(done), len(valid)
    lo, hi = wilson(k, n)
    cp = [checks(r) for r in valid]
    costs = [r['cost'] for r in rows if r.get('cost') is not None]
    toks = [t for t in (total_tokens(r) for r in rows) if t is not None]
    turns = [r['turns'] for r in rows if r.get('turns') is not None]
    secs = [r['elapsed_seconds'] for r in rows if r.get('elapsed_seconds') is not None]
    hook = [ms for r in rows for ms in (r.get('hook_ms') or [])]
    ret = [x for x in (retrieval(r, needs.get(task_name(r))) for r in rows) if x]
    rec = [x[0] for x in ret if x[0] is not None]
    fp, delivered = sum(x[1] for x in ret), sum(x[2] for x in ret)
    mean = lambda xs: statistics.fmean(xs) if xs else None
    return dict(attempts=len(rows), errors=len(rows) - n, completed=k, valid=n,
                completion=k / n if n else None, ci=(lo, hi),
                check_rate=sum(a for a, _ in cp) / sum(b for _, b in cp) if cp else None,
                mean_tokens=mean(toks), mean_turns=mean(turns), mean_seconds=mean(secs),
                median_hook_ms=statistics.median(hook) if hook else None,
                mean_cost=mean(costs), total_cost=sum(costs) if costs else None,
                cost_per_success=(sum(costs) / k) if costs and k and len(costs) == len(rows) else None,
                recall=mean(rec), false_positive_rate=(fp / delivered) if delivered else None,
                retrieval_attempts=len(ret))


def _by_task(rows):
    out = defaultdict(list)
    for r in rows:
        out[task_name(r)].append(r)
    return out


def bootstrap_diff(a_rows, b_rows, metric, iters=4000, seed=0):
    """Cluster bootstrap of mean(metric | arm a) - mean(metric | arm b) over shared tasks:
    resample tasks with replacement, then attempts within each task and arm."""
    a, b = _by_task(a_rows), _by_task(b_rows)
    tasks = sorted(set(a) & set(b))
    if not tasks:
        return None, (None, None)

    def values(group):
        return [v for v in (metric(r) for r in group) if v is not None]
    va = {t: values(a[t]) for t in tasks}
    vb = {t: values(b[t]) for t in tasks}
    tasks = [t for t in tasks if va[t] and vb[t]]
    if not tasks:
        return None, (None, None)
    point = statistics.fmean(x for t in tasks for x in va[t]) - statistics.fmean(x for t in tasks for x in vb[t])
    rng = random.Random(seed)
    diffs = []
    for _ in range(iters):
        pick = [rng.choice(tasks) for _ in tasks]
        xa = [rng.choice(va[t]) for t in pick for _ in va[t]]
        xb = [rng.choice(vb[t]) for t in pick for _ in vb[t]]
        diffs.append(statistics.fmean(xa) - statistics.fmean(xb))
    diffs.sort()
    return point, (diffs[int(0.025 * iters)], diffs[int(0.975 * iters) - 1])


def permutation_p(a_rows, b_rows, iters=10000, seed=0):
    """Two-sided p-value for the completion-rate difference, shuffling arm labels within each
    task (so a task that every arm solves contributes no evidence)."""
    a, b = _by_task(a_rows), _by_task(b_rows)
    strata = []
    for t in sorted(set(a) & set(b)):
        xa = [int(completed(r)) for r in a[t] if completed(r) is not None]
        xb = [int(completed(r)) for r in b[t] if completed(r) is not None]
        if xa and xb:
            strata.append((xa, xb))
    if not strata:
        return None
    na = sum(len(x) for x, _ in strata)
    nb = sum(len(y) for _, y in strata)
    observed = sum(sum(x) for x, _ in strata) / na - sum(sum(y) for _, y in strata) / nb
    rng = random.Random(seed)
    extreme = 0
    for _ in range(iters):
        sa = sb = 0
        for xa, xb in strata:
            pool = xa + xb
            rng.shuffle(pool)
            sa += sum(pool[:len(xa)])
            sb += sum(pool[len(xa):])
        if abs(sa / na - sb / nb) >= abs(observed) - 1e-12:
            extreme += 1
    return (extreme + 1) / (iters + 1)


def fmt(v, kind='num'):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return '-'
    if kind == 'pct':
        return f'{v:.0%}'
    if kind == 'usd':
        return f'${v:.3f}'
    if kind == 'int':
        return f'{v:,.0f}'
    return f'{v:.2f}'


def table(groups, needs):
    head = ('| Arm | Valid / attempts | Completed | 95% CI | Hidden checks | Tokens (mean) | API requests | '
            'Seconds | Hook ms (median) | Cost (mean) | Cost per success | Rule recall | False-positive rules |')
    lines = [head, '|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    out = {}
    for arm, rows in groups.items():
        s = summarize(rows, needs)
        out[arm] = s
        lines.append(f"| {arm} | {s['valid']}/{s['attempts']} | {s['completed']} ({fmt(s['completion'], 'pct')}) | "
                     f"{fmt(s['ci'][0], 'pct')}-{fmt(s['ci'][1], 'pct')} | {fmt(s['check_rate'], 'pct')} | "
                     f"{fmt(s['mean_tokens'], 'int')} | {fmt(s['mean_turns'])} | {fmt(s['mean_seconds'], 'int')} | "
                     f"{fmt(s['median_hook_ms'], 'int')} | {fmt(s['mean_cost'], 'usd')} | "
                     f"{fmt(s['cost_per_success'], 'usd')} | {fmt(s['recall'], 'pct')} | "
                     f"{fmt(s['false_positive_rate'], 'pct')} |")
    return lines, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('results', nargs='+', help='JSONL files written by forge/ab.py')
    ap.add_argument('--reference', help='arm every other arm is compared against (default: none if present)')
    ap.add_argument('--by', choices=('difficulty', 'category', 'language', 'kind'), help='also break down by this')
    ap.add_argument('--markdown')
    ap.add_argument('--json')
    a = ap.parse_args()
    rows = []
    for f in a.results:
        rows += [json.loads(l) for l in Path(f).read_text(encoding='utf-8').splitlines() if l.strip()]
    if not rows:
        sys.exit('no results')
    meta = json.loads(MANIFEST.read_text(encoding='utf-8'))['tasks'] if MANIFEST.exists() else {}
    needs = labels()
    arms = list(dict.fromkeys(r['arm'] for r in rows))
    groups = {arm: [r for r in rows if r['arm'] == arm] for arm in arms}
    models = sorted({str(r.get('model')) for r in rows})
    lines = ['# A/B report', '', f"{len(rows)} attempts, {len({task_name(r) for r in rows})} tasks, "
             f"arms: {', '.join(arms)}, model(s): {', '.join(models)}.", '']
    if len(models) > 1:
        lines += ['**Warning: more than one model in these results; arms are not comparable.**', '']
    tab, summary = table(groups, needs)
    lines += tab
    ref = a.reference or ('none' if 'none' in arms else arms[0])
    comparisons = {}
    if ref in groups and len(arms) > 1:
        lines += ['', f'## Against `{ref}`', '',
                  '| Arm | Completion diff | 95% CI (cluster bootstrap) | p (stratified permutation) | '
                  'Token diff | 95% CI | Cost diff | 95% CI |', '|---|---:|---|---:|---:|---|---:|---|']
        for arm in arms:
            if arm == ref:
                continue
            g, r0 = groups[arm], groups[ref]
            d, ci = bootstrap_diff(g, r0, lambda r: None if completed(r) is None else float(completed(r)))
            p = permutation_p(g, r0)
            td, tci = bootstrap_diff(g, r0, total_tokens)
            cd, cci = bootstrap_diff(g, r0, lambda r: r.get('cost'))
            comparisons[arm] = dict(completion_diff=d, completion_ci=ci, p=p, token_diff=td, token_ci=tci,
                                    cost_diff=cd, cost_ci=cci)
            ci_s = lambda c, k: f'{fmt(c[0], k)} to {fmt(c[1], k)}' if c[0] is not None else '-'
            p_s = '-' if p is None else ('<0.001' if p < 0.001 else f'{p:.3f}')
            lines.append(f"| {arm} | {fmt(d, 'pct') if d is not None else '-'} | {ci_s(ci, 'pct')} | "
                         f"{p_s} | {fmt(td, 'int')} | {ci_s(tci, 'int')} | "
                         f"{fmt(cd, 'usd')} | {ci_s(cci, 'usd')} |")
    if a.by:
        lines += ['', f'## By {a.by}', '']
        for value in sorted({meta.get(task_name(r), {}).get(a.by, 'unknown') for r in rows}):
            sub = {arm: [r for r in g if meta.get(task_name(r), {}).get(a.by, 'unknown') == value]
                   for arm, g in groups.items()}
            sub = {k: v for k, v in sub.items() if v}
            lines += [f'**{value}**', ''] + table(sub, needs)[0] + ['']
    lines += ['', 'Completion = every hidden check passed. Rates exclude harness errors. The bootstrap intervals '
              'resample tasks, so they describe what to expect on other tasks like these; with few tasks they are '
              'wide. The permutation p-value is conditional on these tasks (is the arm difference larger than '
              'chance on this task set?) and does not by itself generalize beyond them.']
    text = '\n'.join(lines) + '\n'
    print(text)
    if a.markdown:
        Path(a.markdown).write_text(text, encoding='utf-8')
    if a.json:
        Path(a.json).write_text(json.dumps({'arms': summary, 'reference': ref, 'comparisons': comparisons},
                                           indent=2, default=str) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
