import { NodeDetails, NodeTable, NetworkKey, kind } from "./NetworkDetails";
import { Horizon } from "./NetworkArt";
import { Review, type ReviewState } from "./Review";
import { MagneticLabel } from "./Motion";
import dynamic from "next/dynamic";
import { useState, useEffect, useMemo } from "react";
import {
  GitFork,
  ArrowRight,
  MapPin,
  Server,
  Landmark,
  Layers,
  Box,
  TriangleAlert,
  ShieldCheck,
  ArrowUpRight,
  ChevronRight,
  Network,
  Play,
  RotateCcw,
  Pause,
  Search,
  Scan,
  Unplug,
  Info,
} from "lucide-react";

import {
  clean,
  nameOf,
  targets,
  type Workspace,
  type Simulation,
  type Graph,
  type Envelope,
  type Mitigation,
  type Evidence,
} from "../services/api";
export const GraphView = dynamic(() => import("./Graph"), {
  ssr: false,
  loading: () => (
    <div className="graph" role="status">
      Drawing network…
    </div>
  ),
});
export function Legend({ impact = false }: { impact?: boolean }) {
  return (
    <div className="legend">
      {(impact
        ? ["Affected", "Indeterminate"]
        : ["Bank", "Service", "Vendor", "Sub-vendor", "Region"]
      ).map((n, i) => (
        <span key={n}>
          <b
            style={{
              background: (impact
                ? ["#ff5268", "#f0b45c"]
                : ["#af98ff", "#579bff", "#36d9ef", "#f5b963", "#42d2a4"])[i],
            }}
          />
          {n}
        </span>
      ))}
    </div>
  );
}
export function Title({
  text,
  label,
  info,
  children,
}: {
  text: string;
  label?: string;
  info: string;
  children?: React.ReactNode;
}) {
  return (
    <header className={label ? "obsTitle" : undefined}>
      <div>
        {label && <div className="obsLabel">{label}</div>}
        <h1>{text}</h1>
        <p>{info}</p>
      </div>
      {children}
    </header>
  );
}
export function Tag({
  children,
  tone = "",
}: {
  children: React.ReactNode;
  tone?: string;
}) {
  return <span className={"tag " + tone}>{children}</span>;
}
export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="empty">{children}</p>;
}
export function EvidenceList({
  items,
  limit,
}: {
  items: Evidence[];
  limit?: number;
}) {
  const [all, showAll] = useState(false);
  return (
    <div className="scroller">
      {!items.length && <Empty>No matching evidence on this snapshot.</Empty>}
      {items.slice(0, all ? undefined : limit).map((i) => (
        <details key={i.evidence_id}>
          <summary>{i.description}</summary>
          <code>{i.evidence_id}</code>
          <p>
            {i.source_type} · {i.verification_status} · {i.source_path}
          </p>
        </details>
      ))}
      {limit && items.length > limit && (
        <button onClick={() => showAll(!all)} aria-expanded={all}>
          {all ? "Show fewer records" : "Show all " + items.length + " records"}
        </button>
      )}
    </div>
  );
}
export type Go = (page: string) => void;
export function Overview({
  simulate,
  guided,
  w,
  go,
  pick,
  last,
  review,
  saveReview,
}: {
  simulate: (id: string) => void;
  guided?: boolean;
  review?: ReviewState;
  saveReview: (x: ReviewState) => void;
  w: Workspace;
  go: Go;
  pick: (id: string) => void;
  last?: string;
}) {
  const { graph: g, summary: s } = w;
  const verified = g.edges.filter(
    (e) => e.verification_status === "VERIFIED",
  ).length;
  const total = Object.keys(s.institutions).length;
  const critical = Object.values(s.institutions).reduce(
    (a, b) => a + b.critical_service_instances,
    0,
  );
  const largest = Object.values(s.critical_allocations)
    .filter(([, , p]) => p !== null)
    .sort((a, b) => (b[2] ?? 0) - (a[2] ?? 0))[0];
  const stats = [
    {
      title: "Institutions",
      value: total,
      icon: Landmark,
      tone: "cyan",
      sub:
        w.dataset === "register-v1"
          ? "Co-operative banks"
          : "Uploaded register",
    },
    {
      title: "Service instances",
      value: s.service_count,
      icon: Layers,
      tone: "blue",
      sub: critical + " critical services",
    },
    {
      title: "Vendors",
      value: g.nodes.filter(
        (n) => n.entity_type === "vendor" || n.entity_type === "sub_vendor",
      ).length,
      icon: Box,
      tone: "purple",
      sub: largest
        ? "Largest direct share · " +
          largest[0] +
          "/" +
          largest[1] +
          " critical"
        : "Direct share unavailable",
    },
    {
      title: "Single points of failure",
      value: s.spofs.length,
      icon: TriangleAlert,
      tone: "orange",
      sub: s.spofs.length
        ? "Affecting ≥ " + s.spofs[0].threshold_institutions + " institutions"
        : "None identified",
    },
  ];
  const top = [...s.spofs]
    .sort(
      (a, b) =>
        b.affected_institution_ids.length - a.affected_institution_ids.length,
    )
    .slice(0, 5);
  const [selected, inspect] = useState("");
  const [pulse, replay] = useState(0);
  const [query, search] = useState(""),
    [type, filter] = useState(""),
    [table, showTable] = useState(false),
    [hover, preview] = useState(""),
    [trail, trace] = useState<string[]>([]),
    [reset, rebuild] = useState(0);
  const matches = useMemo(
    () =>
      g.nodes.filter(
        (n) =>
          (!type || n.entity_type === type) &&
          nameOf(g, n.node_id)
            .toLowerCase()
            .includes(query.trim().toLowerCase()),
      ),
    [g, type, query],
  );
  const visible = useMemo(() => matches.map((n) => n.node_id), [matches]);
  const active = hover || selected;
  function clear() {
    preview("");
    trace([]);
    inspect("");
  }
  function resetView() {
    clear();
    search("");
    filter("");
    rebuild((i) => i + 1);
  }
  function showPath() {
    if (!path) return;
    resetView();
    showTable(false);
    activate(path.target_id);
    trace([bank, path.source_id, path.target_id]);
    requestAnimationFrame(() => {
      const section = document.getElementById("overview-network");
      section?.focus({ preventScroll: true });
      section?.scrollIntoView({ block: "start", behavior: "instant" });
    });
  }
  const banks = g.nodes.filter((n) => n.entity_type === "institution");
  const [bank, chooseBank] = useState(banks[0]?.node_id || "");
  const [route, chooseRoute] = useState("");
  function routesFor(bankId: string) {
    return g.edges
      .filter(
        (e) =>
          e.source_id === bankId && e.relationship_type === "OFFERS_SERVICE",
      )
      .flatMap((service) =>
        g.edges.filter(
          (edge) =>
            edge.source_id === service.target_id &&
            g.nodes.some(
              (n) => n.node_id === edge.target_id && n.entity_type === "vendor",
            ),
        ),
      );
  }
  const paths = routesFor(bank);
  const path =
    paths.find((e) => e.edge_id === route) ||
    paths.find((e) => e.target_id === w.target) ||
    paths[0];
  const lead = s.spofs.find((item) => item.dependency_id === path?.target_id);
  function activate(id: string) {
    clear();
    if (!id) return;
    if (!visible.includes(id)) {
      search("");
      filter("");
    }
    inspect(id);
    pick(id);
    replay((i) => i + 1);
  }
  return (
    <>
      <div className="mission">
        <div className="missionSky" aria-hidden="true">
          <Horizon />
        </div>
        <div className="obsLabel">Overview</div>
        {guided && top.length ? (
          <>
            <h1>
              {nameOf(g, top[0].dependency_id)} ·{" "}
              {top[0].affected_institution_ids.length} of {total} banks
            </h1>
            <p>
              Largest modeled critical exposure. Next we’ll trace a different
              shared dependency, {nameOf(g, w.target)}, and test its failure.
            </p>
          </>
        ) : (
          <>
            <h1>Which single vendor can switch off your bank?</h1>
            <p>
              {path
                ? "Choose a bank and service to trace their shared dependencies."
                : "No direct vendor recorded for this bank."}
            </p>
            <header className="lead">
              <div className="exposure" aria-live="polite">
                <div className="eyeline">
                  <TriangleAlert />{" "}
                  {path
                    ? "If " + nameOf(g, path.target_id) + " fails"
                    : "No vendor selected"}
                </div>
                {lead ? (
                  <>
                    <div>
                      <strong>{lead.affected_institution_ids.length}</strong> of{" "}
                      {total} banks
                    </div>
                    <p>lose a critical service</p>
                  </>
                ) : (
                  <p>No shared outage above threshold. Trace to investigate.</p>
                )}
              </div>
              <div className="bankRoute">
                <label>
                  Choose bank
                  <select
                    data-bank=""
                    value={bank}
                    onChange={(e) => {
                      const nextBank = e.target.value;
                      const options = routesFor(nextBank);
                      const chosen =
                        options.find((x) => x.target_id === w.target) ||
                        options[0];
                      if (chosen) pick(chosen.target_id);
                      clear();
                      chooseBank(nextBank);
                      chooseRoute("");
                    }}
                  >
                    {banks.map((n) => (
                      <option key={n.node_id} value={n.node_id}>
                        {nameOf(g, n.node_id)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Service → vendor
                  <select
                    data-service=""
                    value={path?.edge_id || ""}
                    onChange={(e) => {
                      const route = paths.find(
                        (x) => x.edge_id === e.target.value,
                      );
                      if (route) pick(route.target_id);
                      clear();
                      chooseRoute(e.target.value);
                    }}
                  >
                    {paths.map((e) => (
                      <option key={e.edge_id} value={e.edge_id}>
                        {g.nodes.find((n) => n.node_id === e.source_id)?.label}{" "}
                        → {nameOf(g, e.target_id)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <button className="primary" disabled={!path} onClick={showPath}>
                <MagneticLabel>
                  <Unplug />
                  Trace dependency
                </MagneticLabel>
              </button>
            </header>
          </>
        )}
      </div>
      <div className="stats" role="group" aria-label="Register totals">
        {stats.map(({ title, value, icon: Icon, tone, sub }) => (
          <section key={title}>
            <div className={"icon " + tone}>
              <Icon />
            </div>
            <div>
              <span>{title}</span>
              <strong>{value}</strong>
              <small>{sub}</small>
            </div>
          </section>
        ))}
      </div>
      <div className="overview">
        <section
          className="graphPanel"
          id="overview-network"
          aria-label="Dependency network"
          tabIndex={-1}
        >
          <div className="panelHead">
            <h2>
              <Network />
              Dependency network
            </h2>
            <button
              className="link"
              onClick={() => {
                showTable(!table);
                requestAnimationFrame(() => {
                  const section = document.getElementById("overview-network");
                  section?.scrollIntoView({
                    block: "start",
                    behavior: "instant",
                  });
                  const grid = section?.querySelector(".netTable");
                  const row = grid?.querySelector('[data-current="true"]');
                  if (grid && row)
                    grid.scrollTop +=
                      row.getBoundingClientRect().top -
                      grid.getBoundingClientRect().top -
                      (grid.querySelector("thead")?.getBoundingClientRect()
                        .height ?? 0);
                });
              }}
            >
              {table ? "View as graph" : "View as table"}
            </button>
            <button className="link" onClick={() => go("Synapse")}>
              Explore graph
              <ArrowUpRight />
            </button>
          </div>
          <div className="netTools">
            <input
              type="search"
              aria-label="Search network"
              placeholder="Search network…"
              value={query}
              onChange={(e) => {
                clear();
                search(e.target.value);
              }}
            />
            <select
              aria-label="Filter node type"
              value={type}
              onChange={(e) => {
                clear();
                filter(e.target.value);
              }}
            >
              <option value="">All types</option>
              {[...new Set(g.nodes.map((n) => n.entity_type))].map((t) => (
                <option key={t} value={t}>
                  {kind(t)}
                </option>
              ))}
            </select>
            <select
              aria-label="Inspect network node"
              value={selected}
              onChange={(e) => activate(e.target.value)}
            >
              <option value="">{matches.length} nodes</option>
              {matches.map((n) => (
                <option key={n.node_id} value={n.node_id}>
                  {nameOf(g, n.node_id)}
                </option>
              ))}
            </select>
            <button onClick={resetView}>
              <RotateCcw />
              Reset
            </button>
          </div>
          {trail.length > 0 && (
            <p className="tracePath" role="status">
              {trail
                .map((id) => {
                  const node = g.nodes.find((n) => n.node_id === id);
                  return node?.entity_type === "service"
                    ? node.label
                    : nameOf(g, id);
                })
                .join(" → ")}
            </p>
          )}
          {!matches.length ? (
            <p className="empty" role="status">
              No matching nodes. Try a different name or reset the filters.
            </p>
          ) : table ? (
            <NodeTable
              w={w}
              nodes={matches}
              choose={activate}
              selected={selected}
            />
          ) : (
            <GraphView
              key={reset}
              graph={g}
              selected={selected}
              replay={pulse}
              onSelect={activate}
              explorer={{ visible, trail, hover, preview }}
            />
          )}
          {selected && (
            <button
              className="jumpNode"
              onClick={() => document.getElementById("node-details")?.focus()}
            >
              Inspect {nameOf(g, selected)} →
            </button>
          )}
          <NetworkKey graph={g} />
          <small className="netHint">
            {g.nodes.length} nodes · {g.edges.length} links · Drag to move ·
            Scroll to zoom · Arrow keys to pan
          </small>
        </section>
        <div className="rail">
          {active && (
            <NodeDetails
              id={active}
              w={w}
              trace={active === selected ? trail : []}
              choose={activate}
              simulate={simulate}
              configure={(id) => {
                pick(id);
                go("Kill Switch");
              }}
            />
          )}
          <section className="grow">
            <div className="panelHead">
              <h2>Top dependencies</h2>
              <button className="link" onClick={() => go("Risk Analysis")}>
                View all
                <ChevronRight />
              </button>
            </div>
            <Review
              initial={top.map((r) => r.dependency_id)}
              graph={g}
              review={review}
              save={saveReview}
              select={activate}
            >
              <p>Institutions losing critical services if a dependency fails</p>
              {top.length ? (
                top.map((r, i) => (
                  <button
                    key={r.dependency_id}
                    className="rank"
                    onPointerMove={(e) => {
                      if (
                        e.pointerType !== "mouse" ||
                        matchMedia("(prefers-reduced-motion:reduce)").matches
                      )
                        return;
                      const b = e.currentTarget.getBoundingClientRect();
                      e.currentTarget.style.setProperty(
                        "--spot",
                        e.clientX - b.left + "px " + (e.clientY - b.top) + "px",
                      );
                    }}
                    aria-pressed={selected === r.dependency_id}
                    onClick={() => {
                      activate(r.dependency_id);
                      if (matchMedia("(max-width:950px)").matches)
                        document
                          .querySelector(".graphPanel")
                          ?.scrollIntoView({ block: "center" });
                    }}
                  >
                    <span className="mono">0{i + 1}</span>
                    <div>
                      <div className="row">
                        <b>{nameOf(g, r.dependency_id)}</b>
                        <span>
                          {r.affected_institution_ids.length}{" "}
                          <small>/ {total}</small>
                        </span>
                      </div>
                      <div className="meter">
                        <i
                          style={{
                            width:
                              (r.affected_institution_ids.length / total) *
                                100 +
                              "%",
                          }}
                        />
                      </div>
                    </div>
                    <ChevronRight />
                  </button>
                ))
              ) : (
                <Empty>No qualifying dependencies.</Empty>
              )}
            </Review>
          </section>
          <section className="evidence">
            <h2>
              <ShieldCheck />
              Evidence coverage
            </h2>
            <div className="row">
              <b>
                {verified} / {g.edges.length} links verified
              </b>
              <Tag tone="orange">{g.edges.length - verified} unresolved</Tag>
            </div>
            <div className="meter">
              <i
                style={{
                  width: (100 * verified) / Math.max(1, g.edges.length) + "%",
                }}
              />
            </div>
            <p>
              Within the active model. Unknown links can leave availability
              indeterminate.
            </p>
          </section>
        </div>
      </div>
      <button className="strip" onClick={() => go("Cortex")}>
        <Scan />
        Cortex investigation{" "}
        <small>{last ? clean(last) : "No investigation in this session"}</small>
        <ArrowUpRight />
      </button>
    </>
  );
}
export function Inspector({
  g,
  id,
  pick,
}: {
  g: Graph;
  id: string;
  pick: (id: string) => void;
}) {
  const node = g.nodes.find((n) => n.node_id === id);
  if (!node) return <Empty>Select a node to inspect it.</Empty>;
  const edges = g.edges.filter((e) => e.source_id === id || e.target_id === id);
  const ids = new Set([
    ...node.evidence_ids,
    ...edges.flatMap((e) => e.evidence_ids),
  ]);
  return (
    <>
      <h2>{nameOf(g, id)}</h2>
      <details>
        <summary>Node identifier</summary>
        <code>{id}</code>
      </details>
      <p>
        {clean(node.entity_type)} · {node.provenance} ·{" "}
        {node.verification_status}
      </p>
      <details>
        <summary>Attributes</summary>
        {node.metadata.map((m) => (
          <p key={m.key}>
            {clean(m.key)} · {m.value_json}
          </p>
        ))}
      </details>
      <details>
        <summary>Evidence records</summary>
        <EvidenceList
          items={g.evidence.filter((e) => ids.has(e.evidence_id))}
        />
      </details>
      {["Upstream", "Downstream"].map((title, i) => (
        <div key={title}>
          <h3>{title}</h3>
          {!edges.some((e) => (i ? e.target_id : e.source_id) === id) && (
            <small>No recorded relationships</small>
          )}
          {edges
            .filter((e) => (i ? e.target_id : e.source_id) === id)
            .map((e) => {
              const target = i ? e.source_id : e.target_id;
              return (
                <button
                  key={e.edge_id}
                  className="item"
                  onClick={() => pick(target)}
                >
                  <div>
                    {nameOf(g, target)}
                    <small>
                      {clean(e.relationship_type)} ·{" "}
                      {e.semantics === "NOT_A_DEPENDENCY"
                        ? "ownership"
                        : clean(e.semantics)}{" "}
                      {e.alternative_group_id}{" "}
                      {e.alternative_group_id && e.readiness}
                    </small>
                  </div>
                  <ChevronRight />
                </button>
              );
            })}
        </div>
      ))}
    </>
  );
}
export function Synapse({
  g,
  id,
  pick,
  go,
}: {
  g: Graph;
  id: string;
  pick: (id: string) => void;
  go: Go;
}) {
  const [q, query] = useState(""),
    [filter, setFilter] = useState("");
  const [version, bump] = useState(0);
  const [expanded, expand] = useState(false);
  function choose(next: string) {
    query("");
    expand(false);
    setFilter("");
    pick(next);
  }
  const nodes = g.nodes.filter(
    (n) =>
      (!filter || n.entity_type === filter) &&
      nameOf(g, n.node_id).toLowerCase().includes(q.toLowerCase()),
  );
  return (
    <>
      <Title
        label="Synapse"
        text="Explore the dependency graph"
        info="Select a node to trace its connections."
      >
        <button
          className="primary"
          disabled={!targets(g).some((n) => n.node_id === id)}
          onClick={() => go("Kill Switch")}
        >
          Simulate selection
          <ArrowUpRight />
        </button>
      </Title>
      <div className="tools synapseTools">
        <label>
          <Search />
          <input
            name="search"
            autoComplete="off"
            placeholder="Search nodes…"
            aria-label="Search nodes"
            value={q}
            onChange={(e) => {
              query(e.target.value);
              expand(true);
            }}
          />
        </label>
        <button
          className="filterToggle"
          aria-controls="node-options"
          aria-expanded={expanded}
          onClick={() => expand(!expanded)}
        >
          {expanded ? "Hide filters" : filter ? "Filters (1)" : "Filters"}
        </button>
        <div id="node-options" data-expanded={expanded}>
          <select
            aria-label="Node type"
            value={filter}
            onChange={(e) => {
              setFilter(e.target.value);
              pick("");
              query("");
            }}
          >
            <option value="">All node types</option>
            {[...new Set(g.nodes.map((n) => n.entity_type))].map((t) => (
              <option key={t} value={t}>
                {clean(t)}
              </option>
            ))}
          </select>
          <select
            aria-label="Select graph node"
            value={nodes.some((n) => n.node_id === id) ? id : ""}
            onChange={(e) => choose(e.target.value)}
          >
            <option disabled value="">
              {nodes.length} matching nodes
            </option>
            {nodes.map((n) => (
              <option value={n.node_id} key={n.node_id}>
                {nameOf(g, n.node_id)}
              </option>
            ))}
          </select>
          <button
            onClick={() => {
              choose("");
              bump((n) => n + 1);
            }}
          >
            <RotateCcw /> Reset view
          </button>
          {!targets(g).some((n) => n.node_id === id) && (
            <small>Select a vendor or region to simulate.</small>
          )}
        </div>
      </div>
      <div className="split">
        <section className="graphPanel large">
          <div className="panelHead">
            <h2>
              <Network />
              Network
            </h2>
            <Legend />
          </div>
          <GraphView
            key={version}
            adaptiveLabels
            graph={g}
            selected={id}
            filter={filter}
            onSelect={(next) => {
              setFilter("");
              query("");
              pick(next);
            }}
          />
          <div className="foot">
            <small>
              Solid arrow · required | Dots · alternatives | Dashes · unknown |
              Violet line · ownership
            </small>
          </div>
        </section>
        <section className="inspector">
          <h3>Node inspector</h3>
          <Inspector g={g} id={id} pick={choose} />
        </section>
      </div>
      <details>
        <summary>Network relationships · text table</summary>
        <table>
          <caption>Register snapshot · {g.edges.length} relationships</caption>
          <thead>
            <tr>
              <th scope="col">From</th>
              <th scope="col">To</th>
              <th scope="col">Relationship</th>
            </tr>
          </thead>
          <tbody>
            {g.edges.map((e) => (
              <tr key={e.edge_id}>
                <td>{nameOf(g, e.source_id)}</td>
                <td>{nameOf(g, e.target_id)}</td>
                <td>
                  {clean(e.relationship_type)} · {clean(e.semantics)} ·{" "}
                  {e.verification_status}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}
export function Impact({ data }: { data: Simulation }) {
  const values = [
    ["Institutions affected", data.affected_institution_ids.length],
    ["Services down", data.unavailable_service_instance_ids.length],
    ["Critical services down", data.critical_service_instance_ids.length],
    ["Weighted impact", data.criticality_weighted_impact],
    ["Indeterminate", data.indeterminate_service_instance_ids.length],
  ];
  return (
    <div className="impact">
      {values.map(([k, v]) => (
        <div key={k}>
          <small>{k}</small>
          <strong>{v}</strong>
        </div>
      ))}
    </div>
  );
}
export function Kill({
  speed = 1,
  g,
  id,
  pick,
  run,
  result,
  go,
  busy,
  reset,
}: {
  g: Graph;
  id: string;
  pick: (s: string) => void;
  run: (h: number) => void;
  speed?: number;
  result?: Envelope<Simulation>;
  go: Go;
  busy: boolean;
  reset: () => void;
}) {
  const [replay, again] = useState(0);
  const [hours, setHours] = useState(result?.findings.duration_hours ?? 12),
    [step, setStep] = useState(0),
    [paused, pause] = useState(false);
  const r = result?.findings;
  const end = Math.max(
    1,
    ...(r?.dependency_paths.map((p) => p.edge_ids.length) || []),
  );
  useEffect(() => {
    pause(false);
    if (r) setHours(r.duration_hours);
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setStep(motion.matches ? end : 0);
    update();
    motion.addEventListener("change", update);
    return () => motion.removeEventListener("change", update);
  }, [result, end]);
  useEffect(() => {
    if (!r || paused || step >= end) return;
    const timer = setTimeout(() => setStep(step + 1), 770 / speed);
    return () => clearTimeout(timer);
  }, [r, paused, step, end, speed]);
  return (
    <>
      <Title
        label="Kill Switch"
        text="Simulate an outage"
        info="Choose a vendor or region to see which banks and services would be affected."
      />
      {r && <Impact data={r} />}
      <div className="tools outageTools">
        <label>
          Dependency
          <select
            disabled={busy}
            value={id}
            onChange={(e) => pick(e.target.value)}
          >
            {targets(g).map((n) => (
              <option key={n.node_id} value={n.node_id}>
                {n.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Duration (hours)
          <input
            type="number"
            name="duration"
            autoComplete="off"
            aria-invalid={!Number.isInteger(hours) || hours < 1 || hours > 8760}
            aria-describedby="duration-rule"
            min={1}
            max={8760}
            disabled={busy}
            value={hours || ""}
            onChange={(e) => {
              reset();
              setHours(Number(e.target.value));
            }}
          />
        </label>
        <small id="duration-rule">
          1–8,760 whole hours. Scenario context only, no recovery forecast.
        </small>
        <button
          className={r ? "" : "primary"}
          disabled={
            busy || !Number.isInteger(hours) || hours < 1 || hours > 8760 || !id
          }
          onClick={() => run(hours)}
        >
          <Unplug />
          Run simulation
        </button>
      </div>
      <div className="split">
        <section className="graphPanel large">
          <div className="panelHead">
            <h2>{r ? "Impact replay" : "Dependency preview"}</h2>
            {r && (
              <small role="status">
                Path depth {step} / {end} ·{" "}
                {step === end ? "Complete" : paused ? "Paused" : "Replaying"}
              </small>
            )}
            {!r && <Legend />}
            {r && (
              <div className="playback">
                <button disabled={step >= end} onClick={() => pause(!paused)}>
                  {paused ? <Play /> : <Pause />}
                  {paused ? "Resume" : "Pause"}
                </button>
                <button
                  onClick={() => {
                    again((k) => k + 1);
                    setStep(
                      window.matchMedia("(prefers-reduced-motion: reduce)")
                        .matches
                        ? end
                        : 0,
                    );
                    pause(false);
                  }}
                >
                  <RotateCcw />
                  Replay
                </button>
                <button onClick={reset}>Reset</button>
              </div>
            )}
          </div>
          <GraphView
            graph={g}
            adaptiveLabels
            selected={id}
            result={r}
            step={step}
            paused={paused}
            replay={replay}
            speed={speed}
            onSelect={
              r
                ? undefined
                : (n) => {
                    if (!busy && !r && targets(g).some((t) => t.node_id === n))
                      pick(n);
                  }
            }
          />
          <div className="foot">
            {r && <Legend impact />}
            <small>
              {r
                ? "Illustrative propagation · " +
                  r.duration_hours +
                  " h scenario · final counts shown throughout · affected banks may retain other services"
                : "Select a provider or region to preview its connections."}
            </small>
          </div>
        </section>
        <section className="inspector">
          {r ? (
            <>
              <Tag tone="red">Modeled outage</Tag>
              <h2>{nameOf(g, id)}</h2>
              <p>
                {r.affected_institution_ids.length} institutions lose service
                over this {r.duration_hours} h scenario. Weighted impact sums
                the criticality of unavailable services.
              </p>
              <details>
                <summary>Model limitations</summary>
                {r.limitations.join(" ")}
              </details>
              <p id="backup-context">
                The backup test uses a separate synthetic UPI example. Your
                register stays unchanged.
              </p>
              <button
                className="primary"
                aria-describedby="backup-context"
                onClick={() => go("Mitigation")}
              >
                Compare mitigation
                <ArrowUpRight />
              </button>
              {[
                ["Affected institutions", r.affected_institution_ids],
                ["Unavailable services", r.unavailable_service_instance_ids],
                ["Critical services", r.critical_service_instance_ids],
                [
                  "Indeterminate services",
                  r.indeterminate_service_instance_ids,
                ],
              ].map(([title, ids]) => (
                <details key={String(title)}>
                  <summary>
                    {String(title)} ({ids.length})
                  </summary>
                  {(ids as string[]).map((k) => (
                    <p key={k}>{nameOf(g, k)}</p>
                  ))}
                </details>
              ))}
              <details>
                <summary>Failure paths</summary>
                {r.dependency_paths.map((p, i) => (
                  <p key={i}>
                    {p.node_ids.map((k) => nameOf(g, k)).join(" → ")}
                  </p>
                ))}
              </details>
              <details>
                <summary>Source evidence</summary>
                <EvidenceList
                  items={g.evidence.filter((e) =>
                    r.evidence_ids.includes(e.evidence_id),
                  )}
                />
              </details>
              <button onClick={() => go("Reports")}>Open report</button>
            </>
          ) : (
            <>
              <h3>Target details</h3>
              <Inspector
                g={g}
                id={id}
                pick={(n) => {
                  if (busy) return;
                  if (targets(g).some((t) => t.node_id === n)) pick(n);
                  else {
                    pick(n);
                    go("Synapse");
                  }
                }}
              />
            </>
          )}
        </section>
      </div>
    </>
  );
}
export function Backup({
  m,
  run,
  busy,
  go,
}: {
  m?: Mitigation;
  run: () => void;
  busy: boolean;
  go: Go;
}) {
  const [inspected, inspect] = useState("");
  const pair = m?.result.findings.comparisons[0];
  const service = pair?.restored_service_ids.find(
    (id) =>
      id === "service:demo:upi" &&
      pair.baseline.unavailable_service_instance_ids.includes(id) &&
      !pair.modified.unavailable_service_instance_ids.includes(id),
  );
  const [pulse, repeat] = useState(0);
  const modified = useMemo(() => {
    if (
      !service ||
      !m ||
      !m.graph.nodes.some((n) => n.node_id === "vendor:independent")
    )
      return;
    const template = m.graph.edges.find(
      (e) => e.source_id === service && e.semantics === "ALTERNATIVE",
    );
    if (!template) return;
    // Projection of the fixed complete-v2 intervention. Never written to the evidence graph.
    return {
      ...m.graph,
      edges: [
        ...m.graph.edges,
        {
          ...template,
          edge_id: "proposal:independent",
          target_id: "vendor:independent",
          readiness: "READY",
          verification_status: "HYPOTHETICAL",
          evidence_ids: [],
        },
      ],
    };
  }, [service, m]);
  return (
    <>
      <Title
        label="Mitigation"
        text="Compare backup providers"
        info="Test whether a backup can keep UPI running when a shared region fails."
      >
        <button className="primary" disabled={busy} onClick={run}>
          <GitFork /> Test independent backup
        </button>
      </Title>
      <div className="notice fixtureNote">
        <Info />
        <div>
          <b>Separate synthetic UPI example · complete-v2</b>
          <span>
            This comparison does not change or predict outcomes for your
            register.
          </span>
          {pair && m && (
            <div className="impactChange">
              Weighted impact with a shared region vs. an independent provider
              <b>
                {pair.baseline.criticality_weighted_impact} &rarr;{" "}
                {pair.modified.criticality_weighted_impact}
              </b>
            </div>
          )}
        </div>
      </div>
      {pair && m ? (
        <>
          <div className="split equal backupResults">
            <section>
              <Tag tone="red">Correlated backup</Tag>
              <h2>Both providers share a region</h2>
              {[m.common.primary_path, m.common.backup_path].map((path) => (
                <p className="path" key={path.node_ids.join()}>
                  {path.node_ids.map((id, i) => (
                    <span key={id}>
                      {i === 0 ? <Server /> : <ArrowRight />}
                      {nameOf(m.graph, id)}
                    </span>
                  ))}
                </p>
              ))}
              <p>
                Both declared paths fail when{" "}
                {nameOf(m.graph, m.common.shared_upstream_dependency_id)} fails.
              </p>
            </section>
            <section>
              <Tag
                tone={
                  !pair.modified.indeterminate_service_instance_ids.length &&
                  pair.impact_reduction > 0
                    ? "green"
                    : "orange"
                }
              >
                {pair.modified.indeterminate_service_instance_ids.length
                  ? "Indeterminate"
                  : pair.impact_reduction > 0
                    ? "Verified improvement"
                    : "No verified improvement"}
              </Tag>
              <h2>Hypothetical independent provider</h2>
              <p>
                {pair.impact_reduction} points removed ·{" "}
                {pair.restored_service_ids.length}{" "}
                {pair.restored_service_ids.length === 1
                  ? "service"
                  : "services"}{" "}
                restored
              </p>
              <details>
                <summary>Calculation</summary>
                {pair.explanation}
              </details>
              <small>
                Assumes a ready alternative outside the failed region.
              </small>
              <p>
                Exact modeled comparison only. Operational failover remains
                untested.
              </p>
            </section>
          </div>
          <div className="split equal compare">
            <section className="graphPanel">
              <div className="panelHead">
                <h2>Before · common failure</h2>
              </div>
              <GraphView
                adaptiveLabels
                graph={m.graph}
                result={pair.baseline}
                selected={m.common.shared_upstream_dependency_id}
                step={Math.max(
                  1,
                  ...pair.baseline.dependency_paths.map(
                    (p) => p.edge_ids.length,
                  ),
                )}
              />
              <div className="foot">
                Red paths · unavailable under region failure
              </div>
            </section>
            {modified && (
              <section className="graphPanel">
                <div className="panelHead">
                  <h2>After · proposed alternative</h2>
                  <button onClick={() => repeat((i) => i + 1)}>
                    Replay recovery
                  </button>
                </div>
                <GraphView
                  adaptiveLabels
                  graph={modified}
                  selected={service}
                  recovery="vendor:independent"
                  replay={pulse}
                />
                <div className="foot">
                  Star · restored UPI via the proposed dotted route
                </div>
              </section>
            )}
          </div>
          <section>
            <h2>Before · shared region failure</h2>
            <Impact data={pair.baseline} />
            <h2>After · backup added</h2>
            <Impact data={pair.modified} />
            <button onClick={() => go("Reports")}>Report options</button>
          </section>
          <div className="split">
            <section className="graphPanel">
              <div className="panelHead">
                <h2>Original alternatives</h2>
                <Tag>complete-v2</Tag>
              </div>
              <GraphView
                adaptiveLabels
                graph={m.graph}
                selected={inspected}
                onSelect={inspect}
              />
              <div className="foot">
                Dotted links share an alternative group. Solid arrows are
                required. The proposed provider is unassigned in this snapshot.
              </div>
            </section>
            <section className="inspector">
              <select
                aria-label="Fixture node"
                value={
                  inspected ||
                  m.graph.nodes.find((n) => n.entity_type === "service")
                    ?.node_id
                }
                onChange={(e) => inspect(e.target.value)}
              >
                {m.graph.nodes.map((n) => (
                  <option key={n.node_id} value={n.node_id}>
                    {n.node_id}
                  </option>
                ))}
              </select>
              <Inspector
                g={m.graph}
                id={
                  inspected ||
                  m.graph.nodes.find((n) => n.entity_type === "service")
                    ?.node_id ||
                  ""
                }
                pick={inspect}
              />
            </section>
          </div>
        </>
      ) : (
        <section className="backupIntro">
          <div>
            <div className="obsLabel">Scenario setup</div>
            <h2>Two providers, one shared region</h2>
            <p>
              Both ready providers depend on the same region. Test a third
              provider hosted elsewhere and compare the modeled impact.
            </p>
          </div>
          <div
            className="backupMap"
            aria-label="Example hosting arrangements"
            role="group"
          >
            <span>
              <Server />
              Primary
            </span>
            <span>
              <Server />
              Backup
            </span>
            <span>
              <MapPin />
              Shared region
            </span>
            <span>
              <Server />
              Proposed
            </span>
            <span>
              <MapPin />
              Other region
            </span>
          </div>
        </section>
      )}
    </>
  );
}
