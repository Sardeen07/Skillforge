# Third-party library content

Imported modules keep their upstream text unchanged (the main file is renamed to `MODULE.md`), with
`SOURCE.json` (repository, pinned commit, path, license, `reviewed`) and the upstream `LICENSE` copied
into each module folder. Only permissive licenses are imported (MIT, Apache-2.0, BSD, ISC, CC0,
Unlicense). Generated from `plugin/library/index.json`; rule counts are after duplicate sections are dropped.

| Mode | Repository | Commit | License | Modules | Rules |
|---|---|---|---|---:|---:|
| founder | [whawkinsiv/solo-founder-skills](https://github.com/whawkinsiv/solo-founder-skills) | `01bd10f` | MIT | 18 | 97 |
| founder | [shawnpang/startup-founder-skills](https://github.com/shawnpang/startup-founder-skills) | `4ad31b4` | MIT | 50 | 263 |
| community | [github/awesome-copilot](https://github.com/github/awesome-copilot) | `67a90f3` | MIT | 403 | 4464 |
| design | [bergside/awesome-design-skills](https://github.com/bergside/awesome-design-skills) | `f631a09` | MIT | 67 | 137 |
| community | [github/awesome-copilot](https://github.com/github/awesome-copilot) | `67a90f3` | Apache-2.0 | 7 | 220 |
| workflow | [thedotmack/claude-mem](https://github.com/thedotmack/claude-mem) | `170de9d` | Apache-2.0 | 10 | 45 |
| founder | [ognjengt/founder-skills](https://github.com/ognjengt/founder-skills) | `a45931c` | MIT | 15 | 447 |
| founder | [emotixco/claude-skills-founder](https://github.com/emotixco/claude-skills-founder) | `ea6864c` | MIT | 14 | 23 |
| design | [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md) | `fcc7028` | MIT | 82 | 1091 |
| design | [Meliwat/awesome-ios-design-md](https://github.com/Meliwat/awesome-ios-design-md) | `5d3aeca` | MIT | 200 | 2854 |
| workflow | [obra/superpowers](https://github.com/obra/superpowers) | `22f0b46` | MIT | 8 | 81 |
| workflow | [andypitcher/ponytail-sec](https://github.com/andypitcher/ponytail-sec) | `7730ae5` | MIT | 3 | 5 |
| founder | [Jakeschincariol/founder-skill](https://github.com/Jakeschincariol/founder-skill) | `fd9385b` | MIT | 7 | 19 |
| workflow | [HelloRuru/claude-memory-engine](https://github.com/HelloRuru/claude-memory-engine) | `04f085c` | MIT | 1 | 7 |
| workflow | [blader/napkin](https://github.com/blader/napkin) | `27fa60a` | MIT | 1 | 2 |
| workflow | [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) | `ebd8654` | MIT | 6 | 16 |
| coding | [supabase/agent-skills](https://github.com/supabase/agent-skills) | `8331f91` | MIT | 1 | 31 |
| coding | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | `1a2c79d` | MIT | 2 | 44 |
| coding | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | `063bee9` | MIT | 1 | 70 |
| coding | [obra/superpowers](https://github.com/obra/superpowers) | `5bf4e78` | MIT | 2 | 31 |

Scanned and not imported: skills that ship scripts, carry risk flags, or overlap the library
(verdicts `review`/`reject`/`known` in `forge/curation/scans/2026-11-30.jsonl`);
claude-mem skills that only drive claude-mem's own service; `forrestchang/andrej-karpathy-skills` (no license);
`trailofbits/skills` (CC-BY-SA-4.0); `anthropics/skills` (no repository license); and the
`DESIGN-{android,expo,swiftui}.md` variants in Meliwat/awesome-ios-design-md (size).
