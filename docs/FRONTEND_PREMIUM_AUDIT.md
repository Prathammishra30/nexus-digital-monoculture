# Observatory review · Phase 5B.4

Baseline ca6dfc1, production Chrome, local FastAPI and synthetic register. The original eight Playwright flows passed. They didn't cover small screens, history, overlay geometry or keyboard drawer use. References below are baseline locations under frontend/src. [Before](screenshots/5b4/before.png) and [after](screenshots/5b4/overview.png).

| Priority | View and location | Reproduce and impact | Change and check |
|---|---|---|---|
| P1 | Shell · styles.css:223 | Narrow the viewport. The fixed rail consumes the graph workspace and touch targets shrink. | Native dialog with background scroll lock. Verify keyboard dismissal, backdrop and reflow. |
| P1 | Shell · pages/index.tsx:141,285 | Navigate twice then Back. The view is replaced. The mark has no home action. | Fragment links, history restoration, home and recovery. Test invalid and real missing routes. |
| P1 | Sessions · services/api.ts:1 | Open standalone development on 3000 with API on 8000. A relative API path reaches Next and looks like an expired record. | Development-only rewrite. Distinguish session endpoint configuration from individual record errors. |
| P2 | Overview · components/Visual.tsx:192 | Find the largest exposure before scrolling. Four counters compete with the finding. | Lead with actual SPOF and critical IDs. Compare the ranking to Risk Analysis. |
| P2 | Synapse and Kill Switch · components/Graph.tsx:382, styles.css:654 | Inspect a shared provider, scroll and zoom. Selection jumped instantly, and long lists trapped scroll. | Follow real paths on canvas and use document scroll. Test results, pan, zoom and reduced motion. |
| P2 | Mitigation · components/Visual.tsx:690 | Compare a backup. The original graph appears after multiple text panels. | Pair a failed baseline with a labeled projection. Verify six original links, seven projected links and service restoration. |
| P2 | Cortex and Aegis · components/Intelligence.tsx:65,148 | Revisit a completed investigation. Prompt resets and evidence has its own scroll area. | Retain the submitted question, link claims and expand recorded spans. Compare the returned snapshot and evidence. |
| P2 | Mirror · components/Intelligence.tsx:316 | Change the selected trial after running one. Previous results could be mistaken for the selection. | Show only matching trials. Exercise four controlled cases. |
| P2 | Oracle · components/Intelligence.tsx:632 | Point to a benchmark or loss epoch. Values require manual lookup. | Selectable rows and epoch slider with keyboard controls and recorded data. |
| P2 | Reports, Risk and Sources · components/Governance.tsx:45,177,197 | Print, follow a vendor or try dropping a file. Screen chrome, plain names and picker-only ingestion interrupt review. | Print CSS, graph actions and restricted drop target. Inspect print capture and exports. |

## Cleanup ledger

Numbers follow the request. See the [verification matrix](PHASE_5B4_VERIFICATION.md) for coverage and remaining limits.

- 01, 18, 22, 29–34, 46–47, 49. Main document scroll, responsive grids, compact drawer, opt-in gestures, fit controls and [reflow checks](RESPONSIVE_DESIGN.md).
- 02, 04, 09–11, 13, 17, 19, 23–25, 48. Navigation destinations, home, skip, active indicator, real 404, invalid fragment, history and dynamic footer year.
- 03. [RBI destination](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13616) opened and matched the configured reference. Link review doesn't validate compliance.
- 05–08, 12. Reused the local vector logo, favicon and touch icon reference. Added per-view titles, description and theme. Raster compression NOT APPLICABLE to this vector-only interface.
- 14–16, 38–45, 50. Explicit progress, empty states, data replacement notices, denial and expiry messages, session recovery, one simulation per action and actual HTML/JSON downloads. Reviewed copy for filler.
- 20–21. NOT APPLICABLE. No verified public email or phone in the application.
- 26–28, 35–37. Pointer, focus, contrast, accessible names, language and error checks. See [accessibility](ACCESSIBILITY_AUDIT.md). Browser assertions cover successful workflows and documented negative responses.
