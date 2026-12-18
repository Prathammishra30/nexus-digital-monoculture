# Observatory design system

The layout targets a 1920 × 1080 recording with a collapsible navigation rail. The top bar keeps dataset classification and the snapshot prefix in view. Full identifiers are available in the data source view. A compact rail and tighter spacing accommodate laptops. On phones the same actions move into a dialog and one-column workspace.

| Token | Color | Purpose |
| --- | --- | --- |
| bg / panel / edge | `#070B12` / `#0E1724` / `#25354B` | Canvas, groups and boundaries |
| fg / muted | `#E7EEF8` / `#A1B5CD` | Primary and supporting text |
| cyan / blue | `#38D9F5` / `#70A9FF` | Actions and service context |
| purple | `#B699FF` | Synthetic and intelligence context |
| red / orange | `#FF687B` / `#F0B45C` | Modeled failure and uncertainty |
| green | `#44D8A8` | Positive scoped checks and API connection |

Inter Variable ships with the client. Identifiers use a system monospace face. Shared CSS in src/styles.css provides spacing, flexible panels, focus rings, status tags, meter tracks and reduced motion. Lucide icons complement labels. Direct SVG draws the recorded loss histories with a numerical disclosure. Bar lengths use returned ratios or benchmark results. No third-party font, chart or map requests are needed.

Use native buttons, labeled inputs, selects, disclosure summaries, skip navigation and readable status text. Provide text alongside interactive graphs. In Synapse squares represent banks, dots services, circles direct vendors, hexagons upstream vendors and diamonds regions. The replay switches to impact semantics. Its text lists carry the exact classifications. Mirror uses a different legend and lists each relation and source classification in the inspector.

A completed timeline records execution. A verified numerical claim applies to its evidence and assumptions. A conditional claim retains its backend label. The separate Mirror comparison reports equality of checked values only. Oracle labels recorded metrics and displays the deployment decision. See the [capture index](PHASE_5B4_VERIFICATION.md) for examples.
## Phase 5B.4

Lead with a conditional outcome and its denominator. A single strip carries counts and a graph anchors the decision. Preserve the actual failure target in the inspector. Use tabular figures, short titles, a 10 px panel radius, restrained shadow, 16–26 px fluid spacing, explicit focus outlines and 160 ms control transitions. Breakpoint behavior is in [responsive design](RESPONSIVE_DESIGN.md). The [interaction specification](RIPPLE_INTERACTION_ARCHITECTURE.md) separates physical contact from semantic direction.

### Source review on 18 December 2026

Reviewed upstream README instructions and SKILL metadata before copying only selected guidance and references under the ignored project .agents/skills directory. Verified the [CLI syntax](https://github.com/vercel-labs/skills/tree/97dc068369c333513f644050f39315cb745d73d4) for `npx skills add OWNER/REPO --skill NAME -a codex`. Used manual project-scoped installs, no global or unrelated integrations, third-party scripts, automatic hooks or generated skill scores. The manual reviews used the following pinned sources in order.

| Repository revision | Verified skill | Applied guidance |
|---|---|---|
| [Anthropic](https://github.com/anthropics/skills/tree/c82f95bc9d46711013adb11f692bcd915f559ce0) | frontend-design | Ground the first screen in real banking evidence and use a task-specific hierarchy |
| [Taste](https://github.com/Leonxlnx/taste-skill/tree/bada7b70eb0c0f0d59ebfeac5c3022d54646b0eb) | design-taste-frontend, folder taste-skill | Pair the result and its controls, reduce repeated tiles, review scaled and mobile captures |
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/babcba7506f82f64221d38b2899698dcd046bced) | ui-ux-pro-max | Read finance color rows, quick reference and delivery rules directly. Retain navy, cyan and separate semantic accents |
| [Impeccable](https://github.com/pbakaus/impeccable/tree/e27f603ee6259fd7a7bc1429b9006a1bb3f16bca) | impeccable | Operate mode, [manual critique and polish](IMPECCABLE_DESIGN_AUDIT.md) |
| [Vercel](https://github.com/vercel-labs/agent-skills/tree/18e8440f8e9eebe072fe1617bf19af957e942a97) | web-design-guidelines | [File review](VERCEL_UI_AUDIT.md) with bundled guidelines |
