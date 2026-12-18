# Accessibility review · WCAG 2.2 AA target

The automated pass uses @axe-core/playwright 4.14.1 with WCAG 2 A/AA, 2.1 A/AA and 2.2 AA tags. The production Chrome desktop sweep visits all eleven views and a separate touch-context pass checks the nine populated tour stages. Rerun using [browser verification](BROWSER_VERIFICATION.md).

- Added English document language, named navigation and icon controls, current links, native modal focus containment, skip focus and a clear focus outline. Verified keyboard open, Escape return, backdrop close and historical navigation.
- Inspector and timeline disclosures now use the page scroll. Fixed the rigid question input. Native selectors, visible form hints, an upload picker, outcomes and alert regions accompany gestures. Invalid uploads keep the previous snapshot.
- Verified explicit numerical values and status labels alongside color, graph shapes, relationship styles and accessible text. A screen reader user can traverse the Synapse selector and named relationship buttons. Canvas pixels are not exposed as an accessibility tree.
- Reduced motion leaves the final results visible and suppresses the canvas loop and CSS effects. Normal replay offers Pause. Inspectors and export controls remain available without hover.
- Focus and touch checks target 44 CSS pixels at phone sizes. See [layout limits](RESPONSIVE_DESIGN.md).

No violations reported by the selected rules on the tested Chrome states. This is not an accessibility certification. Physical screen readers, high-contrast OS settings, hardware keyboards on phones and every possible expansion or translated label have not been independently tested.
