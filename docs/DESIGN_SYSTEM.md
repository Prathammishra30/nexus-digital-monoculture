# Observatory design system

The layout targets a 1920 × 1080 recording with a collapsible navigation rail. The top bar keeps dataset classification and the snapshot prefix in view. Full identifiers are available in the data source view. A compact rail and tighter spacing accommodate laptops. The product is desktop-first.

| Token | Color | Purpose |
| --- | --- | --- |
| bg / panel / edge | `#080D17` / `#101A2A` / `#25354B` | Canvas, groups and boundaries |
| fg / muted | `#E7EEF8` / `#9BADC5` | Primary and supporting text |
| cyan / blue | `#36D9EF` / `#70A9FF` | Actions and service context |
| purple | `#B699FF` | Synthetic and intelligence context |
| red / orange | `#FF687B` / `#F0B45C` | Modeled failure and uncertainty |
| green | `#44D8A8` | Positive scoped checks and API connection |

Inter Variable ships with the client. Identifiers use a system monospace face. Shared CSS in src/styles.css provides spacing, flexible panels, focus rings, status tags, meter tracks and reduced motion. Lucide icons complement labels. Direct SVG draws the recorded loss histories with a numerical disclosure. Bar lengths use returned ratios or benchmark results. No third-party font, chart or map requests are needed.

Use native buttons, labeled inputs, selects, disclosure summaries, skip navigation and readable status text. Provide text alongside interactive graphs. In Synapse squares represent banks, dots services, circles direct vendors, hexagons upstream vendors and diamonds regions. The replay switches to impact semantics. Its text lists carry the exact classifications. Mirror uses a different legend and lists each relation and source classification in the inspector.

A completed timeline records execution. A verified numerical claim applies to its evidence and assumptions. A conditional claim retains its backend label. The separate Mirror comparison reports equality of checked values only. Oracle labels recorded metrics and displays the deployment decision. See the [capture index](PHASE_5A_VERIFICATION.md) for examples.
