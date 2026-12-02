"""Bounded delivery: a brief of complete rules, a catalog of every rule, or rules by ID.

Rules are ranked globally (see retrieval.py) and grouped by module only for display.
Full rule text is delivered verbatim, never summarized or cut mid-example. This is
extractive selection, not a claim of measured model improvement.
"""
import copy
import fnmatch
import hashlib
import json
import math
import os
from collections import Counter
from pathlib import Path

from retrieval import (MIN_SCORE, Context, Index, Taxonomy, interleave, load_rules, rank, read_safe, split_prompt,
                       terms, tokens)

NOTICE = ('\nApply guidance only where it fits the task; preserve required behavior. '
          'Examples are not complete application designs. '
          'Only the units below were delivered in this call.\n')


_CONTEXTS = {}


def _fingerprint(index, root, mode):
    """Identity of a loaded library: the index content plus each rule file's size and mtime.
    A changed file therefore rebuilds the in-process cache instead of serving stale text."""
    # Only the requested mode's modules: the other modes' files are never loaded for it.
    modules = [m for m in index.get('modules', []) if mode is None or m.get('mode') == mode]
    h = hashlib.sha256(json.dumps([index.get('modes'), modules], sort_keys=True, default=str).encode('utf-8'))
    h.update(f'{Path(root).resolve()}|{mode}'.encode('utf-8'))
    for m in modules:
        for rel in [m.get('path', ''), *m.get('references', [])]:
            try:
                st = (Path(root) / rel).stat()
                h.update(f'{rel}:{st.st_size}:{st.st_mtime_ns}'.encode('utf-8'))
            except OSError:
                h.update(f'{rel}:missing'.encode('utf-8'))
    return h.hexdigest()


MAX_CONTEXTS = 8  # loaded libraries kept per process (auto mode needs every mode at once)
_CODE = None


def _code_version():
    """Digest of the code that turns library files into rules and term counts, so a cache
    written by older code is never served to newer code."""
    global _CODE
    if _CODE is None:
        here = Path(__file__).resolve().parent
        h = hashlib.sha256()
        for name in ('retrieval.py', 'delivery.py', 'quality.py'):
            try:
                h.update((here / name).read_bytes())
            except OSError:
                h.update(f'{name}:missing'.encode('utf-8'))
        _CODE = h.hexdigest()
    return _CODE


def cache_dir():
    """Where parsed libraries are cached between hook processes; None when disabled.
    SKILLFORGE_CACHE_DIR=off disables it. Default: ~/.skillforge/cache."""
    raw = os.environ.get('SKILLFORGE_CACHE_DIR', '').strip()
    if raw.lower() in ('off', '0', 'none', 'false'):
        return None
    return Path(raw) if raw else Path.home() / '.skillforge' / 'cache'


_RULE_KEYS = frozenset(('id', 'module', 'path', 'title', 'tags', 'text', 'body', 'keywords', 'refs', 'technologies',
                        'versions', 'delivery', 'requires', 'conflicts', 'evidence', 'quality'))


def _cache_read(path):
    """(rules, docs, stats) from a cache file, or None if it is missing or malformed. The file is
    JSON (never pickle), so a tampered cache can at worst change text, not run code."""
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        rules, docs, stats = data['rules'], data['docs'], data['stats']
        if not (isinstance(rules, list) and isinstance(docs, list) and len(rules) == len(docs)
                and isinstance(stats, dict) and len(stats.get('lengths', ())) == len(rules)
                and len(stats.get('fields', ())) == len(rules) and isinstance(stats.get('df'), dict)):
            return None
        for r in rules:
            if not isinstance(r, dict) or not set(r) <= _RULE_KEYS | {'_body', '_delivery'}:
                return None
            # Repeated strings are stored once: body and delivery default to the rule text.
            r['body'] = r['text'] if r.pop('_body', False) else r['body']
            r['delivery'] = r['text'] if r.pop('_delivery', False) else r.get('delivery', r['text'])
        return rules, [Counter(d) for d in docs], stats
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _cache_write(path, rules, docs, stats):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        slim = []
        for r in rules:
            s = {k: v for k, v in r.items() if k in _RULE_KEYS}
            if s.get('body') == s['text']:
                s.pop('body'); s['_body'] = True
            if s.get('delivery') == s['text']:
                s.pop('delivery'); s['_delivery'] = True
            slim.append(s)
        tmp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
        tmp.write_text(json.dumps({'rules': slim, 'docs': [dict(d) for d in docs], 'stats': stats}, separators=(',', ':')),
                       encoding='utf-8')
        tmp.replace(path)
        # One cache file per mode and library location: older versions are removed.
        for old in path.parent.glob(path.name.rsplit('-', 1)[0] + '-*.json'):
            if old != path:
                old.unlink(missing_ok=True)
    except OSError:
        pass  # a read-only home directory only costs speed


def _load(index, root, mode, key):
    """Rules and their term counts, from the on-disk cache when it matches this library."""
    folder = cache_dir()
    where = hashlib.sha256(str(Path(root).resolve()).encode('utf-8')).hexdigest()[:12]
    path = folder / f'{mode}-{where}-{key[:24]}.json' if folder else None
    cached = _cache_read(path) if path and path.exists() else None
    if cached:
        return cached
    rules = load_rules(index, root, mode)
    docs = Index.term_counts(rules)
    stats = Index.statistics(rules, docs)
    if path and rules:
        _cache_write(path, rules, docs, stats)
    return rules, docs, stats


def library(index, root, mode, with_context=False):
    """(mode config, rules[, retrieval context]). Loaded rules and their term counts are
    cached in this process and on disk (cache_dir()), keyed by the library fingerprint and
    the code version; each hook call is a new process, so the disk cache is what saves the
    parse on every prompt."""
    cfg = index['modes'].get(mode)
    if cfg is None:
        raise ValueError(f"unknown mode: {mode!r}; available: {', '.join(index['modes'])}")
    key = hashlib.sha256((_fingerprint(index, root, mode) + _code_version()).encode('utf-8')).hexdigest()
    if key not in _CONTEXTS:
        rules, docs, stats = _load(index, root, mode, key)
        while len(_CONTEXTS) >= MAX_CONTEXTS:
            _CONTEXTS.pop(next(iter(_CONTEXTS)))
        _CONTEXTS[key] = (rules, Context(index, rules, root, docs=docs, stats=stats) if rules else None)
    rules, context = _CONTEXTS[key]
    if context is not None:
        context.min_score = cfg.get('min_score')
        if context.excluded:
            # Kept out of every brief, catalog and fetch; the files stay in the library.
            rules = [r for r in rules if r['id'] not in context.excluded]
    return (cfg, rules, context) if with_context else (cfg, rules)


AUTO_DEFAULT = 'coding'
# Modes auto mode may fall back to. community is left out: it is a broad coding collection,
# so its vocabulary overlaps coding's and routing to it was mostly wrong (BENCHMARKS.md §8).
AUTO_FALLBACK = ('workflow', 'founder', 'design')
# A fallback mode must clear this multiple of its own evidence bar. Swept 1-2 on the
# development sets: 1.5 kept coding prompts in coding and abstained on 96/105 unrelated ones.
AUTO_MARGIN = float(os.environ.get('SKILLFORGE_AUTO_MARGIN', '1.5'))


def _mode_index(index, mode):
    return dict(index, modules=[m for m in index['modules'] if m.get('mode') == mode])


def strength(index, root, mode, subtasks, stack=(), split=True):
    """The best ranked rule's score in a mode divided by that mode's evidence bar (0 when the
    mode would deliver nothing). Ranking only; nothing is built."""
    sub = _mode_index(index, mode)
    _, rules, context = library(sub, Path(root), mode, with_context=True)
    parts = [p for task in subtasks for p in (split_prompt(task) if split else [task])]
    if not rules or not parts:
        return 0.0
    picks = interleave(rank(sub, None, parts, stack, context=context))
    env = os.environ.get('SKILLFORGE_MIN_SCORE')
    bar = float(env) if env else (context.min_score or MIN_SCORE)
    return round(max((s for s, _ in picks if s is not None), default=0.0) / bar, 3)


def mode_likelihoods(index, root, text, modes):
    """{mode: log-likelihood of the prompt's words}, from the share of each mode's rules that
    contain each word (Bernoulli naive Bayes over the library itself; no training data)."""
    words = set(terms(text))
    out = {}
    for mode in modes:
        _, rules, context = library(_mode_index(index, mode), Path(root), mode, with_context=True)
        if not rules:
            continue
        df, n = context.idx.df, len(rules)
        out[mode] = sum(math.log((df.get(w, 0) + 0.5) / (n + 1)) for w in words)
    return out


def choose_mode(index, root, subtasks, stack=(), split=True):
    """(mode, details). Coding first: only when coding would deliver nothing does auto mode
    consider the workflow, founder and design modes, choosing the one whose rules use the
    prompt's words most and delivering from it only if its evidence is strong."""
    default = AUTO_DEFAULT if AUTO_DEFAULT in index['modes'] else next(iter(index['modes']))
    first = strength(index, root, default, subtasks, stack, split)
    details = {'strengths': {default: first}}
    if first >= 1:
        return default, details
    fallback = [m for m in AUTO_FALLBACK if m in index['modes'] and m != default]
    likely = mode_likelihoods(index, root, ' '.join(subtasks), fallback)
    if not likely:
        return default, details
    best = max(sorted(likely), key=likely.get)
    details['likelihood_choice'] = best
    details['strengths'][best] = strength(index, root, best, subtasks, stack, split)
    return (best if details['strengths'][best] >= AUTO_MARGIN else default), details


def closure(rule, by_id, active=()):
    """The rule plus its declared dependencies, dependencies first. Raises on a cycle."""
    if rule['id'] in active:
        raise ValueError(f"rule dependency cycle through {rule['id']}")
    out = []
    for dep in rule.get('requires', []):
        if dep not in by_id:
            raise ValueError(f"{rule['id']} requires unknown rule {dep}")
        out += [r for r in closure(by_id[dep], by_id, (*active, rule['id'])) if r not in out]
    return out + [rule]


def build_brief(index, root, mode, subtasks, stack=(), budget=None, emitted=(), delivery='rules',
                split=False, abstain_empty=False, rule_ids=None):
    """Return text, content-addressed session keys, and a machine-readable audit.

    subtasks are ranked separately and interleaved, so each gets its best rule first.
    split=True also splits each into sentences (for a raw prompt). abstain_empty=True
    returns an empty brief when no rule matches, instead of the core alone.
    rule_ids delivers exactly those rules instead of ranking (the expert-selection arm).

    A rule is delivered together with every rule it declares it requires, or not at all;
    a rule that conflicts with one already delivered is refused. The budget covers the
    whole serialized brief. Cached units are omitted only when their path AND content
    match what this session already received.
    """
    if delivery not in ('rules', 'modules'):
        raise ValueError('unknown delivery mode')
    root = Path(root)
    # A private copy of this mode's part of the index (other modes are never read here).
    index = dict(index, modules=copy.deepcopy([m for m in index['modules'] if m.get('mode') == mode]))
    cfg, rules, context = library(index, root, mode, with_context=True)
    by_id = {r['id']: r for r in rules}
    budget = cfg['budget_tokens'] if budget is None else budget
    if budget <= 0:
        raise ValueError('budget must be positive')
    if rule_ids is not None:
        unknown = [i for i in rule_ids if i not in by_id]
        if unknown:
            raise ValueError(f"unknown rule IDs: {', '.join(unknown)}")
        ranked = [('(fixed selection)', [(None, by_id[i]) for i in rule_ids])]
    else:
        parts = [p for task in subtasks for p in (split_prompt(task) if split else [task])]
        ranked = rank(index, None, parts, stack, context=context) if rules and parts else []
    picked = interleave(ranked)
    by_name = {m['name']: m for m in index['modules']}
    core = by_name.get(cfg['core'])
    if core is None:
        raise ValueError(f"core module {cfg['core']!r} is missing")

    header = f'# SkillForge brief: {mode}\nDelivery: {delivery}. Budget: {budget} estimated tokens (characters / 4).\n'
    if tokens(header + NOTICE) > budget:
        raise ValueError('budget too small for brief envelope')

    def block(module, path, body, rule=None, required_by=None):
        notes = [attribution(module)] if module.get('source') else []
        if rule:
            notes.append(f"evidence: {rule.get('evidence', 'untested')}")
            if required_by:
                notes.append(f'needed by {required_by}')
        title = f"{rule['id']}: {rule['title']}" if rule else f"{module['name']} / {path}"
        origin = '\n_' + ' · '.join(n for n in notes if n) + '_' if notes else ''
        return f'\n## {title}{origin}\n\n{body.strip()}\n'

    def entry(module, path, body, score, rule_id, required_by=None):
        digest = hashlib.sha256(body.encode('utf-8')).hexdigest()
        return {'id': rule_id, 'module': module['name'], 'path': path, 'sha256': digest,
                'relevance': score, 'required_by': required_by, 'key': f'unit:{path}:{digest}'}

    size = len(header + NOTICE)
    placed, keys, seen_body, delivered, audit, done = [], set(), set(), set(), [], set()

    def commit(group):
        """Place a group of (entry, block) all together if it fits the budget."""
        nonlocal size
        new = [(e, b) for e, b in group if e['key'] not in emitted and e['sha256'] not in seen_body]
        cost = sum(len(b) for _, b in new)
        if -(-(size + cost) // 4) > budget:
            return False
        size += cost
        for e, b in group:
            keys.add(e['key'])
            delivered.add(e['module'])
            if any(e is n for n, _ in new):
                placed.append((e, b))
                seen_body.add(e['sha256'])
                e['result'] = 'delivered'
            else:
                e['result'] = 'session hit' if e['key'] in emitted else 'duplicate content'
        return True

    core_body = read_safe(root, core['path'])
    core_entry = entry(core, core['path'], core_body, None, core['name'])
    audit.append(core_entry)
    if not commit([(core_entry, block(core, core['path'], core_body))]):
        raise ValueError('budget too small for complete core and envelope')

    if delivery == 'rules':
        for score, rule in picked:
            if rule['id'] in done:
                continue
            members = [r for r in closure(rule, by_id) if r['id'] not in done]
            group = []
            for r in members:
                dep_of = rule['id'] if r is not rule else None
                module = by_name[r['module']]
                text = context.delivered_text(r) if context else r.get('delivery', r['text'])
                e = entry(module, r['path'], text, score if r is rule else None, r['id'], dep_of)
                audit.append(e)
                group.append((e, block(module, r['path'], text, r, dep_of)))
            clash = [c for r in members for c in r.get('conflicts', []) if c in done]
            clash += [d for d in done for r in members if r['id'] in by_id[d].get('conflicts', [])]
            if clash:
                for e, _ in group:
                    e['result'] = f'refused: conflicts with {clash[0]}'
            elif commit(group):
                done.update(r['id'] for r in members)
            else:
                for e, _ in group:
                    e['result'] = 'over budget' if len(group) == 1 else 'over budget (with its dependencies)'
    else:
        # Delivery ablation: each matched module's full MODULE.md plus the matched rule paths.
        for name in dict.fromkeys(r['module'] for _, r in picked):
            m = by_name[name]
            body = read_safe(root, m['path'])
            paths = [r['path'].split('#')[0] for _, r in picked if r['module'] == name]
            if any(p != m['path'] for p in paths):
                body += '\nRelevant reference files (read before applying this index):\n'
                body += ''.join(f'- {(root / p).resolve()}\n' for p in dict.fromkeys(paths) if p != m['path'])
            e = entry(m, m['path'], body, max((s or 0) for s, r in picked if r['module'] == name), name)
            audit.append(e)
            if not commit([(e, block(m, m['path'], body))]):
                e['result'] = 'over budget'

    # Read in module order; within a module, dependencies stay ahead of what needs them.
    order = list(dict.fromkeys(e['module'] for e, _ in placed))
    out = header + ''.join(b for name in order for e, b in placed if e['module'] == name)
    for e in audit:
        e.pop('key')
    if abstain_empty and not any(e['result'] == 'delivered' for e in audit[1:]):
        brief = ''
    else:
        brief = out + NOTICE
    matched = [e for e in audit[1:] if e['result'] in ('delivered', 'session hit')]
    log = {'mode': mode, 'budget': budget, 'subtasks': list(subtasks), 'stack': list(stack), 'delivery': delivery,
           'parts': [{'text': part, 'rules': [{'id': r['id'], 'score': s} for s, r in hits]} for part, hits in ranked],
           'misses': [part for part, hits in ranked if not hits],
           'units': audit, 'delivered_modules': sorted(delivered) if brief else [],
           'matched_rules': [e['id'] for e in matched],
           'estimated_output_tokens': tokens(brief), 'output_chars': len(brief)}
    return brief, keys, log


def attribution(module):
    """'repo@commit12 (license)' for imported modules, 'authored (license)' for packs."""
    src = module.get('source') or {}
    if not src:
        return ''
    lic = src.get('license') or 'license unknown'
    if src.get('kind') == 'authored':
        return f"SkillForge-authored ({lic})"
    return f"{src.get('repo')}@{str(src.get('commit', ''))[:12]} ({lic})"


CATALOG_INTRO = ('When one fits the task, fetch its full text before changing code (ID = <module>/<name>):\n'
                 '  {fetch} --rule <id> [--rule <id> ...]\n'
                 'Fetch only rules that fit; each costs roughly 150-800 tokens. Most tasks need none or a few.')


def catalog_text(index, root, mode, fetch_command, module=None, budget=2400, stack=()):
    """The menu of rules at a small, bounded cost.

    Full form (no budget, or the whole catalog fits): one line per rule under its module.
    Two-level form (the full catalog would exceed `budget` estimated tokens): one line per
    module with its rule count, then full rule lists for the modules on the detected
    stack while they fit; `--catalog <module>` lists the rest. module=NAME lists just
    that module's rules.
    """
    _, rules = library(index, Path(root), mode)
    by_module = {}
    for r in rules:
        by_module.setdefault(r['module'], []).append(r)
    info = {m['name']: m for m in index['modules']}
    if module is not None:
        if module not in by_module:
            raise ValueError(f"unknown module {module!r}; run --catalog for the list")
        by_module = {module: by_module[module]}

    def rule_lines(name, group):
        cap = info[name].get('capability')
        out = [f"\n## {name}" + (f" ({cap})" if cap else '')]
        out += [f"{r['id'][len(name) + 1:]}: {r['title'].split(': ', 1)[-1][:90]}" for r in group]
        return out

    head = [f'# SkillForge catalog: {mode}',
            f'{sum(len(g) for g in by_module.values())} curated rules in {len(by_module)} modules.',
            CATALOG_INTRO.format(fetch=fetch_command)]
    full = head + [line for name, group in by_module.items() for line in rule_lines(name, group)]
    text = '\n'.join(full) + '\n'
    if module is not None or tokens(text) <= budget:
        return text
    lines = head + [f'List one module\'s rules with: {fetch_command} --catalog <module>', '', '## modules']
    for name, group in by_module.items():
        cap = info[name].get('capability') or ''
        lines.append(f"{name} ({len(group)}): {cap}"[:110])
    tax = Taxonomy.load(root)
    stack = tax.closure({tax.canon(s) for s in stack})
    for name, group in by_module.items():
        own = {tax.canon(t) for t in info[name].get('technologies', [])}
        if stack and own & stack:
            extra = rule_lines(name, group)
            if tokens('\n'.join(lines + extra) + '\n') <= budget:
                lines += extra
    return '\n'.join(lines) + '\n'


def get_rules(index, root, mode, ids):
    """Full text of the named rules. Accepts module/id or an unambiguous id suffix."""
    _, rules, context = library(index, Path(root), mode, with_context=True)
    by_id = {r['id']: r for r in rules}
    out, missing = [], []
    for want in ids:
        rule = by_id.get(want)
        if rule is None:
            hits = [r for r in rules if r['id'].endswith(want) or r['id'].endswith('/' + want)
                    or fnmatch.fnmatch(r['id'], want)]
            rule = hits[0] if len(hits) == 1 else None
        if rule is None:
            missing.append(want)
            continue
        text = context.delivered_text(rule) if context else rule.get('delivery', rule['text'])
        out.append(f"## {rule['id']}: {rule['title']}\n\n{text.strip()}\n")
    return '\n'.join(out), missing
