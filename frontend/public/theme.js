/* global document, matchMedia, localStorage, window, CustomEvent */
// Apply the explicit preference before the document paints. Never persist session data.
(function () {
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: light)");
  let saved;
  try {
    saved = localStorage.getItem("nexus.theme");
  } catch {
    /* Storage can be disabled. */
  }
  function preference() {
    return saved === "dark" || saved === "light"
      ? saved
      : system.matches
        ? "light"
        : "dark";
  }
  // Store intent immediately, even if a second click reverses an unfinished eclipse.
  // Pages without a switch and pre-hydration requests still apply synchronously.
  function apply(animate) {
    const theme = preference();
    const request = new CustomEvent("nexus-theme-request", {
      detail: { theme, animate },
      cancelable: true,
    });
    if (document.dispatchEvent(request)) root.dataset.theme = theme;
  }
  root.dataset.theme = preference();
  system.addEventListener("change", () => {
    if (saved !== "light" && saved !== "dark") apply(false);
  });
  window.addEventListener("storage", (event) => {
    if (
      event.storageArea !== localStorage ||
      (event.key && event.key !== "nexus.theme")
    )
      return;
    saved = event.newValue;
    apply(false);
  });
  document.addEventListener("nexus-theme", () => {
    saved = preference() === "light" ? "dark" : "light";
    try {
      localStorage.setItem("nexus.theme", saved);
    } catch {
      /* Storage can be disabled. */
    }
    apply(true);
  });
})();
