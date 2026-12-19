# Reflow and input

At wide widths keep the scope bar, left navigation, outcome and workspace visible together. The rail can be compacted. At 950 CSS pixels or below, or height at most 679, offer a menu dialog and stack the workspace. Reserve device insets, wrap labels and allow long identifiers to break. Keep the graph controls inside their own viewport. Use approximately 44px controls for touch where space allows. Preserve table semantics and local scrolling for wide data. A drawer must close on Escape and restore focus to its trigger.

## Checks

- visual.spec.ts exercises 320, 360, 375, 390, 412, 430, 768, 820, 1024, 1280, 1366, 1440, 1536, 1920 and 2560. The eleven application views, four policies and missing route give 240 width/view pairs. Each checks horizontal document overflow, rendered text sizes, heading styles, button and panel styling, token values and primary button count. Capture at four widths after fonts and two frames with reduced motion. A layout change merits review even if assertions pass.
- observatory.spec.ts adds 683, 911 and 1093. enterprise.test.ts doubles the root text size on all eleven views, opens filtered vendor detail at 320 and rotates a touch viewport between 844 × 390 and 390 × 844 while changing review order.
- 320 CSS pixels models the reflow width of a 1280 viewport at 400%. This tests available width. Native zoom, OS magnification, soft keyboards, cutouts and actual tablet hardware still need device testing. A passing document width check cannot exclude every clipped child or long imported string.

See [gallery measurements](../../artifacts/phase-5e/visual-regression/widths.txt) and [captures](../../artifacts/phase-5e/screenshots).
