# Vercel Web Interface Guidelines review

Manual file review using the [bundled rules at 434b7f9](https://github.com/vercel-labs/web-interface-guidelines/blob/434b7f91364665f2f733b310ec54809bf8f37937/command.md). Locations under frontend point to corrected code unless marked baseline. Rechecked after fixes with strict TypeScript, ESLint, Chrome and axe. No automated compliance certificate.

| File and line | Rule / priority | Finding | Proposed change | Applied and checked |
|---|---|---|---|---|
| src/pages/index.tsx:147,345 | Navigation / high | Replacing history lost views. Sidebar buttons lacked link destinations. | Use navigable fragments and restore state | Real anchors with modifier handling and popstate. Back, forward and reload pass. |
| src/pages/index.tsx:354,440 | Focus and touch / high | Fixed rail and inert brand | Modal drawer, return focus, home | Native dialog, Escape, backdrop and scroll lock. Keyboard test passed. |
| src/pages/index.tsx:426 | Metadata / medium | Generic fallback for unknown hashes | Name each view and recover | Title, robots, description and recovery tested. Hash views share server metadata. |
| src/pages/_document.tsx:4 | Language / medium | Missing document language | Set English | HTML lang and axe checked. |
| src/pages/404.tsx:6 | Links / medium | Generic dead end | Branded return anchor | Real HTTP 404 and recovery tested. |
| src/components/Graph.tsx:504 | Touch / high | Canvas competes with native scroll | Opt into gestures | Touch selection, hand toggle, zoom and pan checked. |
| src/components/ripple.ts:68,107 | Animation / high | First pass threw on undefined straight-edge controls | Guard absent controls and cancel on reduced motion | Transformed optional controls, frame cancellation and browser error regression passed. |
| src/components/Visual.tsx:192,548,809 | Hierarchy, copy / medium | Exposure hidden in ranking and separate sample easy to conflate | Show real registered finding and explicit fixture boundary | Checked active headline and separate comparison. |
| src/components/Intelligence.tsx:204,721,821 | Forms and charts / medium | Thin question field and pointer-only data inspection | Multiline labeled form, chart keyboard access | Textarea, buttons, slider and numerical disclosure inspected. |
| src/components/Governance.tsx:204,256 | Action feedback / medium | Sparse file confirmation, no print affordance | Show selected name and print controls | Verified malformed file, upload and export flows. |
| src/services/api.ts:1 and next.config.mjs:4 | Error recovery / high | Standalone relative path could hit Next 404 | Local dev forwarding and distinct errors | Inspected development rule and tested production session paths. |
| src/styles.css:664,736,1327 | Responsive layout / high | Competing scroll areas | Document flow and responsive controls | Width matrix and visual review. |

Recheck included local font loading in unchanged _app.tsx, SVG favicon, hover/focus, safe areas, form labels, controlled input, request gates, empty states, motion and hostile label escaping. Remaining refinements include uniform autocomplete metadata on selectors, full localization and replacing some view-changing action buttons with contextual URLs where state permits. Snapshot-specific actions intentionally remain buttons.
