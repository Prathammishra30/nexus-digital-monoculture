import {
  useEffect,
  useRef,
  useState,
  type PointerEvent,
  type ReactNode,
} from "react";
import { ArrowUp, ArrowDown, GripVertical, Trash2, Undo2 } from "lucide-react";
import { nameOf, type Graph } from "../services/api";
import { Counter, Switcher, useReflow } from "./Motion";

export type ReviewState = {
  order: string[];
  removed?: { id: string; at: number };
  tab: number;
};
export function Review({
  graph,
  initial,
  review,
  save,
  children,
  select,
}: {
  graph: Graph;
  initial: string[];
  review?: ReviewState;
  save: (x: ReviewState) => void;
  children: ReactNode;
  select: (id: string) => void;
}) {
  const state = review ?? { order: initial, tab: 0 };
  const { order, removed, tab } = state;
  const [message, say] = useState(""),
    [held, hold] = useState(""),
    [leaving, leave] = useState("");
  const { root, capture } = useReflow(order);
  const drag = useRef<{
    id: string;
    original: string[];
    y: number;
    pointer: number;
    button: HTMLDivElement;
  } | null>(null);
  const active = useRef<Animation | null>(null);
  const undo = useRef<HTMLButtonElement>(null);
  const pendingFocus = useRef<number | null>(null);
  useEffect(() => {
    const index = pendingFocus.current;
    if (index === null) return;
    pendingFocus.current = null;
    if (index === -1) undo.current?.focus();
    else
      root.current
        ?.querySelectorAll<HTMLButtonElement>(".handle")[index]
        ?.focus();
  }, [removed, root]);
  const rows = () =>
    Array.from(root.current?.querySelectorAll<HTMLElement>("[data-row]") || []);
  const label = (id: string) => nameOf(graph, id);
  const announce = (id: string, index: number) =>
    say(label(id) + ", position " + (index + 1) + " of " + order.length);
  function move(id: string, to: number) {
    const from = order.indexOf(id);
    if (from < 0 || to === from || to < 0 || to >= order.length) return;
    const next = [...order];
    next.splice(from, 1);
    next.splice(to, 0, id);
    capture();
    save({ ...state, order: next });
    announce(id, to);
  }
  function finish(cancel = false) {
    const d = drag.current;
    if (!d) return;
    drag.current = null;
    hold("");
    if (d.button.hasPointerCapture(d.pointer))
      d.button.releasePointerCapture(d.pointer);
    if (cancel) {
      capture();
      save({ ...state, order: d.original });
      say("Reorder cancelled.");
    } else announce(d.id, order.indexOf(d.id));
  }
  useEffect(() => {
    if (!held) return;
    function escape(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        finish(true);
      }
    }
    const cancel = () => finish(true);
    let frame = 0;
    const scroll = () => {
      const d = drag.current;
      if (!d) return;
      const dy = d.y < 64 ? -10 : d.y > innerHeight - 64 ? 10 : 0;
      if (dy) {
        window.scrollBy(0, dy);
        reorder(d.y);
      }
      frame = requestAnimationFrame(scroll);
    };
    frame = requestAnimationFrame(scroll);
    window.addEventListener("keydown", escape, true);
    window.addEventListener("blur", cancel);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("keydown", escape, true);
      window.removeEventListener("blur", cancel);
    };
  });
  useEffect(
    () => () => {
      active.current?.cancel();
    },
    [],
  );
  function reorder(y: number) {
    const d = drag.current;
    if (!d) return;
    const all = rows(),
      target = all.findIndex((el) => {
        const container = el.offsetParent?.getBoundingClientRect().top ?? 0;
        return y < container + el.offsetTop + el.offsetHeight;
      });
    move(d.id, target < 0 ? order.length - 1 : target);
  }
  function start(e: PointerEvent<HTMLButtonElement>, id: string) {
    if (!e.isPrimary || e.button !== 0 || leaving) return;
    const panel = root.current;
    if (!panel) return;
    panel.setPointerCapture(e.pointerId);
    drag.current = {
      id,
      original: order,
      y: e.clientY,
      pointer: e.pointerId,
      button: panel,
    };
    hold(id);
    say("Moving " + label(id) + ". Escape cancels.");
  }
  function remove(id: string, at: number) {
    if (active.current || held) return;
    function commit() {
      capture();
      save({
        ...state,
        order: order.filter((item) => item !== id),
        removed: { id, at },
      });
      leave("");
      say(label(id) + " removed from your review list. Undo available.");
      active.current = null;
      pendingFocus.current = -1;
    }
    const row = rows()[at];
    if (!row || matchMedia("(prefers-reduced-motion:reduce)").matches) {
      commit();
      return;
    }
    leave(id);
    const motion = row.animate(
      [{ opacity: 1 }, { opacity: 0, transform: "translateX(8px)" }],
      { duration: 160, fill: "forwards" },
    );
    active.current = motion;
    motion.onfinish = commit;
  }
  function restore() {
    if (!removed || held || leaving) return;
    const next = [...order];
    next.splice(removed.at, 0, removed.id);
    capture();
    save({ tab, order: next });
    say(label(removed.id) + " restored to position " + (removed.at + 1));
    pendingFocus.current = removed.at;
  }
  return (
    <>
      <Switcher
        options={["By impact", "Review list"]}
        active={tab}
        onChange={(i) => {
          if (!leaving && !held) save({ ...state, tab: i });
        }}
      />
      <div
        id="reviewPanel"
        role="tabpanel"
        aria-labelledby={"reviewTab" + tab}
        ref={root}
        onPointerMove={(e) => {
          const d = drag.current;
          if (d && d.pointer === e.pointerId) {
            d.y = e.clientY;
            reorder(d.y);
          }
        }}
        onPointerCancel={() => finish(true)}
        onLostPointerCapture={() => finish(true)}
        onPointerUp={() => finish()}
      >
        {tab === 0 ? (
          children
        ) : (
          <>
            <p>
              <Counter value={order.length} /> for review · Personal order for
              this session. Moving or removing items leaves calculated rankings
              intact.
            </p>
            {order.map((id, i) => (
              <div
                key={id}
                className="queueRow"
                data-row={id}
                data-dragging={held === id ? "" : undefined}
              >
                <button
                  type="button"
                  className="handle"
                  aria-label={"Move " + label(id)}
                  title="Drag or use arrow keys"
                  disabled={!!leaving}
                  onKeyDown={(e) => {
                    if (["ArrowDown", "ArrowUp"].includes(e.key)) {
                      e.preventDefault();
                      move(id, i + (e.key === "ArrowUp" ? -1 : 1));
                    }
                  }}
                  onPointerDown={(e) => start(e, id)}
                >
                  <GripVertical />
                </button>
                <button
                  className="queueName"
                  disabled={!!leaving}
                  onClick={() => select(id)}
                >
                  {label(id)}
                </button>
                <button
                  aria-label={"Move up " + label(id)}
                  disabled={!!leaving || i === 0}
                  onClick={() => move(id, i - 1)}
                >
                  <ArrowUp />
                </button>
                <button
                  aria-label={"Move down " + label(id)}
                  disabled={!!leaving || i === order.length - 1}
                  onClick={() => move(id, i + 1)}
                >
                  <ArrowDown />
                </button>
                <button
                  aria-label={"Remove " + label(id) + " from review"}
                  disabled={!!leaving}
                  onClick={() => remove(id, i)}
                >
                  <Trash2 />
                </button>
              </div>
            ))}
            {!order.length && (
              <p>No items left. Return to By impact for the calculated list.</p>
            )}
            {removed && (
              <div className="row">
                <span>Removed {label(removed.id)}</span>
                <button ref={undo} onClick={restore} disabled={!!leaving}>
                  <Undo2 /> Undo
                </button>
              </div>
            )}
            <span role="status" className="sr">
              {message}
            </span>
          </>
        )}
      </div>
    </>
  );
}
