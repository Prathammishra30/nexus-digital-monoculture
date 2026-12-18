# Phase 5B.4 · Systemic Intelligence Observatory

The local reference workflow uses the installed Next.js Pages Router, React, strict TypeScript and FastAPI. The existing router keeps a single workspace mounted. One hash per view supports refresh into that section with a **fresh** synthetic session. Neither the hash nor the sidebar authorizes operations.

## Boundaries

| File under frontend/src | Responsibility |
| --- | --- |
| pages/_app.tsx | Local variable font, stylesheet and render error boundary |
| pages/index.tsx | Navigation, session replacement, request lock, connection probe, retained results and guide |
| services/api.ts | Typed HTTP client, bearer lifetime, snapshot checks, upload validation and isolated comparisons |
| components/Visual.tsx | Overview, Synapse, Kill Switch, mitigation, text inspection and evidence |
| components/Graph.tsx | Client-only Cytoscape instance, preset coordinates and class changes |
| components/Intelligence.tsx | Cortex and Aegis records, Mirror graph and controlled trials, Oracle artifacts and exact pair results |
| components/Governance.tsx | Risk analysis, reports and data sources |

The client fetches one register graph per session. Page components share that object. Risk summary, HHI and common-mode analysis use a three-request parallel read. Other panels request records as needed and cancel reads on unmount. The page prevents overlapping actions. A replacement workspace becomes visible only after successful loading. Failed actions display an error and can leave previous results visible. A 30-second foreground capability probe supplements the last request status. It cannot establish provider health.

## How to rehearse

Open **Demo Mode**. Next steps through the seeded overview, Shared TSP C inspection, failure preview, simulation, the separate mitigation comparison, Cortex, Aegis, Mirror and Reports. Oracle remains separately accessible. Back revisits stages. Reset creates a clean sample session. Exit leaves the active data available. Navigation or a manual investigation can end the guide. The browser retains credentials in memory. The gateway can recover retained synthetic results. The guide fetches missing results and can reuse completed ones. It never synthesizes events.

Select **Reports** after simulation for the active register report or switch to the backup fixture after a comparison. HTML and JSON downloads come from the selected session. Expand individual findings, ledger entries and source records to see the evidence. Explore alternatives below the mitigation comparison. Data Sources accepts only fictional test records in local mode.

## Graph and replay

The register corresponds to a bounded snapshot of up to 400 nodes and 600 edges. Stable IDs connect nodes, edge evidence and path records. The main layout places institutions and their services on paired outer rings with shared providers inside. Small fixtures use type columns. The order of an ellipse or column has no risk meaning. Hover previews a shortened name. A searchable selector and relationship lists offer keyboard access. Dense datasets may need filtering and zoom.

The graph is dynamically imported. A new graph identity triggers construction and unmount destroys the instance. Selection, filters and replay update classes on the existing nodes. Selector inspection includes upstream and downstream context, even when links are uncertain. The legend distinguishes required links, alternative groups, unknown links and service ownership. The mitigation view shows the original alternatives and a separate proposed projection. See [Ripple](RIPPLE_INTERACTION_ARCHITECTURE.md). Proposed changes are explained by the engine result and do not edit these edges.

A successful simulation supplies the failed dependency, affected vendors, institutions, unavailable services, indeterminate services and path IDs. Replay walks the returned paths backwards from the failure, one illustrative level per 770 ms at 1×. Only IDs in the explicit affected sets receive failed styling. Amber diamonds show unresolved services. Counters always show the final result. An affected institution may still have working services. Pause and replay use the existing result. Reduced motion advances directly to the final state. Duration is scenario context. No propagation timestamps, financial losses or forecasts are inferred.

See [integration](API_INTEGRATION.md), [security](FRONTEND_SECURITY.md) and [measured verification](PHASE_5B4_VERIFICATION.md).
