import type { Core, Position } from "cytoscape";
import type { Simulation } from "../services/api";

export type Link = { id: string; source: string; target: string; kind: string };
type Signal = { edge: Link; reverse: boolean; hop: number; arrival: boolean };
export type Intent = "inspect" | "agent" | "recover" | "failure";
const hues = {
  inspect: "#53e7fa",
  agent: "#b699ff",
  recover: "#38d6a1",
  failure: "#ff536b",
};
export const stageMs = 770;

// Explore ancestors and descendants independently. Never fan out to siblings.
export function signals(
  edges: Link[],
  start: string,
  result?: Simulation,
  step = 0,
) {
  const seen = new Set([start]),
    used = new Set<string>(),
    plan: Signal[] = [];
  function add(edge: Link, reverse: boolean, hop: number) {
    if (used.has(edge.id) || plan.length >= 96) return;
    const end = reverse ? edge.source : edge.target;
    const arrival = !seen.has(end);
    plan.push({ edge, reverse, hop, arrival });
    seen.add(end);
    used.add(edge.id);
    return arrival;
  }
  if (result) {
    const byId = new Map(edges.map((e) => [e.id, e]));
    for (const p of result.dependency_paths) {
      const i = p.edge_ids.length - step - 1;
      const edge = byId.get(p.edge_ids[i]);
      if (
        edge &&
        edge.source === p.node_ids[i] &&
        edge.target === p.node_ids[i + 1] &&
        result.failed_dependency_ids.includes(p.node_ids.at(-1)!)
      )
        add(edge, true, 0);
    }
    return plan;
  }
  for (const reverse of [false, true]) {
    let front = new Set([start]);
    for (let hop = 0; hop < 3 && front.size; hop++) {
      const next = new Set<string>();
      for (const e of edges) {
        if (
          front.has(reverse ? e.target : e.source) &&
          add(e, reverse, hop) &&
          e.kind !== "UNKNOWN"
        )
          next.add(reverse ? e.source : e.target);
      }
      front = next;
    }
  }
  return plan;
}

// The pulse follows the edge's actual clipped endpoints and quadratic controls.
function geometry(c: Core, { edge, reverse }: Signal) {
  const e = c.getElementById(edge.id);
  if (!e.length || !e.visible()) return;
  const a = e.renderedSourceEndpoint(),
    b = e.renderedTargetEndpoint();
  const controls = (e.controlPoints() || []).map((p) => ({
    x: p.x * c.zoom() + c.pan().x,
    y: p.y * c.zoom() + c.pan().y,
  }));
  if (!a || !b || controls.length > 1) return;
  const m = controls[0] || { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
  const at = (u: number) => {
    const t = reverse ? 1 - u : u;
    const axis = (k: "x" | "y") =>
      (1 - t) ** 2 * a[k] + 2 * t * (1 - t) * m[k] + t * t * b[k];
    return { x: axis("x"), y: axis("y") };
  };
  return {
    at,
    ms: Math.min(475, 210 + Math.hypot(a.x - b.x, a.y - b.y) * 0.64),
  };
}

function ring(
  ctx: CanvasRenderingContext2D,
  p: Position,
  t: number,
  r: number,
  color: string,
) {
  if (t < 0 || t >= 1) return;
  ctx.strokeStyle = color;
  ctx.globalAlpha = Math.exp(-2 * t) * (1 - t);
  ctx.lineWidth = 2.6 - 2 * t;
  ctx.beginPath();
  ctx.arc(p.x, p.y, 5 + r * (1 - (1 - t) ** 2), 0, Math.PI * 2);
  ctx.stroke();
}

export function animate(
  c: Core,
  layer: HTMLCanvasElement,
  origin: string,
  plan: Signal[],
  intent: Intent,
  contact: boolean,
  speed: number,
) {
  const ctx = layer.getContext("2d")!;
  const media = matchMedia("(prefers-reduced-motion: reduce)");
  const node = c.getElementById(origin);
  const color = hues[intent];
  let frame = 0,
    last = performance.now(),
    elapsed = 0,
    paused = false;
  const clear = () => {
    ctx.clearRect(0, 0, layer.width, layer.height);
    layer.dataset.active = "false";
  };
  function stop() {
    cancelAnimationFrame(frame);
    clear();
    media.removeEventListener("change", stop);
  }
  function draw(now: number) {
    if (!node.length || !node.visible() || media.matches) return stop();
    if (!paused) elapsed += (now - last) * speed;
    last = now;
    const scale = Math.min(devicePixelRatio, 2);
    const width = Math.round(c.width() * scale),
      height = Math.round(c.height() * scale);
    if (layer.width !== width || layer.height !== height) {
      layer.width = width;
      layer.height = height;
    }
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.clearRect(0, 0, width, height);
    const p = node.renderedPosition();
    layer.dataset.origin = [p.x, p.y].join(",");
    layer.dataset.active = "true";
    if (contact) {
      ring(ctx, p, elapsed / 115, 14, color);
      for (let i = 0; i < 3; i++)
        ring(ctx, p, (elapsed - 130 * i) / 645, 98 - i * 9, color);
    }
    for (const item of plan) {
      const shape = geometry(c, item);
      if (!shape) continue;
      const start = item.hop * 400 + 55;
      const phase = (elapsed - start) / shape.ms;
      if (phase < 0) continue;
      const unknown = item.edge.kind === "UNKNOWN";
      const hue = unknown ? "#f5b85a" : color;
      if (phase <= 1) {
        ctx.globalAlpha = 0.98;
        ctx.lineWidth = 3;
        ctx.strokeStyle = hue;
        ctx.setLineDash(
          unknown || item.edge.kind === "ALTERNATIVE" ? [4, 4] : [],
        );
        ctx.beginPath();
        for (let i = 8; i >= 0; i--) {
          const v = shape.at(Math.max(0, phase - i * 0.034));
          ctx.lineTo(v.x, v.y);
        }
        ctx.stroke();
        ctx.setLineDash([]);
        const tip = shape.at(phase);
        ctx.fillStyle = "#f6fdff";
        ctx.beginPath();
        ctx.arc(tip.x, tip.y, 3, 0, Math.PI * 2);
        ctx.fill();
      } else if (item.arrival) {
        const dest = c.getElementById(
          item.reverse ? item.edge.source : item.edge.target,
        );
        ring(
          ctx,
          dest.renderedPosition(),
          (elapsed - start - shape.ms) / 315,
          29,
          hue,
        );
      }
    }
    if (elapsed > Math.max(910, ...plan.map((x) => x.hop * 400 + 860))) stop();
    else if (!paused) frame = requestAnimationFrame(draw);
  }
  media.addEventListener("change", stop);
  layer.dataset.edges = plan.map((x) => x.edge.id).join(",");
  layer.dataset.intent = intent;
  frame = requestAnimationFrame(draw);
  return {
    stop,
    pause(value: boolean) {
      if (value === paused) return;
      paused = value;
      last = performance.now();
      cancelAnimationFrame(frame);
      if (layer.dataset.active === "true" || elapsed === 0)
        frame = requestAnimationFrame(draw);
    },
  };
}
