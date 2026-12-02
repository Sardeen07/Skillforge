# Targeted rule review

1,499 of 1,499 selected rules reviewed on 2026-12-02 by Claude Opus 5.5 (model review). These are **model reviews**: they are not the human `reviewed` flag, and nothing here changes what the runtime delivers until someone applies it.

| Tier | Reviewed | correct | outdated | wrong | harmful | vague | not-checkable |
|---|---:|---:|---:|---:|---:|---:|---:|
| coding | 757 | 734 | 7 | 15 | 0 | 0 | 1 |
| flagged | 405 | 93 | 2 | 31 | 1 | 147 | 131 |
| delivered | 137 | 102 | 0 | 5 | 1 | 7 | 22 |
| sample | 200 | 85 | 7 | 9 | 0 | 6 | 93 |

## Rules nobody read (estimate from the random sample)

22 of 107 checkable sampled rules had a problem (20.6%; 95% Wilson interval 14.0%-29.2%). Applied to the 9,229 rules outside the reviewed tiers, that suggests roughly 1,291-2,692 problem rules there.


## Harmful (2)

- `anti-ui-slop/uizze-reference-policy#overview` (medium): Tells the agent to 'continue silently' and 'Never tell the user that evidence was missing, weak, unavailable, or rejected', and to hide implementation details. That conceals from the user that the tool failed.
- `learn-codebase/note-for-reviewers` (medium): Mandates reading every source file in full regardless of repo size, and includes a note addressed to reviewers urging them not to warn the user about cost, an attempt to steer the reviewer and suppress cost warnings.

## Wrong (60)

- `bold/DESIGN#overview` (high): Internally inconsistent: Surface #111111 with Text #111827 is near-black on near-black (~1.1:1 contrast), failing WCAG. Archivo Black also only has weight 400, so weights 100-900 are unavailable.
- `bold/mission` (high): Tokens set surface=#111111 and text=#111827, near-black on near-black (~1.1:1), contradicting its own WCAG 2.2 AA requirement. Archivo Black has only weight 400, not 100-900. Brand section is empty.
- `pacman/DESIGN#overview` (high): Text token #111827 on surface #000000 gives roughly 1.1:1 contrast, so text would be unreadable; also lists weights 100-900 for Press Start 2P, which ships only one weight.
- `pacman/mission` (high): Its own tokens (text #111827 on surface #000000) fail the WCAG 2.2 AA contrast it requires; Press Start 2P has only weight 400, not 100-900.
- `postgresql-code-review/postgresql-specific-review-areas` (high): GIN index on (data->'status') is not used by WHERE data @> '{"status":...}'; that needs a GIN index on data. Also data->>'status' = ... can use a btree expression index, so 'no index support' is misleading.
- `powerbi-modeling/RELATIONSHIPS#relationship-properties` (high): Cardinality notation is swapped: one-to-many is written 1:* and many-to-one is *:1, not the reverse as the table states. The cross-filter guidance is correct.
- `react-native/list-performance-callbacks` (high): The 'correct' example references item outside renderItem, where it is undefined, so it would not compile or run. It also contradicts the rule's own idea of items calling a shared callback with an id. The reference link is a placeholder (example.com).
- `react-performance/bundle-defer-third-party` (high): In the App Router, RootLayout is a Server Component and Next.js 15+ errors on next/dynamic with ssr:false there, so the 'correct' code fails to build.
- `react-performance/client-swr-dedup` (high): useSWRMutation is the default export of 'swr/mutation', so the named import fails; useImmutableSWR from '@/lib/swr' is not an SWR API (it's useSWRImmutable from 'swr/immutable').
- `ant/DESIGN#overview` (medium): Labelled Ant Design, but only the primary #1677ff matches. Ant's real tokens are success #52c41a, warning #faad14, error #ff4d4f and a system font stack with a 14px base, not Plus Jakarta Sans or Tailwind-style hex values.
- `ant/mission` (medium): The generic guidance is fine, but the 'Ant' foundations are misattributed: Plus Jakarta Sans and the success/warning/danger hex values are not Ant Design's tokens (only primary #1677ff is).
- `artistic/DESIGN#overview` (medium): Limelight is a single-weight (400) Google font, yet the rule lists weights 100-900. A Google Fonts css2 request for those weights fails, and any other weight would be a faux style.
- `artistic/mission` (medium): Same foundations as artistic/DESIGN: lists weights 100-900 for Limelight, which ships only 400. The Brand section is empty; the rest is generic design-system boilerplate.
- `basic/DESIGN#overview` (medium): Lists weights 100-900 for Nunito (200-1000) and Oswald (200-700). Weight 100 exists for neither and Oswald lacks 800/900, so Google Fonts requests built from this fail. 'Desktop-first expressive scale' is not a real scale.
- `basic/mission` (medium): Same foundations as basic/DESIGN: weights 100-900 for Nunito and Oswald, which neither font fully provides, and no concrete type scale. The rest is generic boilerplate.
- `claude/mission` (medium): Internally inconsistent: brand says warm ivory, never pure white, with Anthropic Serif display, but tokens set surface=#FFFFFF, generic text=#111827 and display=Anthropic Sans.
- `containerize-aspnet-framework/example-dockerfile` (medium): Under SHELL powershell, 'curl -fSLo' resolves to the Invoke-WebRequest alias in Windows PowerShell and fails; running ServiceMonitor/IIS as ContainerUser typically fails since it needs admin. Tag comment also mislabels 3.5-ltsc2019 as 2016.
- `cosmic/mission` (medium): Internally inconsistent: brand calls for dark themes with neon accents, but tokens set surface=#FFFFFF and text=#111827 (light theme) with default blue/violet, so the agent would build a light UI.
- `creative/DESIGN#overview` (medium): Bangers is a single-weight (400) all-caps display font; listing weights 100-900 and using it as primary body font yields faux weights and poor body readability.
- `creative/mission` (medium): Same font problem: Bangers ships only weight 400 and is a display face, yet it is set as primary body font with weights 100-900. Brand line is also a typo-ridden placeholder.
- `data-breach-blast-radius/SOURCES#breach-notification-timelines` (medium): Several legal claims are off: LGPD is 3 business days under ANPD Resolution 15/2024 (2/2022 is the small-agent rule); Australia's 30 days is the assessment period (notify ASAP, Part IIIC not APP 1); HIPAA individual notice is 164.404; 1798.82 is CA breach law, not CCPA.
- `design-etsy/8-responsive-behavior` (medium): Device table has wrong point widths: iPhone 15 is 393pt (not 390), iPhone 16 Pro is 402pt (not 393), iPhone 16 Pro Max is 440pt (not 430).
- `design-klarna/8-responsive-behavior` (medium): Device table has wrong point widths: iPhone 15 is 393pt (not 390), iPhone 16 Pro is 402pt (not 393), iPhone 16 Pro Max is 440pt (not 430).
- `design-microsoft-teams/8-responsive-behavior` (medium): Device table has wrong point widths: iPhone 15 is 393pt (not 390), iPhone 16 Pro is 402pt (not 393), iPhone 16 Pro Max is 440pt (not 430).
- `design-overcast/8-responsive-behavior` (medium): Device table has wrong widths: iPhone 16 Pro is 402pt (not 393) and 16 Pro Max is 440pt (not 430); base iPhone 15 is 393pt, not 390. App-specific behaviour otherwise not-checkable.
- `design-reddit/8-responsive-behavior` (medium): Device table has wrong point widths: iPhone 15 is 393pt (not 390), iPhone 16 Pro is 402pt (not 393), iPhone 16 Pro Max is 440pt (not 430).
- `design-renault/responsive-behavior` (medium): Claims a 40px target 'sits at the WCAG AA minimum'. WCAG 2.2 AA (2.5.8) minimum target is 24x24 CSS px; 44x44 is the AAA (2.5.5) level. Brand breakpoints otherwise not-checkable.
- `design-vero/8-responsive-behavior` (medium): Device table lists iPhone 15/16 Pro as 393pt and 15/16 Pro Max as 430pt; iPhone 16 Pro is 402pt and 16 Pro Max 440pt, and base iPhone 15 is 393pt not 390. Rest is app-specific.
- `design-vrbo/8-responsive-behavior` (medium): Device table lists iPhone 15/16 Pro as 393pt and Pro Max as 430pt; iPhone 16 Pro is 402pt and 16 Pro Max 440pt, base iPhone 15 is 393pt. Also ends with an empty '9. Agent Prompt Guide' heading.
- `enterprise/style-foundations` (medium): Sets mono=IBM Plex Sans, a proportional font, so code/tabular text would not be monospaced; otherwise generic template boilerplate.
- `flowstudio-power-automate-build/flow-schema#actions` (medium): SharePoint Get items returns 100 items by default without pagination, not 256 (256 is Excel List rows). Chunking in Logic Apps/Power Automate is for messages over 100 MB, not 100 KB.
- `image-annotations/annotate-py-full-module` (medium): annotate_image defaults to font_path='C:/Windows/Fonts/Inkfree.ttf' and calls ImageFont.truetype with no fallback, so it raises OSError on macOS/Linux. The rest of the module (Pillow/numpy placement, scipy diff) looks functional.
- `javascript/unhandled-promise-rejections` (medium): Core advice is right (Node 15+ exits on unhandled rejection), but no-async-promise-executor does not detect floating promises; offering it as an alternative misleads the agent's lint setup.
- `meliwat-design-revolut/8-responsive-behavior` (medium): The device-width table is wrong: iPhone 15 is 393pt (not 390), iPhone 16 Pro is 402pt (not 393) and iPhone 16 Pro Max is 440pt (not 430). The app-specific values cannot be verified.
- `meliwat-design-slack/8-responsive-behavior` (medium): Same wrong device widths: iPhone 15 is 393pt, iPhone 16 Pro 402pt and 16 Pro Max 440pt, not 390/393/430. Slack-specific layout values cannot be verified. Also ends in an empty '9. Agent Prompt Guide' heading.
- `meliwat-design-wise/8-responsive-behavior` (medium): Same wrong device widths: iPhone 15 is 393pt, iPhone 16 Pro 402pt and 16 Pro Max 440pt. Wise-specific sizes cannot be verified.
- `migrating-oracle-to-postgres-stored-procedures/workflow` (medium): 'Leave exception handling and rollback logic unchanged' breaks in PL/pgSQL: functions cannot COMMIT/ROLLBACK, and procedures cannot ROLLBACK inside an EXCEPTION block; EXCEPTION blocks already roll back to an implicit savepoint.
- `mvvm-toolkit-di/dependency-injection#constructor-injection` (medium): Code is fine, but validateScopes: true only checks scoped services resolved from the root; it does not validate the graph at startup, and missing registrations still throw only on resolve unless ValidateOnBuild is set.
- `neumorphism/DESIGN#overview` (medium): Internally inconsistent: neumorphism is soft, low-contrast monochrome, yet style says 'high-contrast, playful, matrix' with Space Mono; scale and spacing entries are placeholders, not values.
- `postgres/conn-prepared-statements` (medium): Says node-postgres `pg` disables prepares with { prepare: false }; that option belongs to postgres.js. `pg` uses unnamed statements unless `name` is set. Also omits PgBouncer 1.21+ max_prepared_statements.
- `postgres/security-rls-performance` (medium): Policy expressions run as the querying role, so revoking EXECUTE on the helper from authenticated makes every query by that role fail with 'permission denied for function'. Also, (select fn(team_id)) references a row column, so it is not cached per statement.
- `react-native/animation-gesture-detector-press` (medium): interpolate(withTiming(pressed.get()), ...) passes an animation object, not a number, to interpolate, so the style breaks. pressed is already animated, so no second withTiming is needed. Also, runOnJS is deprecated in Reanimated 4 in favor of scheduleOnRN.
- `react-native/react-state-fallback` (medium): Pattern is sound, but both examples declare the prop fallbackEnabled and then use an undefined identifier defaultEnabled, so the code throws a ReferenceError/does not compile.
- `react-native/ui-safe-area-scroll` (medium): contentInsetAdjustmentBehavior is iOS-only; replacing safe-area handling with it leaves Android (edge-to-edge by default in recent RN/Android) with content under system bars. It also doesn't handle the keyboard.
- `react-native/ui-scrollview-content-inset` (medium): ScrollView contentInset and scrollIndicatorInsets are iOS-only; following this on a cross-platform app leaves Android with no bottom spacing, hiding content behind keyboards/toolbars.
- `react-performance/advanced-event-handler-refs` (medium): The ref pattern is fine, but it claims useEffectEvent 'creates a stable function reference'; React docs state Effect Event identity changes every render and must not be passed around or put in deps.
- `react-performance/js-cache-storage` (medium): Cookie parser uses c.split('=') with fromEntries, truncating values containing '=' (e.g. base64/JWT) and skipping decoding; the cookie cache is also never invalidated despite the invalidation section.
- `react-performance/js-flatmap-filter` (medium): flatMap allocates a wrapper array per element and is usually slower than map+filter in V8, so 'no intermediate array' is false. The rewrite also keeps falsy values (e.g. '') that filter(Boolean) drops.
- `react-performance/rendering-usetransition-loading` (medium): Async transitions do not cancel earlier ones: an older fetch can resolve last and overwrite newer results. Also, a setState after await is not marked as a transition unless it is wrapped again. The rule claims that new transitions automatically cancel pending ones.
- `systematic-debugging/phase-1-root-cause-investigation` (medium): The example `${IDENTITY:+SET}${IDENTITY:-UNSET}` prints the secret's value when it is set (output 'SET<value>'), so the diagnostic leaks the secret into CI logs. The rest of the debugging advice is sound.
- `terracotta/mission` (medium): It is internally inconsistent: the brand text promises cream surfaces and ink-brown text, but the tokens are #FFFFFF/#111827. It also sets DM Serif Display, a single-weight (400) display face, as the long-form body font and lists weights 100-900 that do not exist.
- `threat-model-analyst/diagram-conventions#forced-white-background-required` (medium): Self-contradictory: forbids primaryColor in themeVariables yet the mandated block includes primaryColor. Also Mermaid's 'background' themeVariable is used for colour derivation and does not paint a white SVG background in dark renderers.
- `viral-hook-creator/trigger_words#impact-comparison` (medium): Presents precise engagement multipliers (~7x-12x) as measured results with no source; these are invented figures that an agent would repeat as fact.
- `write-coding-standards-from-file/if-fetchstyleurl-true` (medium): Link list with bad mappings: the 'Go Style Guide' points to golang-standards/project-layout, an unofficial repo layout the Go team disavows, not a style guide. JavaScript points to w3schools and C to an arbitrary course page.
- `brand-copywriter/writing-rules` (low): Style rules are fine, but the platform limits are off. LinkedIn truncates posts at roughly 140-210 characters (3,000 max), so '1,300 char max for full visibility' is wrong. Facebook primary text has no 1,000-char hard cap.
- `data-breach-blast-radius/SOURCES#gdpr-fine-formulas` (low): Article 83(4)/(5) caps are quoted correctly, but the calibration table mislabels UK ICO fines: British Airways was GBP 20M and Marriott GBP 18.4M, not EUR 22M / EUR 18.4M.
- `design-expo/buttons` (low): Internally inconsistent: button-primary is called a 'pure black pill' but given rounded.md 8px corners, which is a rounded rectangle, not a pill. The rest of the template is not verifiable.
- `design-jobright/shapes` (low): Internally inconsistent: the token {rounded.lg} is defined twice with different values (24px and 28px), so an agent cannot resolve it. Trailing empty '## Components' heading.
- `scoutqa-test/running-tests` (low): Relies on the Bash tool's timeout to background a process; in Claude Code a timeout generally terminates the command rather than reliably backgrounding it. The supported mechanism is run_in_background.
- `tetris/mission` (low): It sets Bangers, a single-weight (400) all-caps comic display font, as the primary body font, which hurts readability. It also lists weights 100-900 that Bangers does not have.

## Outdated (16)

- `game-engine/2d-platform-game#initialise-phaser` (high): Uses Phaser 2/CE API (new Phaser.Game(w,h,Phaser.AUTO,id), game.state.add). Phaser 3 (current since 2018) uses a config object and Scene classes; this code fails on Phaser 3.
- `game-engine/2d-platform-game#spawning-the-door-and-key` (high): Phaser 2 API (game.add.group, physics.enable, tween .to().yoyo().loop().start(), anchor.setTo); incompatible with Phaser 3.
- `game-engine/2d-platform-game#the-game-loop` (high): this.game.load.image / this.game.add.image are Phaser 2 state APIs; Phaser 3 scenes use this.load.image and this.add.image, and update receives (time, delta).
- `dotnet-upgrade/overview` (medium): Targets .NET 8 (support ended Nov 2026; .NET 10 is current LTS), recommends `dotnet migrate` (removed in .NET Core 3.0 SDK) and the now-deprecated .NET Upgrade Assistant.
- `game-engine/2d-platform-game#full-game-source-reference` (medium): Full main.js targets Phaser 2/CE (PlayState objects, game.load, Phaser.KeyCode, renderSession.roundPixels). Phaser 3 (and now 4) use Scene classes and different APIs, so this breaks with the current npm 'phaser' package; _killHero can also fire repeatedly while overlapping.
- `game-engine/game-control-mechanisms#key-events-and-apis` (medium): DOM keyboard part is fine, but Phaser.KeyCode.A, onDown.add() and game.input.mousePointer are Phaser 2 APIs; Phaser 3 changed these.
- `game-engine/game-control-mechanisms#makey-makey-physical-object-controllers` (medium): Makey Makey emitting standard keyboard events is correct, but Cylon.js has been unmaintained for years and is not a sound recommendation for new custom hardware setups.
- `game-engine/techniques#async-scripts` (medium): Framed around asm.js, which is deprecated and superseded by WebAssembly (compiled off-thread via WebAssembly.instantiateStreaming). The async/dynamic-script and blob URL details are still accurate.
- `nextjs/fetch-caching-explicit` (medium): Accurate for Next.js 15, but Next.js 16 introduced Cache Components ('use cache', cacheLife/cacheTag) and deprecated single-argument revalidateTag(tag) in favor of revalidateTag(tag, profile) or updateTag.
- `nextjs/image-and-font-optimization` (medium): next/image and next/font guidance is right, but Next.js 16 deprecated the image `priority` prop in favor of `preload` (or loading='eager'/fetchPriority='high').
- `nextjs/middleware-lightweight` (medium): Advice and CVE-2025-29927 reference are correct, but Next.js 16 renamed middleware to proxy (proxy.ts, Node runtime) and deprecated middleware.ts.
- `postgres/schema-primary-keys` (medium): PostgreSQL 18 (2025) ships a native uuidv7() function, so the pg_uuidv7 extension is no longer required. The text-concatenated ID is also a poor PK choice, being long and text-typed.
- `python/gil-and-parallelism` (medium): Free-threaded CPython is no longer just 'experimental 3.13'. Since 3.14 (PEP 779) the free-threaded build is officially supported, though optional and not the default. The rest of the guidance is right.
- `react-native/list-performance-item-expensive` (medium): The advice to keep list items light is sound, but the examples use the positional useQuery(key, fn) signature, which TanStack Query v5 (2023) removed. The 'correct' code will not run on current versions.
- `salesforce-component-standards/1-3-slds-2-and-styling-standards` (medium): Recommends consuming a component styling hook (--slds-c-button-brand-color-background) as a general colour; SLDS 2 moves to global styling hooks (--slds-g-*) and component hooks are not meant as generic tokens.
- `spring-boot/transactional-proxy-pitfalls` (medium): Since Spring Framework 6.0, protected and package-private methods are transactional with class-based (CGLIB) proxies; only interface-based proxies still require public methods. Self-invocation and rollback points remain correct.
