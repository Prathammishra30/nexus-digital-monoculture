# Responsive verification

Playwright iterated 320, 360, 375, 390, 412, 430, 768, 820, 1024, 1280, 1366, 1440, 1920, 2560, 1093, 911 and 683 CSS pixels across all eleven views, including 683×384 landscape. The four static policies were checked at the twelve requested widths. The width assertion measures document overflow, which can miss internal clipping. No page-level overflow failure in Chrome. The 390×844 touch walkthrough checks real replay, recovery, evidence, Mirror and reports. Pointer and touch tests check graph selection and zoom. See [mobile upload](../../artifacts/phase-5c/mobile-sources.png) and [refund](../../artifacts/phase-5c/refund-policy.png).

All sizes are desktop-engine emulation. Verify physical iOS and Android, large text and virtual keyboard effects before mobile release. No hardware claim.
