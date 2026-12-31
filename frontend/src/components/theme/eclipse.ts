export const eclipse = {
  duration: { production: 1360, cinematic: 3000 },
  totalStart: 0.48,
  totalEnd: 0.62,
} as const;
export type EclipseSpeed = keyof typeof eclipse.duration;
type Theme = "dark" | "light";

function ramp(time: number, from: number, to: number) {
  const t = Math.min(1, Math.max(0, (time - from) / (to - from)));
  return t * t * (3 - 2 * t);
}

// One dimensionless playhead. Both directions visit exactly the same geometry.
// No React updates or layout reads in the frame loop.
function paint(button: HTMLButtonElement, t: number) {
  const { totalStart, totalEnd } = eclipse;
  const entering = ramp(t, 0.35, totalStart);
  const leaving = ramp(t, totalEnd, 0.82);
  const rays = 1 - ramp(t, 0.15, 0.35);
  const travel =
    0.5 * (ramp(t, 0.1, totalStart) + ramp(t, totalEnd, 0.94)) +
    0.009 * Math.sin(Math.PI * ramp(t, 0.87, 1));
  const press =
    ramp(t, 0, 0.09) -
    ramp(t, 0.09, 0.27) +
    ramp(t, 0.78, 0.92) -
    ramp(t, 0.92, 1);
  const set = (name: string, value: number, unit = "") =>
    button.style.setProperty("--" + name, value.toFixed(4) + unit);
  set("travel", travel);
  set("compression", press);
  set("night", ramp(t, 0.49, 0.71));
  set("dayLabel", 1 - ramp(t, 0, 0.29));
  set("nightLabel", ramp(t, 0.73, 1));
  set("rays", rays);
  // Start more than two radii away, overlap exactly at totality, then
  // offset by less than a radius so the upper-right bite forms the moon.
  set("occultX", -16 * (1 - entering) + 4.6 * leaving, "px");
  set("occultY", -13 * (1 - entering) - 3.7 * leaving, "px");
  set("umbra", entering - leaving);
  set("corona", ramp(t, 0.415, totalStart) - ramp(t, totalEnd, 0.74));
  set("glint", ramp(t, 0.46, 0.54) - ramp(t, 0.56, 0.65));
}

export function bindEclipse(button: HTMLButtonElement, speed?: EclipseSpeed) {
  const root = document.documentElement;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const demo =
    new URLSearchParams(location.search).get("eclipse") === "cinematic";
  const duration =
    eclipse.duration[speed ?? (demo ? "cinematic" : "production")];
  let target = root.dataset.theme === "dark" ? 1 : 0;
  let position = target;
  let frame = 0;
  let deadline: number | undefined;
  let previous = 0;
  let transition: ViewTransition | undefined;

  function commit(theme: Theme) {
    if (root.dataset.theme !== theme) root.dataset.theme = theme;
    button.setAttribute("aria-checked", String(theme === "dark"));
  }

  // The live switch gets its own snapshot group. Only the page underneath
  // is revealed, so the SVG continues to move while the graph repaints.
  function reveal(theme: Theme, frameTime: number) {
    // A live graph redraws its canvases when the theme changes. Avoid a
    // competing page capture, which can stall a rapid reversal in WebKit.
    // The switch still follows the same timeline during the surface fade.
    if (
      !document.startViewTransition ||
      frameTime > 50 ||
      document.querySelector(".canvas canvas")
    ) {
      root.dataset.eclipse = "fade";
      commit(theme);
      return;
    }
    const rect = button.getBoundingClientRect();
    root.style.setProperty(
      "--eclipse-origin",
      rect.left + rect.width / 2 + "px " + (rect.top + rect.height / 2) + "px",
    );
    root.dataset.eclipse = "reveal";
    const effect = document.startViewTransition(() => {
      if (transition === effect) commit(theme);
    });
    transition = effect;
    effect.finished.then(() => {
      if (transition === effect) clearReveal();
    });
  }
  function clearReveal() {
    transition?.skipTransition();
    transition = undefined;
    delete root.dataset.eclipse;
    root.style.removeProperty("--eclipse-origin");
  }
  function settle() {
    window.clearTimeout(deadline);
    cancelAnimationFrame(frame);
    frame = 0;
    clearReveal();
    position = target;
    commit(target ? "dark" : "light");
    // At rest CSS derives the same geometry directly from the pre-paint theme.
    for (const key of Array.from(button.style)) {
      if (key.startsWith("--")) button.style.removeProperty(key);
    }
    delete button.dataset.moving;
  }
  function tick(now: number) {
    const frameTime = Math.max(0, now - previous);
    const dt = frameTime / duration;
    previous = now;
    position = target ? Math.min(1, position + dt) : Math.max(0, position - dt);
    if (position === target) return settle();
    paint(button, position);
    const crossing = target
      ? position >= eclipse.totalStart
      : position <= eclipse.totalEnd;
    const theme = target ? "dark" : "light";
    if (crossing && !transition && root.dataset.theme !== theme)
      reveal(theme, frameTime);
    frame = requestAnimationFrame(tick);
  }
  function request(event: Event) {
    const { theme, animate } = (
      event as CustomEvent<{ theme: Theme; animate: boolean }>
    ).detail;
    event.preventDefault();
    target = theme === "dark" ? 1 : 0;
    if (!animate || motion.matches || document.hidden || position === target)
      return settle();
    if (transition) clearReveal();
    previous = performance.now();
    button.dataset.moving = "true";
    // Some browsers suspend frame callbacks while capturing a view transition.
    // Bound the wait to this trip, replacing the deadline on every reversal.
    window.clearTimeout(deadline);
    deadline = window.setTimeout(
      settle,
      Math.abs(target - position) * duration + 100,
    );
    if (!frame) frame = requestAnimationFrame(tick);
  }
  settle();
  document.addEventListener("nexus-theme-request", request);
  document.addEventListener("visibilitychange", settle);
  motion.addEventListener("change", settle);
  return () => {
    document.removeEventListener("nexus-theme-request", request);
    document.removeEventListener("visibilitychange", settle);
    motion.removeEventListener("change", settle);
    settle();
  };
}
