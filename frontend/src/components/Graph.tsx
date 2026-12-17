import { useEffect, useRef, useState } from "react";
import cytoscape, { type Core, type StylesheetJson } from "cytoscape";
import { Maximize, Minus, Plus } from "lucide-react";
import { clean, nameOf, type Graph, type Simulation } from "../services/api";

export const colors: Record<string, string> = {
  institution: "#af98ff",
  service: "#579bff",
  vendor: "#36d9ef",
  sub_vendor: "#f5b963",
  region: "#42d2a4",
};
export type Network = {
  nodes: { id: string; type: string; label: string }[];
  edges: { id: string; source: string; target: string; kind: string }[];
};
function layout(net: Network, ai: boolean) {
  const groups = new Map<string, typeof net.nodes>();
  for (const n of net.nodes) {
    const arr = groups.get(n.type) || [];
    arr.push(n);
    groups.set(n.type, arr);
  }
  const coord = (i: number, n: number, x: number, y: number, offset = 0) => ({
    x: Math.cos(2 * Math.PI * (i / n + offset)) * x,
    y: Math.sin(2 * Math.PI * (i / n + offset)) * y,
  });
  const bank = groups.get("institution") || [];
  const positions = new Map<string, { x: number; y: number }>();
  bank.forEach((n, i) => {
    positions.set(n.id, coord(i, bank.length, 460, 265));
    const children = net.edges.filter(
      (e) => e.source === n.id && e.kind === "NOT_A_DEPENDENCY",
    );
    children.forEach((e, j) =>
      positions.set(
        e.target,
        coord(
          i + (j - (children.length - 1) / 2) * 0.36,
          bank.length,
          371,
          210,
        ),
      ),
    );
  });
  const nodes = net.nodes.map((n) => {
    const group = groups.get(n.type)!;
    const i = group.indexOf(n);
    const dim: Record<string, number[]> = {
      vendor: [242, 133, 0],
      sub_vendor: [98, 54, 0.125],
      region: [318, 177, 0.074],
      component: [417, 237, 0.019],
      capability: [190, 108, 0.05],
    };
    const [x, y, offset] = dim[n.type] || [315, 185, 0];
    const position =
      positions.get(n.id) || coord(i, group.length, x, y, offset);
    const size = ai
      ? 18
      : (
          {
            institution: 16,
            service: 10,
            region: 20,
            vendor: 29,
            sub_vendor: 21,
          } as Record<string, number>
        )[n.type] || 16;
    const label =
      ai || net.nodes.length <= 10
        ? clean(n.label)
        : n.type === "region"
          ? n.label.replace("SYNTHETIC-REGION-", "")
          : n.type === "service" ||
              n.type === "institution" ||
              group.length > 15
            ? ""
            : n.label
                .replace(" Provider ", " ")
                .replace("Mobile Banking Platform", "Mobile Banking");
    if (!ai && net.nodes.length <= 10) {
      const lane = [
        "institution",
        "service",
        "vendor",
        "sub_vendor",
        "region",
      ].indexOf(n.type);
      position.x = lane * 200;
      position.y = (i - (group.length - 1) / 2) * 115;
    }
    return {
      data: {
        ...n,
        size,
        label: label.length > 24 ? label.slice(0, 22) + "…" : label,
        full: n.label,
        color:
          colors[n.type] || (n.type === "capability" ? "#a78bfa" : "#36d9ef"),
      },
      position,
    };
  });
  return [...nodes, ...net.edges.map((e) => ({ data: e }))];
}
const style: StylesheetJson = [
  {
    selector: "node",
    style: {
      "background-color": "data(color)",
      width: "data(size)",
      height: "data(size)",
      "border-width": 2,
      "border-color": "#0b1727",
      "outline-width": 1.5,
      "outline-color": "data(color)",
      "outline-opacity": 0.8,
      label: "data(label)",
      color: "#daeafd",
      "font-size": 14,
      "font-weight": 600,
      "font-family": "Inter Variable,Arial",
      "text-margin-y": 7,
      "text-background-color": "#0b1524",
      "text-background-opacity": 0.94,
      "text-background-padding": "3px",
      "text-background-shape": "roundrectangle",
      "text-valign": "bottom",
      "min-zoomed-font-size": 7,
    },
  },
  {
    selector: 'node[type="vendor"],node[type="capability"]',
    style: {
      "underlay-color": "data(color)",
      "underlay-opacity": 0.12,
      "underlay-padding": 8,
      "border-width": 4,
    },
  },
  {
    selector: 'node[type="institution"]',
    style: { shape: "round-rectangle", "outline-width": 1 },
  },
  { selector: 'node[type="region"]', style: { shape: "diamond" } },
  { selector: 'node[type="sub_vendor"]', style: { shape: "hexagon" } },
  {
    selector: "edge",
    style: {
      "curve-style": "bezier",
      width: 1.6,
      "line-color": "#3f8fac",
      "target-arrow-shape": "triangle",
      "target-arrow-color": "#60bfd5",
      "arrow-scale": 0.65,
      opacity: 0.69,
    },
  },
  {
    selector: 'edge[kind="NOT_A_DEPENDENCY"]',
    style: {
      "line-color": "#938cdd",
      "target-arrow-shape": "none",
      width: 1.8,
    },
  },
  {
    selector: 'edge[kind="UNKNOWN"]',
    style: {
      "line-style": "dashed",
      "line-color": "#e4b566",
      opacity: 0.52,
      "target-arrow-shape": "none",
    },
  },
  {
    selector: 'edge[kind="ALTERNATIVE"]',
    style: { "line-style": "dotted", width: 3, "line-color": "#a78bfa" },
  },
  {
    selector:
      'edge[kind="OBSERVES"], edge[kind="OBSERVED_PROVIDER"], edge[kind="INVOKES"], edge[kind="VERIFIES"], edge[kind="STORES"], edge[kind="EXPERIMENTAL"]',
    style: { "line-style": "dashed", "line-color": "#9f95c6" },
  },
  { selector: ".dim", style: { opacity: 0.16 } },
  {
    selector: "edge.focus",
    style: {
      width: 3,
      opacity: 1,
      "line-color": "#59e4f7",
      "target-arrow-color": "#59e4f7",
    },
  },
  {
    selector: "node.focus",
    style: { "outline-width": 3, "outline-opacity": 1 },
  },
  {
    selector: "node.picked",
    style: {
      "outline-color": "#fff",
      "outline-width": 3,
      "outline-offset": 5,
      "outline-opacity": 1,
      "z-index": 30,
      label: "data(full)",
    },
  },
  {
    selector: "node.unknown",
    style: {
      "background-color": "#f0b45c",
      "outline-color": "#f0b45c",
      shape: "diamond",
      width: 16,
      height: 16,
    },
  },
  {
    selector: ".failed",
    style: {
      "background-color": "#ff5268",
      "outline-color": "#ff5268",
      "underlay-color": "#ff5268",
      "line-color": "#ff5268",
      "target-arrow-color": "#ff5268",
      opacity: 1,
      "z-index": 15,
    },
  },
  { selector: "edge.failed", style: { width: 3.5 } },
  { selector: ".hide", style: { display: "none" } },
];
export default function GraphView({
  graph,
  network,
  selected,
  onSelect,
  filter = "",
  result,
  step = 0,
}: {
  graph?: Graph;
  network?: Network;
  selected?: string;
  onSelect?: (id: string) => void;
  filter?: string;
  result?: Simulation;
  step?: number;
}) {
  const host = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  const handler = useRef(onSelect);
  handler.current = onSelect;
  const [tip, setTip] = useState("");
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const el = host.current!;
    const net = network || {
      nodes: graph!.nodes.map((n) => ({
        id: n.node_id,
        type: n.entity_type,
        label: nameOf(graph!, n.node_id),
      })),
      edges: graph!.edges.map((e) => ({
        id: e.edge_id,
        source: e.source_id,
        target: e.target_id,
        kind: e.semantics,
      })),
    };
    const core = cytoscape({
      container: el,
      elements: layout(net, !!network),
      style,
      layout: { name: "preset", padding: 38 },
      minZoom: 0.12,
      maxZoom: 4,

      autoungrabify: true,
      boxSelectionEnabled: false,
    });
    cy.current = core;
    core.on("tap", "node", (e) => handler.current?.(e.target.id()));
    core.on("mouseover", "node", (e) => setTip(e.target.data("full")));
    core.on("mouseout", "node", () => setTip(""));
    const observer = new ResizeObserver(() => {
      core.resize();
      core.fit(undefined, 38);
    });
    observer.observe(el);
    setReady(true);
    return () => {
      observer.disconnect();
      core.destroy();
      cy.current = null;
    };
  }, [graph, network]);
  useEffect(() => {
    const c = cy.current;
    if (!c) return;
    c.batch(() => {
      c.elements().removeClass("dim picked focus unknown failed hide");
      if (filter)
        c.nodes()
          .filter((n) => n.data("type") !== filter)
          .addClass("hide");
      const node = c.getElementById(selected || "");
      if (node.length && !filter) {
        node.addClass("picked");
        if (!result) {
          const related = node
            .predecessors()
            .union(node.successors())
            .union(node);
          c.elements().difference(related).addClass("dim");
          related.addClass("focus");
        }
      }
      if (result) {
        const hits = new Set([
          ...result.failed_dependency_ids,
          ...result.affected_institution_ids,
          ...result.unavailable_service_instance_ids,
          ...result.affected_vendor_ids,
        ]);
        result.indeterminate_service_instance_ids.forEach((id) =>
          c.getElementById(id).addClass("unknown"),
        );
        result.failed_dependency_ids.forEach((id) =>
          c.getElementById(id).addClass("failed"),
        );
        const depth = Math.max(
          1,
          ...result.dependency_paths.map((p) => p.edge_ids.length),
        );
        result.dependency_paths.forEach((p) => {
          p.node_ids
            .slice()
            .reverse()
            .forEach((id, i) => {
              if (i <= step && hits.has(id))
                c.getElementById(id).addClass("failed");
            });
          p.edge_ids
            .slice()
            .reverse()
            .slice(0, step)
            .forEach((id) => c.getElementById(id).addClass("failed"));
        });
        if (step >= depth)
          hits.forEach((id) => c.getElementById(id).addClass("failed"));
      }
    });
    const el = host.current!;
    el.dataset.affected = c
      .nodes('.failed[type="institution"]')
      .map((n) => n.id())
      .join(",");
    el.dataset.unknown = String(c.nodes(".unknown").length);
    el.dataset.links = String(c.edges().length);
    el.dataset.paths = c
      .edges(".failed")
      .map((e) => e.id())
      .join(",");
    el.dataset.count = String(c.nodes().length);
  }, [graph, network, result, step, selected, filter]);
  function zoom(by: number) {
    const c = cy.current;
    if (!c) return;
    if (!by) c.fit(undefined, 38);
    else
      c.zoom({
        level: c.zoom() * by,
        renderedPosition: { x: c.width() / 2, y: c.height() / 2 },
      });
  }
  return (
    <div className="graph">
      <div
        className="canvas"
        ref={host}
        role="img"
        aria-label={
          network
            ? "AI infrastructure relationships"
            : "Register dependency network"
        }
      />
      {!ready && <span role="status">Drawing graph…</span>}
      <div className="controls">
        {[
          [Plus, "Zoom in", 1.25],
          [Minus, "Zoom out", 0.8],
          [Maximize, "Fit graph", 0],
        ].map(([Icon, label, by]) => {
          const I = Icon as typeof Plus;
          return (
            <button
              key={String(label)}
              title={String(label)}
              aria-label={String(label)}
              onClick={() => zoom(Number(by))}
            >
              <I size={17} />
            </button>
          );
        })}
      </div>
      {tip && <span className="tip">{tip}</span>}
    </div>
  );
}
