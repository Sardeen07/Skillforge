---
name: skillforge
description: Use for coding tasks that benefit from specialist guidance across programming languages, frontend, backend, databases, AI/ML, security, infrastructure, testing, performance, or mobile engineering; also for agent workflow habits, startup/founder work, UI design systems, and community tooling skills. Fetches relevant rules from a local library.
---

# SkillForge

If `# SkillForge brief:` or `# SkillForge catalog:` is already in context for this
prompt (an optional hook can inject it), use that instead of running the composer for
the same problem.

Otherwise, run the composer when the task has a concrete problem in these areas, and
again when you discover a new sub-problem (for example, reading the code shows a
transaction held across a network call):

1. Describe 1-4 concrete sub-tasks. Keep the user's symptoms, and name the technology
   when the project confirms it (it strongly steers retrieval).
2. `python3 "${CLAUDE_PLUGIN_ROOT}/skills/skillforge/scripts/compose.py" --subtask "<sub-task>" --stack "<stack>"`
   On Windows use a working Python 3.9+ interpreter, often `python` or `py -3`.
   If the output does not start with `# SkillForge brief:`, it did not deliver guidance.
   Retry with a working interpreter and report failure honestly.
   Non-coding work uses another library mode: add `--mode workflow` (plans, handoffs,
   reviews, scope control), `--mode founder` (pricing, fundraising, launch, growth),
   `--mode design` (style systems and DESIGN.md descriptions of known products) or
   `--mode community` (broad community skills). Those modes are unreviewed imports.
   Unsure which applies? `--mode auto` keeps coding first and falls back to workflow,
   founder or design only when coding has nothing.
3. To read one rule named in a catalog: `compose.py --rule <module/name>` (repeatable).
   `compose.py --catalog` lists modules within the hook budget; `compose.py --catalog <module>`
   lists that module's rules. A step of a procedure arrives together
   with the earlier steps it depends on.
4. Apply rules only where they fit. The brief contains the complete rule text, so do
   not reopen those files. Respect the requested behavior; examples may omit
   application-specific requirements such as retries and idempotency. Provisional
   guidance has not demonstrated a quality win.
