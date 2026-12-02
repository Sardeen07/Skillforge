# Troubleshooting

**Nothing is injected on my prompts.** The hook is off by default. Set
`SKILLFORGE_HOOK=brief` (or `catalog`) in the environment Claude Code starts from, then run
`/forge-status`. If the last entry says "abstained", retrieval found no rule with enough
evidence: that is intended for vague or unrelated prompts. Name the technology or the symptom.

**`/forge-status` says no brief has been logged.** The hook did not run or could not find
Python. Run the launcher by hand:

```sh
echo '{"hook_event_name":"UserPromptSubmit","session_id":"x","prompt":"postgres workers block each other"}' | SKILLFORGE_HOOK=brief sh plugin/hooks/run-hook.sh
```

No output means no Python 3.9+ was found (`python3`, `python`, `py` are tried). On Windows,
`python3` is often a Microsoft Store alias that prints "Python was not found" and exits 0;
install Python from python.org or use `py -3`.

**Errors.** The hook never fails a prompt; errors go to the log (`SKILLFORGE_LOG`, default
`~/.skillforge/compose.log`) as lines with an `error` field.

**I want founder, design or workflow guidance, not coding rules.** Set
`SKILLFORGE_MODE` to `workflow`, `founder`, `design` or `community` (one mode per session),
or run `compose.py --mode <mode>`. `auto` keeps coding first and falls back to workflow,
founder or design when coding has nothing; the log's `routing` field shows why. An unknown
mode is logged as an error and nothing is injected. `design` and `community` hold ~4,000 rules
each: the first prompt parses them (~1.4 s), later prompts read the cache (~150 ms).

**Stale or broken cache.** Parsed rules are cached as JSON in `~/.skillforge/cache`
(`SKILLFORGE_CACHE_DIR`), keyed by the library files and the retrieval code, so edits rebuild
it automatically. A corrupt file is ignored and rebuilt. Set `SKILLFORGE_CACHE_DIR=off` to
disable it, or delete the folder.

**A rule I expected never appears.** Check `plugin/library/quality.json`: rules under
`exclude` (text addressed to the agent) are never delivered, and rules under `demote` rank
lower. `forge/curation/quality/rules.jsonl` says why.

**The wrong technology's rules appear.** Set `SKILLFORGE_STACK=postgres,react` (canonical
names from `plugin/library/technologies.json`) to override manifest detection, or name the
technology in the prompt.

**The brief is too long / too short.** `SKILLFORGE_HOOK_BUDGET` sets the estimated-token cap
(default 2400; values outside 200-50,000 fall back to the default). Claude Code is reported
to truncate hook output above 10,000 characters.

**Rules repeat after `/compact`.** By design: after compaction or resume the hook cannot see
what survived, so a follow-up re-delivers the last active rules once.

**`npm test` says no Python 3.9+ found.** `forge/py.mjs` prefers `.venv` in the repository
root, then the PATH. Create a venv: `python3 -m venv .venv`.

**`npm run graders` is slow or skips the Postgres mode.** The `pg-queue-throughput` grader
uses an embedded Postgres from `requirements-dev.txt`; without it, that task is validated in
static mode only. Other graders need only the standard library. The embedded Postgres did not
run on GitHub's Windows images (2026-11-19), so CI validates that task in static mode there;
behavioral grading on Windows is unverified.

**`validate:library --verify-links` reports 403s.** Some documentation hosts reject
automated requests (dev.mysql.com did). Check those links in a browser.

**`npm run ab` says no credential was found / every arm fails with "Not logged in".** Each
arm runs Claude Code with an empty `CLAUDE_CONFIG_DIR` so your own plugins and settings do
not leak into the comparison. On macOS your login lives in the Keychain, which that config
cannot see. Run `claude setup-token` and `export CLAUDE_CODE_OAUTH_TOKEN=...` in the same
terminal (uses your subscription), or export `ANTHROPIC_API_KEY` (billed per token).
