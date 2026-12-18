# NEXUS Ripple

Graph.tsx keeps Cytoscape as layout, picking and evidence authority for visual relationships. React manages selection and replay steps. The dynamically loaded module delegates short-lived drawing to components/ripple.ts. The transparent canvas never receives a hit. One frame loop per active graph reads rendered coordinates, caps the backing scale at 2× and adapts to resize, dragging and viewport changes. No per-frame React renders.

## Two independent meanings

1. Contact sends three eased, exponentially attenuated rings from the rendered center. These strokes have no effect on data. The center is sampled again during motion.
2. Exploration traces incoming and outgoing edges separately for at most three hops and 96 signals. Deduplication limits each edge to one signal and each destination to one arrival. Unknown relationships are dashed terminal context. Alternative links remain dotted. Service ownership is context. None of these classify an outage.

Geometry uses clipped endpoints, plus a model-space quadratic control converted using current pan and zoom when present. Straight edges can have undefined control points. Multi-control curves are skipped rather than shortcut. Distance sets travel between 210 and 475 ms at normal speed. Motion can be suppressed at any time via OS reduced motion.

Kill Switch reverses the exact path sequence from the failed dependency, checking edge endpoints in the snapshot. Step duration is 770 ms divided by playback speed. Only returned affected sets receive failure classes. Counters are final throughout. Indeterminate services stay separate. Replay reuses the response. Pause stops progression and active drawing. Replacing the intent, changing datasets or unmounting cancels outstanding frames and observers.

The complete-v2 view derives a display-only proposal from the fixed scenario in backend/api/gateway.py. It requires restored UPI, prior unavailability, absence from modified unavailable IDs and the independent provider. Only the proposed link and restored service get recovery styling. The source graph stays immutable. This projection isn't an independently observed register edge. Recorded spans with matching node evidence can show a violet inspection pulse. Mirror configuration edges remain exploratory.

Limitations include label suppression at low zoom, bounded visual fan-out, browser-dependent fullscreen and approximate visual timing. The accessible relationship lists and API results remain authoritative. No physics parameter is a banking metric.
