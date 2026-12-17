import dynamic from "next/dynamic";
import { useState, useEffect } from "react";
import {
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
  info,
  children,
}: {
  text: string;
  info: string;
  children?: React.ReactNode;
}) {
  return (
    <header>
      <div>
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
export function EvidenceList({ items }: { items: Evidence[] }) {
  return (
    <div className="scroller">
      {!items.length && <Empty>No matching evidence on this snapshot.</Empty>}
      {items.map((i) => (
        <details key={i.evidence_id}>
          <summary>{i.description}</summary>
          <code>{i.evidence_id}</code>
          <p>
            {i.source_type} · {i.verification_status} · {i.source_path}
          </p>
        </details>
      ))}
    </div>
  );
}
export type Go = (page: string) => void;
export function Overview({
  w,
  go,
  pick,
  last,
}: {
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
  return (
    <>
      <Title
        text="Systemic overview"
        info="Explore shared dependencies and concentration across your banking network."
      >
        <button className="primary" onClick={() => go("Kill Switch")}>
          <Unplug />
          Open Kill Switch
        </button>
      </Title>
      <div className="stats">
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
        <section className="graphPanel">
          <div className="panelHead">
            <h2>
              <Network />
              Dependency network
            </h2>
            <button className="link" onClick={() => go("Synapse")}>
              Explore graph
              <ArrowUpRight />
            </button>
          </div>
          <GraphView
            graph={g}
            onSelect={(id) => {
              pick(id);
              go("Synapse");
            }}
          />
          <div className="foot">
            <Legend />
            <small>
              {g.nodes.length} nodes · {g.edges.length} links
            </small>
          </div>
        </section>
        <div className="rail">
          <section className="grow">
            <div className="panelHead">
              <h2>Top dependencies</h2>
              <button className="link" onClick={() => go("Risk Analysis")}>
                View all
                <ChevronRight />
              </button>
            </div>
            <p>Institutions losing critical services if a dependency fails</p>
            {top.length ? (
              top.map((r, i) => (
                <button
                  key={r.dependency_id}
                  className="rank"
                  onClick={() => {
                    pick(r.dependency_id);
                    go("Kill Switch");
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
                            (r.affected_institution_ids.length / total) * 100 +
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
              <i style={{ width: (100 * verified) / g.edges.length + "%" }} />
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
      <code>{id}</code>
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
  const nodes = g.nodes.filter(
    (n) =>
      (!filter || n.entity_type === filter) &&
      nameOf(g, n.node_id).toLowerCase().includes(q.toLowerCase()),
  );
  return (
    <>
      <Title
        text="Synapse"
        info="Inspect modeled paths, relationship semantics and source records."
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
      <div className="tools">
        <label>
          <Search />
          <input
            placeholder="Search nodes"
            aria-label="Search nodes"
            value={q}
            onChange={(e) => query(e.target.value)}
          />
        </label>
        <select
          aria-label="Node type"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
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
          onChange={(e) => pick(e.target.value)}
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
      </div>
      <div className="split">
        <section className="graphPanel large">
          <div className="panelHead">
            <Legend />
          </div>
          <GraphView graph={g} selected={id} filter={filter} onSelect={pick} />
          <div className="foot">
            <small>
              Solid arrow · required | Dots · alternatives | Dashes · unknown |
              Violet line · ownership
            </small>
          </div>
        </section>
        <section className="inspector">
          <h3>Node inspector</h3>
          <Inspector g={g} id={id} pick={pick} />
        </section>
      </div>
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
  result?: Envelope<Simulation>;
  go: Go;
  busy: boolean;
  reset: () => void;
}) {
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
    setStep(
      window.matchMedia("(prefers-reduced-motion: reduce)").matches ? end : 0,
    );
  }, [result, end]);
  useEffect(() => {
    if (!r || paused || step >= end) return;
    const timer = setTimeout(() => setStep(step + 1), 650);
    return () => clearTimeout(timer);
  }, [r, paused, step, end]);
  return (
    <>
      <Title
        text="Kill Switch"
        info="Simulate a dependency failure without changing the live snapshot."
      />
      <div className="tools">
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
        <button
          className="danger"
          disabled={
            busy || !Number.isInteger(hours) || hours < 1 || hours > 8760 || !id
          }
          onClick={() => run(hours)}
        >
          <Unplug />
          Run simulation
        </button>
        {r && (
          <>
            <button disabled={step >= end} onClick={() => pause(!paused)}>
              {paused ? <Play /> : <Pause />}
              {paused ? "Resume" : "Pause"}
            </button>
            <button
              onClick={() => {
                setStep(
                  window.matchMedia("(prefers-reduced-motion: reduce)").matches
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
          </>
        )}
      </div>
      {r && <Impact data={r} />}
      <div className="split">
        <section className="graphPanel large">
          <div className="panelHead">
            <h2>{r ? "Impact replay" : "Dependency preview"}</h2>
            <Legend impact={!!r} />
          </div>
          <GraphView
            graph={g}
            selected={id}
            result={r}
            step={step}
            onSelect={(n) => {
              if (!busy && !r && targets(g).some((t) => t.node_id === n))
                pick(n);
            }}
          />
          <div className="foot">
            <small>
              {r
                ? "Illustrative propagation · " +
                  r.duration_hours +
                  " h scenario · final counts shown throughout · affected banks may retain other services"
                : "Select a provider or region. Duration supplies context, not a recovery forecast."}
            </small>
          </div>
        </section>
        <section className="inspector">
          {r ? (
            <>
              <Tag tone="red">Modeled outage</Tag>
              <h2>{nameOf(g, id)}</h2>
              <p>{r.limitations.join(" ")}</p>
              <button className="primary" onClick={() => go("Mitigation")}>
                Compare mitigation
                <ArrowUpRight />
              </button>
              {[
                ["Affected institutions", r.affected_institution_ids],
                ["Unavailable services", r.unavailable_service_instance_ids],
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
  return (
    <>
      <Title
        text="Mitigation comparison"
        info="Separate synthetic UPI fixture · complete-v2"
      >
        <button className="primary" disabled={busy} onClick={run}>
          Test independent backup
        </button>
      </Title>
      <div className="notice">
        <Info />
        This controlled comparison uses a separate snapshot. It does not change
        or predict outcomes for your register.
      </div>
      {pair && m ? (
        <>
          <div className="split equal">
            <section>
              <Tag tone="red">Correlated backup</Tag>
              <h2>Both providers share a region</h2>
              {[m.common.primary_path, m.common.backup_path].map((path) => (
                <p className="path" key={path.node_ids.join()}>
                  {path.node_ids.join(" → ")}
                </p>
              ))}
              <p>
                Both declared paths fail when{" "}
                {m.common.shared_upstream_dependency_id} fails.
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
              <p className="path">{pair.explanation}</p>
              <small>
                Assumes a ready alternative outside the failed region.
              </small>
              <p>
                Exact modeled comparison only. Operational failover remains
                untested.
              </p>
            </section>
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
        <section>
          <h2>Would a second provider keep UPI running?</h2>
          <p>
            Test two ready providers hosted in one region against a hypothetical
            third provider outside it.
          </p>
        </section>
      )}
    </>
  );
}
