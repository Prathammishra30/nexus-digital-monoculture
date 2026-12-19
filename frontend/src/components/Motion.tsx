import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { ChevronDown } from "lucide-react";

const reduced = () =>
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const layout = typeof window === "undefined" ? useEffect : useLayoutEffect;
export function Counter({
  value,
  decimals = 0,
  percent = false,
}: {
  value: number;
  decimals?: number;
  percent?: boolean;
}) {
  const ref = useRef<HTMLSpanElement>(null),
    current = useRef(value);
  const format = (n: number) => n.toFixed(decimals) + (percent ? "%" : "");
  const final = format(value);
  useEffect(() => {
    const el = ref.current!,
      from = current.current,
      start = performance.now();
    if (from === value || reduced()) {
      current.current = value;
      el.textContent = final;
      return;
    }
    let frame = 0;
    function tick(now: number) {
      const t = reduced() ? 1 : Math.min(1, (now - start) / 380);
      current.current =
        t === 1 ? value : from + (value - from) * (1 - (1 - t) ** 3);
      el.textContent = current.current.toFixed(decimals) + (percent ? "%" : "");
      if (t < 1) frame = requestAnimationFrame(tick);
    }
    tick(start);
    return () => cancelAnimationFrame(frame);
  }, [value, decimals, percent, final]);
  return (
    <span className="numeric">
      <span className="sr">{final}</span>
      <span ref={ref} aria-hidden>
        {final}
      </span>
    </span>
  );
}

export function Fold({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  const [open, set] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  return (
    <div
      className="fold"
      onKeyDown={(e) => {
        if (e.key === "Escape" && open) {
          set(false);
          trigger.current?.focus();
        }
      }}
    >
      <button
        ref={trigger}
        className="plain"
        aria-expanded={open}
        onClick={() => set(!open)}
      >
        {label}
        <ChevronDown />
      </button>
      <div className="foldBody" inert={!open}>
        <div>{children}</div>
      </div>
    </div>
  );
}

export function Switcher({
  options,
  active,
  onChange,
}: {
  options: string[];
  active: number;
  onChange: (index: number) => void;
}) {
  const bar = useRef<HTMLDivElement>(null);
  layout(() => {
    const root = bar.current!,
      buttons = Array.from(root.querySelectorAll("button")),
      node = buttons[active];
    function place() {
      root.style.setProperty("--x", node.offsetLeft + "px");
      root.style.setProperty("--width", node.offsetWidth + "px");
    }
    place();
    const observer = new ResizeObserver(place);
    observer.observe(root);
    buttons.forEach((b) => observer.observe(b));
    return () => observer.disconnect();
  }, [active]);
  return (
    <div
      className="switcher"
      ref={bar}
      role="tablist"
      aria-label="Dependency review"
    >
      {options.map((label, i) => (
        <button
          key={label}
          id={"reviewTab" + i}
          role="tab"
          aria-selected={active === i}
          aria-controls="reviewPanel"
          tabIndex={active === i ? 0 : -1}
          onClick={() => onChange(i)}
          onKeyDown={(e) => {
            const next = (
              {
                ArrowRight: (i + 1) % options.length,
                ArrowLeft: (i + options.length - 1) % options.length,
                Home: 0,
                End: options.length - 1,
              } as Record<string, number>
            )[e.key];
            if (next !== undefined) {
              e.preventDefault();
              onChange(next);
              bar.current?.querySelectorAll("button")[next].focus();
            }
          }}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

// Capture the current painted position before interruption, then invert only the displacement.
export function useReflow(order: string[]) {
  const root = useRef<HTMLDivElement>(null),
    prior = useRef(new Map<string, number>()),
    animations = useRef(new Map<string, Animation>());
  const signature = JSON.stringify(order);
  function capture() {
    prior.current.clear();
    root.current
      ?.querySelectorAll<HTMLElement>("[data-row]")
      .forEach((el) =>
        prior.current.set(el.dataset.row!, el.getBoundingClientRect().top),
      );
  }
  layout(() => {
    const running = animations.current;
    running.forEach((a) => a.cancel());
    running.clear();
    if (!reduced() && prior.current.size <= 80) {
      const nodes = Array.from(
        root.current?.querySelectorAll<HTMLElement>("[data-row]") || [],
      );
      const tops = nodes.map((el) => el.getBoundingClientRect().top);
      nodes.forEach((el, i) => {
        const id = el.dataset.row!,
          old = prior.current.get(id);
        if (old === tops[i] || el.hasAttribute("data-dragging")) return;
        const from =
          old === undefined
            ? { opacity: 0, transform: "translateY(-8px)" }
            : { transform: "translateY(" + (old - tops[i]) + "px)" };
        running.set(
          id,
          el.animate([from, { transform: "none", opacity: 1 }], {
            duration: 220,
            easing: "cubic-bezier(.2,.75,.25,1)",
          }),
        );
      });
    }
    prior.current.clear();
    return () => {
      running.forEach((a) => a.cancel());
      running.clear();
    };
  }, [signature]);
  return { root, capture };
}

export function useNavigationMotion(index: number, step: number) {
  const previous = useRef({ index, step });
  layout(() => {
    const before = previous.current;
    previous.current = { index, step };
    const delta =
      step >= 0 && before.step >= 0 ? step - before.step : index - before.index;
    if (!delta || reduced()) return;
    const node = document.querySelector<HTMLElement>("#content>.stack");
    if (!node) return;
    const animation = node.animate(
      [
        { translate: (delta > 0 ? "16px" : "-16px") + " 0", opacity: 0.86 },
        { translate: "0 0", opacity: 1 },
      ],
      { duration: 200, easing: "ease-out" },
    );
    return () => animation.cancel();
  }, [index, step]);
}

export function MagneticLabel({ children }: { children: ReactNode }) {
  const label = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = label.current!,
      button = el.closest("button")!;
    const reset = () => {
      el.style.translate = "";
    };
    function lean(e: PointerEvent) {
      if (
        e.pointerType !== "mouse" ||
        reduced() ||
        !matchMedia("(hover:hover) and (pointer:fine)").matches
      )
        return;
      const box = button.getBoundingClientRect();
      el.style.translate =
        ((e.clientX - box.left) / box.width - 0.5) * 4 +
        "px " +
        ((e.clientY - box.top) / box.height - 0.5) * 4 +
        "px";
    }
    button.addEventListener("pointermove", lean);
    button.addEventListener("pointerleave", reset);
    button.addEventListener("pointercancel", reset);
    return () => {
      button.removeEventListener("pointermove", lean);
      button.removeEventListener("pointerleave", reset);
      button.removeEventListener("pointercancel", reset);
    };
  }, []);
  return (
    <span className="lean" ref={label}>
      {children}
    </span>
  );
}
