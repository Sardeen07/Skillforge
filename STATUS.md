# Status

Last updated 2026-12-02. Detailed results: [docs/BENCHMARKS.md](docs/BENCHMARKS.md). Release
record: [docs/RELEASE_REPORT.md](docs/RELEASE_REPORT.md). Earlier handoffs: [docs/history/](docs/history/).

## Where things stand

**The hypothesis** (a small, well-chosen set of curated rules gives better code per dollar
than native skill loading) **is still untested with a model.** What exists now:

- A 757-rule coding library in 66 modules plus the coding core: 581 authored rules in 60 packs
  (each citing the official reference it was checked against, drafted with Claude and
  **pending human review**) and 176 rules from five pinned, MIT-licensed upstream modules.
  Every rule is `evidence: untested`. The validator passes (0 errors, 2 reviewed notices).
- A deterministic local retriever with technology detection, a coordination guard,
  multi-technology coverage, an ambiguity guard and a brief-level relevance cut, tuned on
  development sets only. No LLM or embedding calls; ~3 ms per prompt after load, ~0.2 s
  per prompt end to end through the hook.
- A benchmark suite: 109 dev, 30 mixed, 20 security, 20 performance, 28 task-prompt,
  50 negative and 30 ambiguous routing cases; a 74-case held-out set frozen before tuning;
  30 behavioral coding tasks (29 with validated graders); an offline context-cost tool;
  and the A/B runner for paid comparisons.

## Measured (offline, no model)

| | Recall@4 | Precision | Abstained |
|---|---:|---:|---:|
| Development sets (dev, mixed, security, performance) | 80-90% | 64-79% | - |
| Real task prompts (28) | 55.4% | 21.4% | - |
| Unrelated prompts (50) / vague prompts (30) | - | - | 44/50 / 30/30 |
| **Held-out (74, frozen before tuning, same author as the rules)** | **90.6%** | **77.2%** | **10/10** |

Offline context per task prompt: the hook adds ~750 estimated tokens of guidance; the same
library as native skills ~4,600 (of which ~2,500 is the always-present skill listing). This
is input text size, not model usage or cost.

## What these numbers do not show

- **Nothing about code quality or API cost.** No paid run has been made. Output tokens,
  cached tokens, request counts, task success and cost per arm are unknown.
- The held-out set shares its author with the authored rules, so it overstates retrieval on
  real prompts. The task-prompt set (55% / 21%) is the more realistic signal and the main
  retrieval weakness: long prompts with code identifiers and symptom words the rules lack.
- Whether the new behavioral tasks discriminate between arms (a model's default answer must
  be wrong) has been designed for, not measured.
- Authored rules have automated checks (structure, references on reviewed hosts, safety
  scan, duplicates) but no human technical review yet.

## First paid data (2026-11-09)

A 4-session smoke test on Opus 5.5 (`pg-queue-throughput`, one session per arm): every arm
scored 4/4, costs $0.20-0.27 per session, and the no-guidance arm was cheapest. The task no
longer discriminates on this model. Details: docs/BENCHMARKS.md §4.

## First controlled comparison (2026-11-18)

On the 3 tasks unguided Opus 5.5 fails (5 attempts each): sf-hook solved 11/15, native
skills 5/15, no guidance 0/15; mean cost $0.115 / $0.145 / $0.097 per session. Favorable,
self-selected conditions; see docs/BENCHMARKS.md §6 before quoting it.

## Library expansion (2026-11-30)

Four opt-in modes added next to `coding`: `workflow` (ponytail, napkin, superpowers and
claude-mem workflow skills), `founder` (5 founder skill collections), `design` (style skills
plus 282 DESIGN.md files of known products) and `community` (github/awesome-copilot). 963
modules, 10,528 rules in total. The 9,771 new rules are **unreviewed imports** that passed
the scanner. Coding retrieval and the held-out set are unchanged; the new modes reach 91.3%
recall@4 on a 66-prompt development set. Select one with `SKILLFORGE_MODE` or
`compose.py --mode`. Details: docs/BENCHMARKS.md §7.

## Retriever v4 (2026-12-02)

Offline only; not yet run against a model. Details: docs/BENCHMARKS.md §8-9.

- **Hook latency** cut by an on-disk JSON cache of parsed rules and index statistics:
  coding 160 -> 54 ms per prompt, design and community ~1.3 s -> 147 ms (warm).
- **Real task prompts:** precision 26.5% -> 50.8%, recall 64.6% -> 70.7%, mean brief 699 -> 515
  estimated tokens (whole-prompt support filter plus file names such as `report.py` as a
  language signal). Every other development set and the held-out set are unchanged. The
  filter was tuned on that same set; on 5 new, untuned task prompts precision rose 15.4% ->
  25.0% with recall unchanged (37.5%).
- **Rule quality:** every rule scored (`forge/rule_quality.py`, report in
  `forge/curation/quality/`). 1 rule is kept out of briefs for text addressed to the agent,
  88 boilerplate or link-list sections are demoted, 91 near-duplicates, 48 rewrite and 180
  review candidates are listed. Nothing was deleted.
- **Auto mode** (`SKILLFORGE_MODE=auto`, opt-in): coding first, then workflow, founder or
  design only when coding has nothing. Coding prompts stay in coding; 18 of 34 non-coding
  development prompts reach their mode.
- **Harness:** a `sf-hook-base` arm (the plugin at a pinned commit) for current-vs-improved
  runs, `forge/ab_report.py` (Wilson CIs, cluster bootstrap, stratified permutation, cost per
  success, retrieval recall and false positives), a task manifest with measured difficulty,
  and 5 new graded tasks (2 JavaScript, multi-rule, adversarial, unrelated).

## Targeted rule review (2026-12-02)

Claude Opus 5.5 reviewed 1,499 rules: all 757 coding rules, the 405 the heuristics flagged, the
137 delivered on benchmark prompts, and a random sample of 200 of the rest. Coding: 734
correct, 15 wrong (mostly broken code examples), 7 outdated. In the random sample, 20.6% of
checkable rules had a problem (95% CI 14-29%). Two rules address the agent or reviewer and
were excluded. Approved and applied the same day: 6 authored coding rules corrected, 31
imported rules get an appended correction, 41 excluded, 160 vague rules demoted. Coding and
held-out retrieval unchanged; `modes.jsonl` recall 91.3% -> 84.8% because three labels named
rejected rules. This is a model review, not human review (docs/RULE_QUALITY.md).

## Next feedback loop

0. **Compare arms on the discriminating tasks.** The `none` arm solved all 30 original tasks
   on Opus 5.5. Of 8 harder tasks added on 2026-11-09, two defeat it on both attempts
   (`csv-export`, `reset-token-hardening`); of 5 more added on 2026-11-18, one more does
   (`unique-usernames`). The hook delivers the covering rule for all three. Next: `none,
   native, sf-hook` (and `sf-expert` once its lists are reviewed) on those three, 5 repeats each.
1. **Paid comparison, small and frozen:** `none, native, sf-hook, sf-expert` on 4-6 tasks,
   5 repeats, one pinned model, `--freeze` (command in docs/BENCHMARKS.md §4). Needs expert
   lists reviewed for each task. Record tokens (input/output/cached), cost and grader checks.
2. **Human review** of the authored packs, highest-traffic modules first; record reviewer and
   date in each `SOURCE.json`.
3. **Independent held-out set** from someone who has not read the library.
4. Improve routing on real task prompts (identifier-aware tokenization, symptom vocabulary
   in `keywords`), measured on the `tasks` set and then the held-out set once.
