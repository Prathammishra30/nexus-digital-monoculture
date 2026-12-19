# Inclusive interaction review

Target WCAG 2.2 AA. Automated coverage is a starting point for manual evaluation.

- Playwright injects axe-core with WCAG 2 A/AA, 2.1 A/AA and 2.2 AA tags. Tests require an empty violations list on the eleven operational views at 1440 and 390, open provider detail, review list and policy screens where scanned. See [execution record](../../artifacts/phase-5e/test-results/verification.txt). Incomplete automated findings need human judgment.
- Lighthouse 13.0.1 reported **100/100** accessibility in headless Chrome on the local production root at a910db7. [Audit identifiers and results](../../artifacts/phase-5e/accessibility/lighthouse.json) exclude traces and page content. This single load cannot certify other routes.
- Keyboard checks include the drawer, Escape and return focus, notification disclosure, Arrow navigation in review tabs, reorder via handles, Undo and expanded vendor detail. The tab indicator tracks the selected button. Move up/down actions remove the need for precision drag. A live message describes ordering. Final numeric text stays accessible during interpolation.
- Motion reduction removes nonessential movement. A reduced-motion sort assertion checks for remaining vendor animations. Service impacts arrive directly from the engine. Graph names, verification and relationship information remain in HTML because the zoomable canvas alone is insufficient.
- See [reflow](responsive-design.md) for 200% text, 320px reflow and touch rotation. Full keyboard-only completion of every business task, forced colours, screen reader speech and physical device interaction remain unverified. Test Narrator and NVDA with the review queue, drawer, simulation and HTML report before release.
