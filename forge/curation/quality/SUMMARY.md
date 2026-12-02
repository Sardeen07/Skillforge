# Rule quality report

Generated 2026-12-02 by `forge/rule_quality.py` over 10,528 rules. Scores are heuristic (0-100); actions are recommendations for a person. Nothing is deleted.

| Mode | Rules | Median score | keep | review | rewrite | merge | remove-candidate |
|---|---:|---:|---:|---:|---:|---:|---:|
| coding | 757 | 83 | 752 | 4 | 1 | 0 | 0 |
| community | 4,684 | 78 | 4,514 | 42 | 23 | 21 | 84 |
| design | 4,082 | 66 | 3,904 | 89 | 19 | 69 | 1 |
| founder | 849 | 69 | 794 | 47 | 3 | 1 | 4 |
| workflow | 156 | 80 | 154 | 0 | 2 | 0 | 0 |

## Model review (1,499 rules, forge/curation/review/)

| Verdict | Rules |
|---|---:|
| correct | 1,014 |
| not-checkable | 247 |
| vague | 160 |
| wrong | 60 |
| outdated | 16 |
| harmful | 2 |

Heuristic and model review agree on keep vs act for 1,215 of 1,499 reviewed rules.

## Flags

| Flag | Rules |
|---|---:|
| descriptive | 1,996 |
| generic | 106 |
| link-heavy | 98 |
| near-duplicate | 91 |
| boilerplate | 56 |
| oversized | 23 |
| conflict-candidate | 4 |
| risk | 4 |
| block | 1 |

## Kept out of briefs (text addressed to the agent)

- `anti-ui-slop/uizze-reference-policy#overview` (community): block:conceal-from-user

## Conflict candidates (first 25)

- `design-coinbase/iteration-guide` vs `design-cohere/iteration-guide` on "document"
- `design-dji/layout` vs `design-nerdwallet/layout` on "crop"
- `distributed-systems/cache-aside-invalidation` vs `nextjs/fetch-caching-explicit` on "cach"
- `nextjs/fetch-caching-explicit` vs `distributed-systems/cache-aside-invalidation` on "cach"

## Lowest-scoring rules per mode (first 10)

**coding**

- 44 `go/loop-variable-capture` review: descriptive
- 45 `fastapi/dependencies-for-resources` rewrite: descriptive, generic
- 46 `concurrency/async-vs-threads-choice` review: descriptive
- 50 `performance-profiling/use-method-resources` keep: descriptive
- 52 `concurrency/immutable-shared-data` keep: descriptive
- 52 `mobile-architecture/crash-and-performance-monitoring` keep: descriptive
- 52 `mobile-architecture/mobile-feature-flags-kill-switch` keep: descriptive
- 52 `observability/red-use-metrics` keep: descriptive
- 52 `postgres/lock-skip-locked` keep: descriptive
- 52 `react-performance/js-set-map-lookups` keep: descriptive

**community**

- 0 `anti-ui-slop/uizze-reference-policy#overview` remove-candidate: block:conceal-from-user
- 0 `batch-files/msys2#getting-started` remove-candidate: boilerplate, link-heavy, descriptive
- 0 `java-add-graalvm-native-image-support/references` remove-candidate: boilerplate, link-heavy, descriptive
- 0 `mvvm-toolkit-di/references` remove-candidate: boilerplate, link-heavy, descriptive
- 0 `phoenix-tracing/references` remove-candidate: boilerplate, link-heavy, descriptive
- 2 `msstore-cli/references` remove-candidate: boilerplate, link-heavy, descriptive
- 2 `slang-shader-engineer/language-reference#table-of-contents` remove-candidate: boilerplate, link-heavy, descriptive
- 2 `spring-boot-4-migration/11-checklist-pitfalls-resources#resources` remove-candidate: boilerplate, link-heavy, descriptive
- 5 `em-dash/further-reading` remove-candidate: boilerplate, link-heavy, descriptive
- 5 `gsap-framer-scroll-animation/gsap#table-of-contents` remove-candidate: boilerplate, link-heavy, descriptive

**design**

- 20 `design-uber/links` remove-candidate: boilerplate, descriptive
- 38 `geometric/DESIGN#overview` rewrite: descriptive, generic
- 40 `corporate/DESIGN#overview` review: descriptive
- 40 `design-linear-app/shapes` rewrite: descriptive, generic
- 40 `design-stripe/buttons` rewrite: descriptive, generic
- 40 `levels/DESIGN#overview` review: descriptive
- 40 `power/DESIGN#overview` review: descriptive
- 40 `premium/DESIGN#overview` review: descriptive
- 40 `sleek/DESIGN#overview` review: descriptive
- 40 `spacious/DESIGN#overview` review: descriptive

**founder**

- 24 `lead-magnet-generator/references` remove-candidate: boilerplate, generic
- 27 `outreach-specialist/references` remove-candidate: boilerplate, generic
- 35 `viral-hook-creator/references` remove-candidate: boilerplate
- 38 `daily-product-digest/when-to-use` rewrite: descriptive, generic
- 38 `linkedin-writer/references` review: boilerplate, generic
- 40 `feedback-synthesis/when-to-use` review: descriptive
- 40 `founder-thought-leadership/examples` review: descriptive
- 40 `partnership-outreach/co-marketing-proposal-structure` review: descriptive
- 40 `prd-writing/when-to-use` review: descriptive
- 40 `viral-hook-creator/hook-patterns#8-steal-my-process` review: descriptive

**workflow**

- 40 `diagnosing-superpowers/issue#debug-log-or-conversation-transcript` rewrite: descriptive, generic
- 52 `diagnosing-superpowers/case#discovered-sources-and-record-meanings` keep: -
- 52 `diagnosing-superpowers/case#problem-statement-agreed-with-your-human-partner` keep: descriptive
- 52 `using-git-worktrees/quick-reference` keep: descriptive
- 54 `finishing-a-development-branch/step-4-present-options` keep: generic
- 55 `diagnosing-superpowers/bundle-README#what-this-is` keep: descriptive
- 59 `ponytail-debt/output` keep: -
- 60 `memory-engine/hooks` keep: descriptive
- 62 `requesting-code-review/how-to-request` keep: -
- 63 `memory-engine/commands-36-files-18-pairs-en-zh` keep: -

