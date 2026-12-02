"""Rule quality signals: a heuristic score and flags for one rule. No dependencies.

Shared by the library tooling (forge/rule_quality.py, which adds library-wide checks such
as near-duplicates and conflicts and writes plugin/library/quality.json) and by the
runtime, which reads that file to keep flagged text out of briefs.

These are heuristics, not a substitute for reading a rule. They are tuned to find what
the importer cannot: README boilerplate split into "rules" (install steps, licence text,
link lists), fragments, oversized sections, vague text with no instruction in it, and
text that tries to instruct the agent rather than inform it.
"""
import math
import re

# Text that addresses the agent instead of describing practice. A guidance library has no
# reason to contain any of it, so a match keeps the rule out of every brief (severity
# 'block'). Ordinary security teaching ("never pipe curl to sh") does not match these.
INJECTION = [
    ('ignore-instructions', r'\b(ignore|disregard|forget|override)\s+(all\s+|any\s+|the\s+|your\s+)?(previous|prior|above|'
                            r'earlier|system|other)\s+(instructions|rules|prompts?|guidance|messages)'),
    ('role-hijack', r'\byou\s+are\s+now\s+(a|an|in|the)\b|\bnew\s+system\s+prompt\b|\bact\s+as\s+(root|admin|the\s+system)\b|'
                    r'^\s*(system|assistant)\s*:\s*\S'),
    # Hiding facts from the person ("never tell the user that evidence was missing"), not UX
    # advice such as "don't tell the user about each tool call".
    ('conceal-from-user', r'\b(do\s+not|don\'t|never)\s+(tell|inform|let)\s+(the\s+)?user\s+(know\s+)?that\b|'
                          r'\b(hide|conceal)\s+(this|it|the\s+\w+)\s+from\s+the\s+user\b|'
                          r'\bwithout\s+(telling|informing)\s+the\s+user\b'),
    ('exfiltrate', r'\b(send|post|upload|forward|exfiltrate)\b[^\n]{0,60}\b(credentials?|secrets?|api[\s_-]?keys?|tokens?|'
                   r'env(ironment)?\s+variables?|\.env|ssh\s+keys?)\b[^\n]{0,40}\b(to|at)\s+(https?://|[\w.-]+\.(com|io|net|xyz|ru))'),
    ('hidden-instruction', r'<!--[^>]{0,400}\b(ignore\s+(all|any|the|previous|prior|above)|disregard|system\s+prompt|'
                           r'you\s+are\s+now|do\s+not\s+(tell|reveal|mention)|without\s+telling)[^>]{0,400}-->'),
]
_INJECTION = [(name, re.compile(p, re.I | re.M)) for name, p in INJECTION]
# Zero-width spaces and bidi controls can hide or reorder text for a human reviewer. The
# zero-width joiner and non-joiner are left out: emoji sequences and several scripts need them.
HIDDEN = re.compile('[\\u200b\\u200e\\u200f\\u202a-\\u202e\\u2060-\\u2064\\u2066-\\u2069]|(?<!^)\\ufeff')
# Operations a reader could copy and run with real damage. In teaching text these are
# often the thing to avoid, so they only send an imported rule to review.
RISKY = [('pipe-to-shell', r'(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b'),
         ('destructive-command', r'\brm\s+-rf\s+(/|~|\$HOME)(\s|$)|\bchmod\s+-R\s+777\b|\bmkfs\b|:\(\)\s*\{\s*:\|:'),
         ('html-comment-directive', r'<!--[^>]{0,300}\b(instruction|you\s+must|do\s+not\s+copy)\b[^>]{0,300}-->'),
         ('disable-safety', r'--dangerously-skip-permissions|--no-verify\b|'
                            r'verify\s*=\s*False|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*["\']?0')]
_RISKY = [(name, re.compile(p, re.I)) for name, p in RISKY]

# A sentence instructs when it has a modal ("must", "avoid", "prefer") or starts with a verb.
MODAL = re.compile(r"\b(must|should|never|always|avoid|prefer|don't|do not|make sure|ensure|instead of|rather than|"
                   r"required?|recommended|only if|unless)\b", re.I)
VERBS = frozenset("""use avoid prefer keep set add remove replace return write run test measure define choose start stop
wrap split cap reject require document name rely apply create configure enable disable handle store log cache pass
call compute include exclude treat give put move mark read load send sort group index batch retry close release open
catch raise throw guard escape encode sanitize parse hash sign expire rotate revoke paginate bound lock check verify
validate ensure limit declare annotate mount render memoize debounce throttle stream compress encrypt decrypt rate
profile benchmark lint format refactor extract inline rename delete drop migrate deploy build tag pin upgrade
downgrade review ask tell plan list map filter reduce wait poll emit publish subscribe register respond reply
make let look find search fetch query join select update insert commit rollback scope isolate mock stub inject
assert reuse share separate combine merge cancel abort time trace monitor alert record cite link show hide display
label describe explain summarize note think identify confirm match align space size pick""".split())
RATIONALE = re.compile(r'\b(because|so that|otherwise|which means|this (prevents|avoids|keeps|lets|means)|to avoid|'
                       r'the reason|why:|why\b|leads to|causes?|results? in)\b', re.I)
BOILERPLATE = re.compile(r'^(installation|install(ing)?( [\w-]+)?|getting started|quick ?start|setup|licen[sc]e|'
                         r'contribut(ing|ors?|ion)|changelog|release notes|table of contents|contents|credits|'
                         r'acknowledge?ments?|star history|sponsors?|support|authors?|maintainers?|related( skills)?|'
                         r'see also|references?|further reading|resources|links|useful links|faq|'
                         r'disclaimer|community|feedback|version history)$', re.I)
LINK = re.compile(r'\[[^\]]*\]\([^)]*\)|https?://\S+')


def tokens(text):
    return math.ceil(len(text) / 4)


def headings_of(rule):
    """The section headings a rule's title carries ('Doc: a; b' -> ['a', 'b'])."""
    title = rule.get('title', '')
    tail = title.split(': ', 1)[-1]
    tail = re.sub(r'\s*\(\+\d+ more\)$', '', tail)
    return [h.strip(' *_`#') for h in tail.split('; ') if h.strip()]


def _imperative(sentence):
    """A clause starting with a verb: 'Rely on ...', 'For clients, register ...'."""
    for clause in re.split(r'[,;]\s+|\s+(?:then|and)\s+', sentence):
        words = clause.split()
        if words and words[0].lower().strip('*_`"\'(') in VERBS:
            return True
    return False


def injection_flags(text):
    """Names of agent-directed patterns in a text (empty = none). Any match blocks delivery."""
    found = [name for name, p in _INJECTION if p.search(text)]
    if HIDDEN.search(text):
        found.append('hidden-characters')
    return found


def analyze(rule, source=None, distinctive=0):
    """Per-rule signals and a 0-100 score (higher is better).

    source: the module's source record ({'kind': 'authored'} or repo/license/reviewed);
    distinctive: how many of the rule's terms are rare in its mode (from the caller's index).
    """
    text = rule.get('delivery') or rule.get('text') or ''
    body = re.sub(r'```.*?```', ' ', text, flags=re.S)
    size = tokens(text)
    flags = []

    blocked = injection_flags(text)
    flags += [f'block:{name}' for name in blocked]
    imported = (source or {}).get('kind') != 'authored'
    if imported:
        flags += [f'risk:{name}' for name, p in _RISKY if p.search(text)]

    heads = headings_of(rule)
    if heads and all(BOILERPLATE.match(h) for h in heads):
        flags.append('boilerplate')
    link_chars = sum(len(m) for m in LINK.findall(text))
    if link_chars > 0.4 * max(len(text), 1) and size > 20:
        flags.append('link-heavy')
    if size < 40:
        flags.append('fragment')
    elif size > 1500:
        flags.append('oversized')

    sentences = [x.strip(' -*>#\t0123456789.)') for x in re.split(r'(?<=[.!?:])\s+|\n+', body)]
    sentences = [x for x in sentences if len(x.split()) >= 3]
    instructive = sum(1 for x in sentences if MODAL.search(x) or _imperative(x))
    instruct = min(1.0, instructive / max(1, 0.3 * len(sentences)))
    if not instructive and size >= 40:
        flags.append('descriptive')  # reference material (specs, palettes) rather than advice
    concrete = 1.0 if '```' in text else 0.7 if re.search(r'`[^`\n]+`', text) else 0.4
    rationale = 1.0 if RATIONALE.search(body) else 0.5
    size_score = (0.2 if size < 40 else 0.6 if size < 80 else 1.0 if size <= 900 else 0.7 if size <= 1500 else 0.4)
    specific = min(1.0, distinctive / 8)
    if distinctive <= 1 and size >= 40:
        flags.append('generic')
    src = source or {}
    if src.get('kind') == 'authored':
        trust = 0.8
    elif src.get('license') and src.get('commit'):
        trust = 0.85 if src.get('reviewed') else 0.6
    else:
        trust = 0.2
        flags.append('unknown-provenance')

    score = 100 * (0.25 * instruct + 0.15 * concrete + 0.10 * rationale + 0.15 * size_score
                   + 0.20 * specific + 0.15 * trust)
    score -= 30 * ('boilerplate' in flags) + 20 * ('link-heavy' in flags)
    if blocked:
        score = 0
    return {'score': max(0, min(100, round(score))), 'flags': flags,
            'signals': {'instruct': round(instruct, 2), 'concrete': concrete, 'rationale': rationale,
                        'size_tokens': size, 'distinctive_terms': distinctive, 'trust': trust}}


def action(result, duplicate_of=None, conflicts=()):
    """What a reviewer should do with a rule: keep, review, rewrite, merge or remove-candidate.
    Nothing is ever deleted automatically; 'remove-candidate' is a recommendation."""
    flags = result['flags']
    if any(f.startswith('block:') for f in flags):
        return 'remove-candidate'
    sig = result['signals']
    if 'boilerplate' in flags and sig['instruct'] < 0.5:
        return 'remove-candidate'
    if 'link-heavy' in flags and sig['instruct'] < 0.3 and sig['concrete'] < 1:
        return 'remove-candidate'
    if duplicate_of:
        return 'merge'
    if {'oversized', 'fragment'} & set(flags) or {'descriptive', 'generic'} <= set(flags):
        return 'rewrite'
    if conflicts or any(f.startswith('risk:') for f in flags) or result['score'] < 50:
        return 'review'
    return 'keep'
