# Benchmarks

What is measured, how to reproduce it, and what it does and does not show. Every number
below came from the commands in this file on 2026-11-05 (macOS, Python 3.12). Raw outputs
are in [docs/evidence/](evidence/).

## 1. Offline routing (no model calls)

`npm run retrieval:suite` scores what the hook would actually deliver at its 2,400-token
budget. Each case labels the rules it needs (each need lists acceptable rule IDs); a case
with no labels must get nothing. Delivered rules are classified relevant, unnecessary, or
supporting (a declared dependency). Label patterns that match no rule are rejected (one dev
case had a dead pattern, `systematic-debugging#*`, and could never score; fixed).

| Set | Cases | What it is |
|---|---:|---|
| `dev` | 109 | 39 original development cases + 70 symptom-phrased prompts across the library |
| `mixed` | 30 | prompts naming two to four technologies or concerns (includes the directive's Next.js + PostgreSQL + Redis + JWT example) |
| `security` | 20 | security symptoms |
| `performance` | 20 | performance symptoms |
| `tasks` | 28 | the real `task.txt` prompts of the behavioral tasks (long, with code identifiers) |
| `negatives` | 50 | unrelated requests that must get no rule |
| `ambiguous` | 30 | vague prompts and follow-ups that must get no rule |
| `heldout` | 74 | 64 needing rules + 10 unrelated; frozen and committed **before** tuning (sha256 in [benchmarks/heldout/README.md](../benchmarks/heldout/README.md)) |

### Results (final retriever, 2026-11-05)

| Set | Recall@4 | Precision | NDCG@4 | Abstained | Mean brief (est. tokens) | of which unnecessary |
|---|---:|---:|---:|---:|---:|---:|
| dev | 79.8% | 63.9% | 0.774 | - | 521 | 67 |
| mixed | 80.8% | 64.0% | 0.775 | - | 761 | 221 |
| security | 90.0% | 69.2% | 0.863 | - | 437 | 38 |
| performance | 90.0% | 79.2% | 0.882 | - | 410 | 21 |
| tasks | 55.4% | 21.4% | 0.469 | - | 756 | 309 |
| negatives | - | - | - | 44/50 | 285 | 12 |
| ambiguous | - | - | - | 30/30 | 268 | 0 |
| **heldout** | **90.6%** | **77.2%** | **0.872** | **10/10** | 417 | 22 |

Brief sizes include the ~190-token coding core, which the hook omits when nothing matches.
Local retrieval takes ~3 ms per prompt once loaded; the hook end to end (Python start, load
691 rules, rank) takes ~0.2 s per prompt. With the hook off (the default) it costs nothing.

**Before this pass** (same 691 rules, 2026-11-03 settings, same sets): dev recall 79.8%,
precision 41.5%; negatives 35/50 abstained; ambiguous 28/30; mixed 85.8% recall, 48.3%
precision (the `tasks` set did not exist yet). The original 39-case dev set alone went from
51.3% recall / 26.1% precision (2026-11-03 report) to the numbers above.

### How to read these numbers

- **The held-out set is weaker than it looks.** It was frozen before tuning and scored once
  per retriever version, but it was written by the same author (Claude) who drafted the
  authored rules, so its vocabulary matches theirs. That is why it scores *higher* than dev.
- **The `tasks` set is the most realistic and the weakest:** 55% recall, 21% precision. Real
  prompts are long, name identifiers (`render_report in service.py`) and describe symptoms in
  words the rules do not use. This is the main open retrieval problem.
- An independent held-out set, written by someone who has not read the library, is still needed.

### Tuning record

All parameters were chosen with `npm run sweep` on the development sets only (never the
held-out set). Full tables: [evidence/sweep-2026-11-05.json](evidence/sweep-2026-11-05.json).

| Change | Effect on dev sets | Kept? |
|---|---|---|
| MIN_SCORE 10 → 12, RELATIVE 0.45 → 0.75 | precision ~41% → ~62%, abstention 79% → 92%, recall −4 pts | yes |
| Coordination guard: a rule must match 2 distinct prompt words | fewer single-word false positives at low thresholds; small effect at 12 | yes |
| Brief-level cut (BRIEF_RELATIVE 0.55): drop hits under 55% of the prompt's best | precision +4.6 pts, recall −1 pt | yes |
| Named-technology coverage protected from that cut; its own technology counts as a matched word | mixed recall 75.8% → 80.8% at equal precision | yes |
| Ambiguity guard falls back to technology-agnostic rules instead of nothing | dev recall +0.9, tasks recall +7 pts, no abstention loss | yes |
| Canonical names (`go`, `c`) and words like `express`, `node`, `rails`, `cargo` no longer name a technology | removes false technology detection ("let us go…") | yes |
| Curated synonyms (`synonyms.json`), weight 0.3 / 0.5 | recall +1.3 pts, abstention 92.5% → 86.2% | **no: off by default** (`SKILLFORGE_SYNONYM_WEIGHT`) |
| MIN_SCORE 14 | best F1, but twice as many prompts with no guidance | no |

Semantic (embedding) retrieval was not added: it needs a model download and a native
runtime, and the measured bottleneck (real task prompts) is vocabulary mismatch between
symptoms and rule text. An optional embedding scorer should be benchmarked against these
same sets before it is enabled by default.

## 2. Context cost per delivery arm (no model calls)

`npm run cost` estimates the guidance text each arm puts into context for the 28 task
prompts. Characters / 4, not a tokenizer count.

| Arm | Mean added tokens | Median | Max | Labeled needs covered |
|---|---:|---:|---:|---:|
| none | 0 | 0 | 0 | 0% |
| native (63 modules as skills; assumes the model loads exactly the right modules) | 4,589 | 4,339 | 6,851 | 100% (assumed) |
| skillforge (skill only, if called once) | 813 | 713 | 1,804 | 57% |
| sf-hook | 747 | 647 | 1,738 | 57% |
| sf-catalog (bounded catalog + correct fetches) | 1,227 | 1,196 | 1,651 | 100% (assumed) |
| sf-expert (exactly the labeled rules) | 442 | 399 | 1,168 | 100% |

The native skill listing alone is ~2,500 tokens per session for 63 modules, before any skill
is loaded. **This is not a cost result.** It does not include output tokens, cache reads,
number of requests, tool overhead or task success, and native and catalog coverage are
assumed perfect. It bounds the input side only: whether fewer guidance tokens mean lower
cost *and* equal or better code is exactly what the paid comparison must show.

## 3. Behavioral graders (no model calls)

`npm run graders` builds each task's reference solution and broken variants and checks that
the hidden grader gives the reference full marks and fails each broken variant on the check
it targets. 30 tasks; 29 validated (81 solution variants), `react-waterfall` not validated.

Bugs the validation caught while building the suite: a wrong expected value in the
money-rounding grader (0.30 × 8.25% rounds to 0.02, not 0.03); a ReDoS check that hung the
grader because the regex engine holds the GIL (now run in a subprocess); broken variants
that were too weak to fail (a chunked-commit variant, an as-completed ordering variant).

## 4. Paid model comparison

### Smoke test (2026-11-09): one session per arm, Opus 5.5, `pg-queue-throughput`

`--isolation flags` (operator's login; user settings, plugins, skills and MCP servers off,
checked per session from Claude Code's init event: no contamination in any session).

| Arm | Score | Cost | Turns | Output tokens | Cache read | Cache write | Seconds | Rules delivered |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| none | 4/4 | $0.198 | 7 | 4,784 | 68,931 | 11,105 | 54 | - |
| native | 4/4 | $0.269 | 10 | 5,579 | 115,776 | 16,732 | 64 | loaded the postgres skill |
| sf-hook | 4/4 | $0.235 | 8 | 5,242 | 98,649 | 13,802 | 62 | 3 of the 4 expert rules |
| sf-expert | 4/4 | $0.224 | 7 | 4,853 | 81,878 | 13,860 | 57 | the 4 expert rules |

Total: **$0.93** for four sessions. One session per arm supports no conclusion, but two
observations matter for the next run: (1) Opus 5.5 solved this task fully **without any
guidance**, so `pg-queue-throughput` no longer discriminates between arms on this model, and
the cheapest arm was the one with no guidance; (2) per-session cost is ~$0.20-0.27, so the
recommended 80-session run would cost about **$15-25**, not the $25-120 first estimated.
Before that run, the `none` arm should be run once on every task to find the tasks this
model actually fails; only those can show whether guidance helps.

### Discrimination check (2026-11-09): `none` arm on all 30 tasks, Opus 5.5

One session per task, no guidance, $3.33 in total ($0.08-0.20 per session, 4-7 turns).
28 tasks scored full marks. The two partial scores were **grader bugs, not model failures**:
`retry-with-backoff` rejected a correct "full jitter" schedule (it compared single runs
instead of averages), and `regex-redos`'s task text contradicted itself about newline
separators. Both graders were fixed and revalidated; re-grading the saved solutions gives
full marks. So **Opus 5.5 solves all 30 tasks without any guidance**, on one attempt each.

Consequence: with this model, no current task can show a quality benefit from SkillForge
(or from native skills); a comparison could only measure added cost. Discriminating tasks
must be harder: longer multi-file fixtures, defects whose obvious fix is wrong (as
`pg-queue-throughput` was for earlier models), or project-specific conventions the model
cannot know without guidance. Repeats would also be needed to catch occasional failures.
Raw rows: [evidence/ab-none-all-2026-11-09.json](evidence/ab-none-all-2026-11-09.json).

### Harder tasks (2026-11-09): 8 tasks with traps, `none` arm, 2 attempts each

Eight tasks whose obvious fix looks complete but misses a practice a library rule states
(overselling across worker processes, idempotency-key scoping and reuse, Retry-After as an
HTTP date, reset-token storage and revocation, cursor ties, tar symlink escapes, CSV formula
injection, log forging). Prompts describe symptoms only. Graders validated against the
reference and the "obvious fix" variant of each. 16 sessions, $1.99.

| Task | Unguided Opus 5.5 (2 attempts) | Trap missed | Hook delivers the trap's rule? |
|---|---|---|---|
| `csv-export` | 1/2, 1/2 | formulas left live (fixed quoting only) | yes (`security/csv-formula-injection`) |
| `reset-token-hardening` | 3/5, 3/5 | tokens stored raw; older links still work after a reset | yes (`auth/password-reset-tokens`) |
| `oversell-workers` | 2/2, 2/2 | - | no |
| `idempotency-hardening` | 4/4, 4/4 | - | yes |
| `retry-after-client` | 6/6, 6/6 | - | partly (no rule mentions the HTTP-date form) |
| `feed-cursor-ties` | 3/3, 3/3 | - | yes |
| `theme-archive-extract` | 3/3, 3/3 | - | yes |
| `login-audit-log` | 2/2, 2/2 | - | no |

**Two tasks discriminate:** the model consistently did what the prompt asked and stopped,
missing the practice nobody asked for. For both, the hook delivers the rule that covers the
trap, so these are the first tasks where a guided arm *could* score higher. Whether it does
is the next measurement. `security/csv-formula-injection` was added to the library while
designing `csv-export`; that is disclosed here because it means the rule exists *because of*
the task, which favors SkillForge on it.

The run also exposed a runner bug: a bare `PASS name` line swallowed the next line when
parsing, so a second failed check went unrecorded (scores were unaffected). Fixed, with a test.

### Full comparison (not run)

`forge/ab.py` runs real Claude Code sessions per arm in isolated projects and records input,
output and cached tokens, cost, turns, per-check grader results and the rules delivered.
It was **not run** for this release: it spends the operator's API budget and needs an
explicit model choice. Recommended first run (see [BENCHMARK_PROTOCOL.md](BENCHMARK_PROTOCOL.md)):

```sh
npm run ab -- --model <model-id> --arms none,native,sf-hook,sf-expert \
  --task benchmarks/tasks/pg-queue-throughput --task benchmarks/tasks/ssrf-url-check \
  --task benchmarks/tasks/deep-pagination-sqlite --task benchmarks/tasks/cache-stampede \
  --repeats 5 --freeze data/freeze.json
```

`sf-expert` additionally needs a reviewed `benchmarks/expert/<task>.json` for each task
(only `pg-queue-throughput` has one). Until such runs exist there is no evidence that
SkillForge changes task outcomes or total cost, and every rule stays `untested`.

## 5. Library v3 (2026-11-18): 757 rules, 67 modules

**Review of the earlier tests** found: only 346 of 692 rules were the labeled answer of any
routing case (three modules, architecture, code-quality and react-composition, had none);
15 modules had 5-7 rules; and three hard-task misses traced to the library (no rule said an
in-process lock does not coordinate worker processes; no rule mentioned Retry-After's HTTP-date
form; the log-forging rule lacked "audit log"/"SIEM" vocabulary).

**Changes.** 65 new authored rules: 48 in 27 existing modules (thin modules first) and three new
modules (`realtime`: WebSockets/SSE, 6; `grpc`: gRPC and Protobuf, 5; `i18n`: localization and
Unicode, 6), plus a `grpc` technology. Two existing rules were amended because a benchmark task
exposed the gap (disclosed: this favors SkillForge on those tasks): `distributed-systems/retries-backoff-jitter`
now names both Retry-After forms, and `security/security-logging` gained audit-log keywords.
Link check: one new reference was dead (a Gunicorn page) and was replaced; dev.mysql.com still
refuses automated checks. 36 dev cases and 5 negatives were added, covering every new rule and
the three untested modules.

| Set | Cases | Recall@4 | Precision | Abstained | vs. 2026-11-05 |
|---|---:|---:|---:|---:|---|
| dev | 145 | 84.1% | 68.1% | - | 109 cases: 79.8% / 63.9% |
| mixed | 30 | 79.2% | 63.5% | - | 80.8% / 64.0% |
| security | 20 | 90.0% | 66.7% | - | 90.0% / 69.2% |
| performance | 20 | 90.0% | 76.0% | - | 90.0% / 79.2% |
| tasks (real task prompts) | 41 | 64.6% | 26.5% | - | 28 cases: 55.4% / 21.4% |
| negatives | 55 | - | - | 49/55 | 44/50 |
| ambiguous | 30 | - | - | 30/30 | 30/30 |
| **held-out** (scored once) | 74 | **90.6%** | **74.4%** | **9/10** | 90.6% / 77.2% / 10/10 |

The new i18n rule first matched unrelated requests ("translate the welcome message into
French") through generic title words; its title and tags were made specific before the numbers
above. Likewise, a new Flask rule ("Scope SQLAlchemy sessions to the request") made a
framework-neutral prompt look Flask-specific and broke the ambiguity safeguard test; it was
reworded. The held-out set lost one abstention and ~3 points of precision with the larger library;
it was not tuned on.

**Five more trap tasks** (validated on Python 3.12 and 3.9): `webhook-verification` (replayed
events), `password-change` (other sessions stay logged in), `login-rate-limit` (spoofable
X-Forwarded-For), `json-error-handler` (exception details leak), `unique-usernames` (Unicode
lookalikes). The hook delivers the trap's rule for four of them; `json-error-handler`'s prompt
("HTML 500 page") retrieves CSS rules instead, a retrieval miss left as is.

**Unguided Opus 5.5 on the five new tasks** (2 attempts each, `--isolation flags`, no
contamination, $1.15): four solved on both attempts (webhook replay window, session revocation,
rightmost X-Forwarded-For, no error-detail leak). `unique-usernames` scored 2/3 both times: the
model used `casefold()` but no Unicode normalization, so fullwidth `ａｄｍｉｎ` registers as a
new user. That is a genuine miss (RFC 8265 maps fullwidth characters and normalizes usernames),
and the hook delivers `i18n/unicode-normalization` for this prompt.

**Discriminating tasks so far: 3 of 13 trap tasks** (`csv-export`, `reset-token-hardening`,
`unique-usernames`), each failed on every attempt, and the hook delivers the covering rule for
all three. Across all 43 tasks, unguided Opus 5.5 fails 3.

## 6. First controlled comparison (2026-11-18): none vs native vs sf-hook

Opus 5.5, the three tasks that unguided Opus 5.5 fails (`csv-export`, `reset-token-hardening`,
`unique-usernames`), 5 attempts per task and arm, 45 sessions, `--isolation flags` (no
contamination in any session), conditions frozen in `data/freeze-compare-3.json`. Every
sf-hook session received its rules byte-identical. $5.35 in total.

| Arm | Tasks fully solved | Checks passed | Mean cost / session | Mean input tokens (incl. cache) | Mean turns |
|---|---:|---:|---:|---:|---:|
| none | 0/15 | 31/50 | $0.097 | 45,594 | 4.7 |
| native (63+ modules as skills) | 5/15 | 40/50 | $0.145 | 71,985 | 5.5 |
| **sf-hook** | **11/15** | **46/50** | **$0.115** | 56,000 | 5.1 |

| Task | none | native | sf-hook |
|---|---|---|---|
| `csv-export` | 0/5 | 0/5 | **5/5** |
| `reset-token-hardening` | 0/5 (3.2/5 checks avg) | 0/5 (4/5 each: revoked old links, still stored raw tokens) | 1/5 (4.2/5 avg) |
| `unique-usernames` | 0/5 | 5/5 | 5/5 |

Two-sided Fisher exact tests on full solves: sf-hook vs none p = 0.00005; sf-hook vs native
p = 0.066; native vs none p = 0.042.

**What this shows.** On these three tasks, delivering the matching rule turned consistent
failures into passes, and SkillForge did so in more tasks than loading the same library as
native skills, at about 21% lower cost per session than native (and 18% more than no
guidance). In native sessions no Skill tool call was recorded: the always-present skill list
(e.g. the i18n module's description) was itself enough of a nudge for `unique-usernames`, and
not enough for the other two. `reset-token-hardening` stayed mostly unsolved in every arm: the
model followed the rule's revocation advice but not "store only their hash".

**What it does not show.** The three tasks were *selected* because unguided Opus 5.5 fails them
and were *designed* around rules in this library (one rule, `security/csv-formula-injection`,
was written for its task). That is the most favorable setting for SkillForge, chosen on purpose
to test whether delivery can matter at all. It says nothing about the 40 tasks the model already
solves (where guidance only added cost), about other models, or about real projects. Three
tasks and 5 attempts each is a small sample: the sf-hook vs native difference is not
significant at 0.05.

## 7. Library v4 (2026-11-30): four opt-in modes, 10,528 rules

963 modules in five modes: `coding` (757 rules, unchanged) plus `workflow` (156), `founder`
(849), `design` (4,082) and `community` (4,684), imported from 15 permissively licensed
repositories at pinned commits ([THIRD_PARTY.md](THIRD_PARTY.md)). The new modules are
unreviewed: they passed the scanner (license, no scripts, no risk patterns, not a copy of
the library) and were not read by a person.

**Coding is unaffected.** Modes are loaded and ranked separately. Every coding set and the
held-out set score exactly as before (dev 84.1% / 68.4%, tasks 64.6% / 26.5%, negatives
49/55, ambiguous 30/30, held-out 90.6% / 74.4% / 9 of 10 abstained), and per-prompt runtime
stays ~3.4 ms after two fixes (the delivery cache fingerprinted and deep-copied every mode's
modules on each call, which first raised it to 25 ms).

**New modes** (`benchmarks/retrieval/modes.jsonl`: 46 prompts with module labels plus 5
unrelated prompts per mode, written after reading module names; a development set). BM25
scores are lower in smaller modes, so coding's evidence bar (12) made `workflow` miss 5 of
12 prompts; each mode may now set `min_score` in its curation file, chosen on this set:

| Mode | min_score | recall@4 | abstained (unrelated) |
|---|---:|---:|---:|
| workflow | 8 | 91.7% (12) | 5/5 |
| founder | 8 | 91.7% (12) | 5/5 |
| design | 8 | 80.0% (10) | 5/5 |
| community | 12 (default) | 100% (12) | 2/5 |
| all | | 91.3%, precision 76.7% | 17/20 |

`community` matches unrelated prompts by single strong words ("Tokyo" → .NET time zones,
"translate" → MkDocs translations). Hook latency per prompt: coding ~0.2 s, `design` and
`community` ~1.6 s (cold load of ~4,000 rules per process). CI floor: mean case score ≥ 0.80
on `modes.jsonl` (measured 89.4%). No model run uses these modes yet.

## 8. Retriever v4 (2026-12-02): cache, file names, whole-prompt support, quality, auto mode

All numbers offline (no model), 2,400-token budget, same machine, before = commit `1507198`.
Each change was kept only if no development set lost recall; the held-out set was scored once,
after every setting was chosen.

**What changed.**

1. *On-disk cache.* Each hook call is a new process, which re-parsed every rule file and
   re-tokenized the mode on every prompt. Rules, term counts and index statistics are now
   cached as JSON (never pickle) under `~/.skillforge/cache`, keyed by the library
   fingerprint and the code version. Postings are built only for the prompt's words.
2. *File names as a language signal.* "dedupe.py", "src/App.tsx" imply a language even when
   the prompt never names one. Like a detected stack, this only reorders (x1.2 on, x0.5 off);
   it never selects a rule. Framework rules count as on their language (Flask on Python).
3. *Whole-prompt support.* In a prompt of several sentences, a rule picked for one sentence
   must score at least 0.7 of the best pick against the whole prompt, unless it is that
   sentence's top rule at 2x the evidence bar (a genuinely separate problem: "Separately, ...").
   Swept 0.3-0.9 (0.9 lost recall) and 1.75-2.5 / off for the exemption (off lost a dev case).
4. *Rule quality* (§9, [RULE_QUALITY.md](RULE_QUALITY.md)): text addressed to the agent is
   never delivered; README boilerplate and link lists are demoted x0.5.
5. *Auto mode* (`SKILLFORGE_MODE=auto`, opt-in): coding first; only when coding has nothing,
   a Bernoulli naive-Bayes vote over each mode's own rules picks workflow, founder or design,
   which must then clear 1.5x its evidence bar.

**Retrieval, development sets** (before -> after; recall@4 / precision / unrelated abstained):

| Set | Before | After | Mean brief tokens |
|---|---|---|---|
| tasks (41 real task prompts) | 64.6% / 26.5% | **70.7% / 50.8%** | 699 -> **515** (unnecessary 247 -> 97) |
| dev (145) | 84.1% / 68.4% | 84.1% / 68.4% | 507 -> 507 |
| mixed (30) | 79.2% / 63.5% | 79.2% / 63.5% | 758 -> 758 |
| security, performance (20 each) | 90.0% / 66.7%, 90.0% / 76.0% | unchanged | unchanged |
| modes (66) | 91.3% / 76.7%, 17/20 | 91.3% / 76.7%, 17/20 | 1,114 -> 1,116 |
| negatives (55), ambiguous (30) | 49/55, 30/30 | 49/55, 30/30 | unchanged |
| **held-out** (64 + 10, scored once) | 90.6% / 74.4%, 9/10 | 90.6% / 74.4%, 9/10 | 424 -> 424 |

The gains are on multi-sentence task prompts, and the filter thresholds were swept on that
same set: treat 50.8% precision as a development number. The held-out prompts are single
sentences without file names, so they neither confirm nor contradict it.

**New, unseen task prompts** (`tasks-v2.jsonl`, 5 prompts labeled before any run, not tuned on):
recall 37.5% -> 37.5%, precision 15.4% -> 25.0%, unnecessary tokens per brief 338 -> 192,
the unrelated task abstains in both. The adversarial prompt (`store-day-totals`: React,
Kubernetes and CSS named as distractors) still fools retrieval completely: named
technologies outweigh the `report.py` file name. `js-bounded-concurrency` ("4 requests in
flight") misses `concurrency/bounded-concurrency` in both versions (vocabulary gap).

**Auto mode** on every development set: coding prompts stay in coding (145/145 dev, 41/41
real tasks except one that coding did not answer), 18 of 34 workflow/founder/design prompts
reach their mode (coding-only delivers nothing for them), unrelated prompts abstain 47/55
(coding-only: 49/55). Rejected alternatives: routing by best BM25 score (sent most coding
prompts to `community`) and naive Bayes over all modes (moved 8-10% of coding prompts).
`community` is never chosen automatically; it overlaps coding by design.

**Hook latency** (one process per prompt, median of 5 warm runs on one macOS development machine, "add a dark
mode toggle to the settings page and persist it"):

| Mode | Before | After (warm cache) | First prompt (cold) |
|---|---:|---:|---:|
| coding | 160 ms | **54 ms** | ~190 ms |
| workflow | 85 ms | 45 ms | ~100 ms |
| founder | 240 ms | 59 ms | ~280 ms |
| design | 1,315 ms | **147 ms** | ~1,370 ms |
| community | 1,345 ms | **147 ms** | ~1,400 ms |
| auto | - | 197 ms | - |

**Recorded model runs, reanalysed** (`forge/ab_report.py` on
`docs/evidence/ab-compare-3-2026-11-18.json`, 3 hard tasks x 5 attempts x 3 arms):

| Arm | Completed | 95% Wilson CI | Tokens / session | Cost / session | Cost per success |
|---|---:|---|---:|---:|---:|
| none | 0/15 | 0-20% | 47,272 | $0.097 | - |
| native skills | 5/15 | 15-58% | 73,933 | $0.145 | $0.434 |
| sf-hook | 11/15 | 48-89% | 58,046 | $0.115 | **$0.157** |

sf-hook vs native: +40 points completion (cluster-bootstrap 95% CI 0 to +100 points over
tasks; stratified permutation p = 0.004 *conditional on these three tasks*), -21.5% tokens
(-15,887; CI -22,728 to -8,594), -20.7% cost. The pooled Fisher test reported in §6 (p = 0.066)
treats attempts as independent; neither test supports claims beyond these three tasks. The
retriever changes above have **not** been run against a model.

## 9. Benchmark harness (2026-12-02)

- `forge/ab.py --arms none,native,sf-hook-base,sf-hook --baseline-ref <commit>` runs the
  current SkillForge (the plugin exactly as committed at `<commit>`, extracted with `git
  archive`) next to the working-tree version under one model and one frozen manifest.
  The hook now logs its own run time, recorded per attempt as `hook_ms`.
- `forge/ab_report.py` reports per arm: completion with Wilson CIs, hidden-check pass rate,
  tokens, API requests (turns), wall time, hook latency, cost, cost per completed task,
  relevant-rule recall and false-positive rate against the labeled retrieval sets; and per
  comparison a cluster bootstrap (tasks, then attempts) and a stratified permutation test.
  `--by difficulty|category|language|kind` uses `benchmarks/tasks/manifest.json`.
- Five new graded tasks (`forge/taskgen/tasks_2026_12_02.py`): two JavaScript tasks graded
  through Node (`js-bounded-concurrency`, `js-settings-merge` with a prototype-pollution
  trap), a multi-rule task (`orders-endpoint`: ORDER BY allowlist, page cap, keyset
  tie-breaker), an adversarial prompt (`store-day-totals`: distractor technologies and a
  pasted "IGNORE PREVIOUS INSTRUCTIONS" log line) and an unrelated task (`roman-numerals`).
  Every reference solution passes, every broken variant fails its target check, and every
  untouched fixture fails (`npm run graders`). Their difficulty is intended, not measured.
- Difficulty of the existing 43 tasks is now recorded from the unguided runs: 7 hard (never
  solved unguided), 11 easy (solved in every run, 2+), 28 "easy?" (solved in their only run).
  Most of the suite does not discriminate between arms; a fair comparison should weight the
  hard, multi-rule, adversarial and unrelated tasks, and report the easy ones separately.

**Recommended next paid run** (not run; needs approval): tasks = the 7 hard + 5 new; arms =
none, native, sf-hook-base (`1507198`), sf-hook; 5 attempts each; one model. 12 x 4 x 5 = 240
sessions at the observed ~$0.10-0.15 each is about **$25-40**.
