/* global document, matchMedia, localStorage */
// Apply the explicit preference before the document paints. Never persist session data.
(function () {
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: light)");
  let saved;
  try {
    saved = localStorage.getItem("nexus.theme");
  } catch { /* Storage can be disabled. */ }
  function apply() {
    root.dataset.theme =
      saved === "dark" || saved === "light"
        ? saved
        : system.matches
          ? "light"
          : "dark";
  }
  apply();
  system.addEventListener("change", apply);
  document.addEventListener("nexus-theme", () => {
    saved = root.dataset.theme === "light" ? "dark" : "light";
    try {
      localStorage.setItem("nexus.theme", saved);
    } catch { /* Storage can be disabled. */ }
    apply();
  });
})();
