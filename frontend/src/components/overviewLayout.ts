import type { Core } from "cytoscape";
import type { Network } from "./Graph";

// Split the bank rows across two wings. Keep a bank's services adjacent,
// then order vendors by the average position of their incoming links.
export function lanes(net: Network) {
  const points = new Map<string, { x: number; y: number }>();
  const banks = net.nodes.filter((n) => n.type === "institution");
  const serviceIds = new Set(
    net.nodes.filter((n) => n.type === "service").map((n) => n.id),
  );
  const rows = banks.map((b) => ({
    bank: b.id,
    children: net.edges
      .filter((e) => e.source === b.id && serviceIds.has(e.target))
      .map((e) => e.target),
  }));
  const half = Math.ceil(rows.length / 2);
  for (const [wing, sign] of [
    [rows.slice(0, half), -1],
    [rows.slice(half), 1],
  ] as const) {
    const height = wing.reduce(
      (n, row) => n + Math.max(1, row.children.length) * 26 + 8,
      0,
    );
    let y = (-height + 34) / 2;
    for (const { bank, children } of wing) {
      points.set(bank, {
        x: sign * 520,
        y: y + Math.max(0, children.length - 1) * 13,
      });
      children.forEach((id, i) =>
        points.set(id, { x: sign * 416, y: y + i * 26 }),
      );
      y += Math.max(1, children.length) * 26 + 8;
    }
  }
  const vendors = net.nodes
    .filter((n) => n.type === "vendor")
    .map((n) => {
      const incoming = net.edges
        .filter((e) => e.target === n.id)
        .flatMap((e) => points.get(e.source) || []);
      return {
        id: n.id,
        sign: incoming.reduce((sum, p) => sum + p.x, 0) < 0 ? -1 : 1,
        y:
          incoming.reduce((sum, p) => sum + p.y, 0) /
          Math.max(1, incoming.length),
      };
    });
  for (const side of [-1, 1]) {
    const lane = vendors
      .filter((n) => n.sign === side)
      .sort((a, b) => a.y - b.y);
    lane.forEach((n, i) =>
      points.set(n.id, {
        x: side * 260,
        y:
          (i - (lane.length - 1) / 2) *
          Math.max(92, 560 / Math.max(lane.length - 1, 1)),
      }),
    );
  }
  const upstream = net.nodes
    .filter((n) => !points.has(n.id))
    .sort((a, b) => a.type.localeCompare(b.type));
  upstream.forEach((n, i) =>
    points.set(n.id, {
      x: 0,
      y:
        (i - (upstream.length - 1) / 2) *
        Math.max(84, 660 / Math.max(upstream.length - 1, 1)),
    }),
  );
  return points;
}

// Screen-space labels keep text legible and omit colliding candidates after drag or zoom.
export function placeLabels(c: Core, layer: HTMLDivElement, detail = false) {
  const nodes = c.nodes(":visible").toArray();
  const radial = detail && c.nodes().length > 10;
  const boxes = nodes.map((n) => {
    const { x, y } = n.renderedPosition();
    const r = n.renderedOuterWidth() / 2 + 2;
    return { x, y, w: r, h: r };
  });
  const priority = (n: (typeof nodes)[number]) =>
    n.hasClass("picked") || n.hasClass("route")
      ? 0
      : ["vendor", "sub_vendor", "region"].includes(n.data("type"))
        ? 1
        : 2;
  const fragment = document.createDocumentFragment();
  const candidates = [];
  for (const n of nodes.sort((a, b) => priority(a) - priority(b))) {
    const { x, y } = n.renderedPosition();
    // In the radial view keep the selected chain readable at fit zoom.
    // Preserve every node and expose its full label on hover or zoom.
    if (radial && priority(n) !== 0 && c.zoom() < 1 && !n.hasClass("over")) {
      if (
        n.hasClass("dim") ||
        (priority(n) === 2 &&
          !(
            (n.hasClass("failed") || n.hasClass("focus")) &&
            n.data("type") === "institution"
          ))
      )
        continue;
    }
    const label = n.data("full") as string;
    const text =
      n.data("type") === "service" && c.zoom() < 1.2
        ? label.split(" · ").at(-1)!
        : c.zoom() < 0.95
          ? label
              .replace(" Provider ", " ")
              .replace("SYNTHETIC-REGION-", "")
              .replace("Mobile Banking Platform", "Mobile Banking")
          : label;
    if (
      (!detail || radial) &&
      priority(n) === 2 &&
      c.zoom() < (n.data("type") === "service" ? 0.68 : 0.55)
    )
      continue;
    const span = document.createElement("span");
    span.textContent = text;
    span.className = n.hasClass("dim") ? "quiet" : "";
    fragment.append(span);
    candidates.push({ n, x, y, span });
  }
  // Batch measurement before changing any positions to avoid per-label reflow.
  layer.replaceChildren(fragment);
  const measured = candidates.map((item) => ({
    ...item,
    w: item.span.offsetWidth / 2 + 2,
    h: item.span.offsetHeight / 2 + 2,
  }));
  for (const { n, span, x, y, w, h } of measured) {
    const offset = n.renderedOuterHeight() / 2 + h + 5;
    const side = n.renderedOuterWidth() / 2 + w + 5;
    const spots = [
      [x, y + offset],
      [x, y - offset],
      [x + side, y],
      [x - side, y],
    ];
    if (n.data("type") === "institution") spots.reverse();
    const spot = spots.find(
      ([px, py]) =>
        px >= w &&
        px + w <= c.width() &&
        py >= h &&
        py + h <= c.height() &&
        !boxes.some(
          (b) => Math.abs(b.x - px) < b.w + w && Math.abs(b.y - py) < b.h + h,
        ),
    );
    if (!spot) {
      span.remove();
      continue;
    }
    const [cx, cy] = spot;
    boxes.push({ x: cx, y: cy, w, h });
    span.style.left = cx + "px";
    span.style.top = cy + "px";
  }
}
