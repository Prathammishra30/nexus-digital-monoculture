# Responsive review

The 1080p recording layout uses a collapsible rail, a single line of summary metrics and a larger graph beside the ranked list. The workspace centers on very wide monitors. At 1240 CSS px equal panels stack. At 950 px or 679 px height the rail becomes a modal drawer. At 690 px controls and panels stack and counters reflow. The document scrolls. Only an open drawer owns an independent viewport. Safe-area insets protect controls.

Use the hand button inside a touch graph for panning and zooming, then Done to restore ordinary page movement. Zoom buttons, Fit graph, Focus neighborhood and the text inspector are independent of gestures. Filters restrict visible types. Reset restores the whole graph. The compact inline inspector follows the graph in DOM order.

The Playwright matrix checks document width against 320, 360, 390, 430, 768, 1024, 1366, 1440, 1920 and 2560 CSS pixels. It also uses 1093, 911 and 683 pixels, corresponding to a 1366-wide display at 125%, 150% and 200% zoom. These are reflow approximations. Native browser zoom, mobile keyboard and physical rotation on iOS/Android remain manual checks. Test machine rendering cannot validate every device.
