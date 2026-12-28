import { lanes, placeLabels } from "./overviewLayout";
import { useEffect, useRef, useState } from "react";
import cytoscape, { type Core, type StylesheetJson } from "cytoscape";
import { animate, signals, type Intent } from "./ripple";
import { Expand, Focus, Hand, Maximize, Minus, Plus } from "lucide-react";
import { clean, nameOf, type Graph, type Simulation } from "../services/api";

export const colors: Record<string, string> = {
  institution: "#af98ff",
  service: "#579bff",
  vendor: "#36d9ef",
  sub_vendor: "#f5b963",
  region: "#42d2a4",
};
const ink = {
  recovered: "#38d6a1",
  outage: "#ff5268",
  uncertain: "#f0b45c",
  path: "#5ee0c2",
  capability: "#a78bfa",
  focusLight: "#005581",
  recoveredLight: "#00633d",
  outageLight: "#ba1737",
  uncertainLight: "#a85500",
  pathLight: "#006556",
};
export type Network = {
  nodes: { id: string; type: string; label: string }[];
  edges: { id: string; source: string; target: string; kind: string }[];
};
function layout(
  net: Network,
  ai: boolean,
  overview: boolean,
  adaptiveLabels: boolean,
) {
  const grouped = overview ? lanes(net) : undefined;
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
        size: overview && n.type === "service" ? 15 : size,
        shape: overview && n.type === "service" ? "triangle" : "ellipse",
        label: adaptiveLabels
          ? ""
          : label.length > 24
            ? label.slice(0, 22) + "…"
            : label,
        full: n.label.length > 32 ? n.label.slice(0, 30) + "…" : n.label,
        color:
          colors[n.type] ||
          (n.type === "capability" ? ink.capability : colors.vendor),
      },
      position: grouped?.get(n.id) || position,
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
      "font-size": 16,
      "font-weight": 600,
      "font-family": "Inter Variable,Arial",
      "text-margin-y": 7,
      "text-background-color": "#0b1524",
      "text-background-opacity": 0.94,
      "text-background-padding": "3px",
      "text-background-shape": "roundrectangle",
      "text-valign": "bottom",
      "min-zoomed-font-size": 10,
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
  { selector: 'node[shape="triangle"]', style: { shape: "triangle" } },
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
      opacity: 0.78,
      "target-arrow-shape": "none",
    },
  },
  {
    selector: 'edge[kind="ALTERNATIVE"]',
    style: { "line-style": "dotted", width: 3, "line-color": ink.capability },
  },
  {
    selector:
      'edge[kind="OBSERVES"], edge[kind="OBSERVED_PROVIDER"], edge[kind="INVOKES"], edge[kind="VERIFIES"], edge[kind="STORES"], edge[kind="EXPERIMENTAL"]',
    style: { "line-style": "dashed", "line-color": "#9f95c6" },
  },

  { selector: ".dim", style: { opacity: 0.32 } },
  {
    selector: "edge.focus",
    style: {
      width: 2,
      opacity: 0.85,
      "line-color": "#89a9c3",
      "target-arrow-color": "#59e4f7",
    },
  },
  {
    selector: "edge.adjacent",
    style: {
      width: 4.5,
      "line-color": ink.path,
      "target-arrow-color": ink.path,
      opacity: 1,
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
      "border-color": "#fff",
    },
  },
  {
    selector: "node.unknown",
    style: {
      "background-color": ink.uncertain,
      "outline-color": ink.uncertain,
      shape: "diamond",
      width: 16,
      height: 16,
    },
  },
  {
    selector: ".failed",
    style: {
      "background-color": ink.outage,
      "outline-color": ink.outage,
      "underlay-color": ink.outage,
      "line-color": ink.outage,
      "target-arrow-color": ink.outage,
      opacity: 1,
      "z-index": 15,
    },
  },
  { selector: "edge.failed", style: { width: 3.5 } },
  {
    selector: "node:active, node.over",
    style: {
      "underlay-color": "#72eaff",
      "underlay-opacity": 0.2,
      "underlay-padding": 10,
    },
  },
  {
    selector: ".restored",
    style: {
      "background-color": ink.recovered,
      "line-color": ink.recovered,
      "outline-color": ink.recovered,
      "target-arrow-color": ink.recovered,
      opacity: 1,
      width: 4,
    },
  },
  {
    selector: "node.restored",
    style: { width: 20, height: 20, shape: "star" },
  },
  {
    selector: "node.route",
    style: { "outline-width": 4, "outline-offset": 4, "outline-opacity": 1 },
  },
  { selector: ".hide", style: { display: "none" } },
];
function graphStyle(): StylesheetJson {
  const routeColor =
    document.documentElement.dataset.theme === "light" ? "#994800" : "#ffca65";
  const path: StylesheetJson = [
    {
      selector: "edge.route",
      style: {
        width: 8,
        "line-color": routeColor,
        "target-arrow-color": routeColor,
        opacity: 1,
        "z-index": 50,
      },
    },
  ];
  if (document.documentElement.dataset.theme !== "light")
    return [...style, ...path];
  return [
    ...style,
    {
      selector: "node",
      style: {
        color: "#112b40",
        "text-background-color": "#ffffff",
        "border-color": "#23455b",
      },
    },
    {
      selector: "edge",
      style: { "line-color": "#406886", "target-arrow-color": "#355670" },
    },
    {
      selector: 'edge[kind="NOT_A_DEPENDENCY"]',
      style: { "line-color": "#4a4194" },
    },
    {
      selector: 'edge[kind="UNKNOWN"]',
      style: { "line-color": "#874400" },
    },
    {
      selector: 'edge[kind="ALTERNATIVE"]',
      style: { "line-color": "#4b3d8f" },
    },
    {
      selector:
        'edge[kind="OBSERVES"], edge[kind="OBSERVED_PROVIDER"], edge[kind="INVOKES"], edge[kind="VERIFIES"], edge[kind="STORES"], edge[kind="EXPERIMENTAL"]',
      style: { "line-color": "#51487a" },
    },
    { selector: "edge.focus", style: { "line-color": ink.focusLight } },
    {
      selector: "edge.adjacent",
      style: {
        "line-color": ink.pathLight,
        "target-arrow-color": ink.pathLight,
      },
    },
    {
      selector: "node.unknown",
      style: {
        "background-color": ink.uncertainLight,
        "outline-color": ink.uncertainLight,
      },
    },
    {
      selector: "edge.failed",
      style: {
        "line-color": ink.outageLight,
        "target-arrow-color": ink.outageLight,
      },
    },
    {
      selector: "edge.restored",
      style: {
        "line-color": ink.recoveredLight,
        "target-arrow-color": ink.recoveredLight,
      },
    },
    {
      selector: "node.restored",
      style: {
        "background-color": ink.recoveredLight,
        "outline-color": ink.recoveredLight,
      },
    },
    ...path,
    {
      selector: "node.picked",
      style: {
        "outline-color": ink.focusLight,
        "border-color": ink.focusLight,
      },
    },
  ];
}
export default function GraphView({
  graph,
  explorer,
  network,
  selected,
  onSelect,
  filter = "",
  result,
  step = 0,
  paused = false,
  speed = 1,
  replay = 0,
  recovery,
  adaptiveLabels = false,
  intent = "inspect",
}: {
  explorer?: {
    visible: string[];
    trail: string[];
    hover: string;
    preview: (id: string) => void;
  };
  graph?: Graph;
  network?: Network;
  selected?: string;
  onSelect?: (id: string) => void;
  filter?: string;
  result?: Simulation;
  step?: number;
  paused?: boolean;
  speed?: number;
  replay?: number;
  recovery?: string;
  adaptiveLabels?: boolean;
  intent?: Intent;
}) {
  const labels = useRef<HTMLDivElement>(null);
  const overview = !!explorer;
  const overlayLabels = overview || adaptiveLabels;
  const { hover, preview, trail, visible } = explorer || {};
  const host = useRef<HTMLDivElement>(null);
  const overlay = useRef<HTMLCanvasElement>(null);
  const player = useRef<ReturnType<typeof animate> | null>(null);
  const [repeat, tick] = useState(0),
    [focused, focus] = useState(false),
    [touch, gestures] = useState(
      () =>
        overview &&
        typeof window !== "undefined" &&
        matchMedia("(max-width:800px)").matches,
    ),
    [error, warn] = useState("");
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
      elements: layout(net, !!network, overview, overlayLabels),
      style: graphStyle(),
      layout: { name: "preset", padding: 38 },
      minZoom: overview ? 0.02 : 0.12,
      maxZoom: 4,

      autoungrabify: false,
      userZoomingEnabled: false,
      boxSelectionEnabled: false,
    });
    cy.current = core;
    let frame = 0;
    const redraw = () => {
      if (!labels.current || frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        if (labels.current) placeLabels(core, labels.current, !overview);
        if (overview) el.dataset.zoom = String(core.zoom());
      });
    };
    if (overlayLabels) {
      core.on("pan zoom resize position style", redraw);
      redraw();
    }

    const theme = new MutationObserver(() => core.style(graphStyle()));
    theme.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    core.on("tap", "node", (e) => {
      if (!handler.current) return;
      handler.current(e.target.id());
      tick((k) => k + 1);
    });
    core.on("dbltap", "node", (e) => {
      if (!handler.current) return;
      handler.current(e.target.id());
      focus(true);
    });
    core.on("mouseover", "node", (e) => {
      e.target.addClass("over");
      setTip(e.target.data("full"));
      preview?.(e.target.id());
    });
    core.on("mouseout", "node", (e) => {
      e.target.removeClass("over");
      setTip("");
      preview?.("");
    });
    const observer = new ResizeObserver(() => {
      core.resize();
      core.fit(core.elements(":visible"), 30);
    });
    observer.observe(el);
    setReady(true);
    return () => {
      player.current?.stop();
      observer.disconnect();
      theme.disconnect();
      core.destroy();
      cancelAnimationFrame(frame);
      cy.current = null;
    };
  }, [graph, network, overview, overlayLabels, preview]);
  useEffect(() => {
    const c = cy.current;
    if (!c) return;
    player.current?.stop();
    const node = c.getElementById(hover || selected || "");
    c.batch(() => {
      c.elements().removeClass(
        "dim picked focus adjacent unknown failed hide restored route",
      );
      if (visible)
        c.nodes()
          .filter((n) => !visible.includes(n.id()))
          .addClass("hide");
      if (filter)
        c.nodes()
          .filter((n) => n.data("type") !== filter)
          .addClass("hide");
      if (node.length && (!filter || node.data("type") === filter)) {
        node.addClass("picked");
        if (!result && !recovery) {
          const related = node
            .predecessors()
            .union(node.successors())
            .union(node);
          c.elements().difference(related).addClass("dim");
          related.addClass("focus");
          node.connectedEdges().addClass("adjacent");
          if (focused) c.elements().difference(related).addClass("hide");
        }
      }
      if (trail?.length && !hover) {
        const edges = c
          .edges()
          .filter((e) =>
            trail.some(
              (id, i) =>
                id === e.source().id() && trail[i + 1] === e.target().id(),
            ),
          );
        edges.addClass("route").connectedNodes().addClass("route");
        host.current!.dataset.trace = edges.map((e) => e.id()).join(",");
      } else if (overview) host.current!.dataset.trace = "";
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
    if (recovery && node.length) {
      c.getElementById(recovery).addClass("restored");
      node.addClass("restored");
    }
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
    el.dataset.selected = selected || "";
    const links = c.edges(":visible").map((e) => e.data());
    const source = recovery || selected;
    if (source && c.getElementById(source).length) {
      const plan = signals(links, source, result, step).filter(
        (x) =>
          !recovery ||
          (x.edge.source === selected && x.edge.target === recovery),
      );
      if (recovery)
        plan.forEach((item) =>
          c.getElementById(item.edge.id).addClass("restored"),
        );
      player.current = animate(
        c,
        overlay.current!,
        source,
        plan,
        result ? "failure" : recovery ? "recover" : intent,
        !step,
        speed,
      );
    }
    return () => player.current?.stop();
  }, [
    graph,
    network,
    hover,
    overview,
    trail,
    visible,
    result,
    step,
    selected,
    filter,
    replay,
    repeat,
    focused,
    intent,
    recovery,
    speed,
  ]);
  useEffect(() => {
    player.current?.pause(paused);
  }, [paused, step, replay, repeat, speed]);
  useEffect(() => {
    const c = cy.current;
    if (!c) return;
    const small = matchMedia("(pointer:coarse), (max-width: 800px)");
    function change() {
      c!.userPanningEnabled(!small.matches || touch);
      c!.userZoomingEnabled(touch || (overview && !small.matches));
      c!.autoungrabify(small.matches && !touch);
    }
    change();
    small.addEventListener("change", change);
    return () => small.removeEventListener("change", change);
  }, [graph, network, touch, overview]);
  useEffect(() => {
    const c = cy.current;
    if (c && c.nodes(":visible").length) c.fit(c.elements(":visible"), 32);
  }, [focused, filter, focused ? selected : "", graph, network, visible]);
  function zoom(by: number) {
    const c = cy.current;
    if (!c) return;
    if (!by) c.fit(c.elements(":visible"), 32);
    else
      c.zoom({
        level: c.zoom() * by,
        renderedPosition: { x: c.width() / 2, y: c.height() / 2 },
      });
  }
  return (
    <div className="graph" data-touch={touch}>
      <div
        className="canvas"
        ref={host}
        tabIndex={overview ? 0 : undefined}
        onKeyDown={(e) => {
          const c = cy.current;
          if (!overview || !c) return;
          if (e.key === "+" || e.key === "=") zoom(1.25);
          else if (e.key === "-") zoom(0.8);
          else if (e.key === "Home") zoom(0);
          else if (e.key === "Escape") handler.current?.("");
          else if (
            ["ArrowLeft", "ArrowRight", "ArrowDown", "ArrowUp"].includes(e.key)
          ) {
            const x =
                e.key === "ArrowLeft" ? -28 : e.key === "ArrowRight" ? 28 : 0,
              y = e.key === "ArrowUp" ? -28 : e.key === "ArrowDown" ? 28 : 0;
            if (e.shiftKey && selected) {
              const n = c.getElementById(selected);
              const p = n.renderedPosition();
              n.renderedPosition({ x: p.x + x, y: p.y + y });
            } else c.panBy({ x, y });
          } else return;
          e.preventDefault();
        }}
        role="img"
        aria-label={
          network
            ? "AI infrastructure relationships"
            : overview
              ? "Register dependency network. Arrow keys pan. Plus and minus zoom. Home fits. Shift with arrows moves the selected node. Use the node selector or View as table to select."
              : "Register dependency network"
        }
      />
      {overlayLabels && (
        <div className="nodeLabels" aria-hidden="true" ref={labels} />
      )}
      <canvas ref={overlay} className="ripple" aria-hidden="true" />
      {error && <span role="alert">{error}</span>}
      {!ready && <span role="status">Drawing graph…</span>}
      <div className="controls">
        <button
          className="gesture"
          aria-label={touch ? "Resume page scrolling" : "Enable graph gestures"}
          aria-pressed={touch}
          title={touch ? "Resume page scrolling" : "Enable graph gestures"}
          onClick={() => gestures(!touch)}
        >
          <Hand />
          {touch && !overview ? "Done" : ""}
        </button>
        {selected && !result && !recovery && (
          <button
            title="Focus neighborhood"
            aria-label="Focus neighborhood"
            aria-pressed={focused}
            onClick={() => focus(!focused)}
          >
            <Focus />
          </button>
        )}
        <button
          aria-label="Fullscreen"
          title="Fullscreen"
          onClick={async () => {
            try {
              if (document.fullscreenElement) await document.exitFullscreen();
              else
                await (
                  overview
                    ? host.current!.closest(".overview")!
                    : host.current!.parentElement!
                ).requestFullscreen();
            } catch {
              warn("Fullscreen unavailable. Use Fit graph.");
            }
          }}
        >
          <Expand />
        </button>
        {[
          [Plus, "Zoom in", 1.25],
          [Minus, "Zoom out", 0.8],
          [Maximize, "Fit graph", 0],
        ].map(([Icon, label, by]) => {
          const I = Icon as typeof Plus;
          return (
            <button
              key={String(label)}
              title={overview && by === 0 ? "Fit to screen" : String(label)}
              aria-label={String(label)}
              onClick={() => zoom(Number(by))}
            >
              <I size={17} />
              {overview && by === 0 && (
                <span className="fitText">Fit graph</span>
              )}
            </button>
          );
        })}
      </div>
      {!overview && (tip || selected) && (
        <span className="tip">
          {tip || (graph ? nameOf(graph, selected!) : clean(selected!))}
        </span>
      )}
    </div>
  );
}
