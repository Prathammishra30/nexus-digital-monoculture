import { useEffect, useState, useMemo } from "react";
import { ArrowRight, ShieldCheck, Workflow, Play } from "lucide-react";
import {
  clean,
  message,
  type Run,
  type Workspace,
  type Experiment,
  type Mirror,
  type Card,
  type Benchmark,
  type Pairs,
  type Span,
  type Clause,
} from "../services/api";
import { Title, Tag, Empty, EvidenceList, GraphView, type Go } from "./Visual";

export function Resource<T>({
  load,
  children,
}: {
  load: (signal: AbortSignal) => Promise<T>;
  children: (data: T) => React.ReactNode;
}) {
  const [data, put] = useState<T>(),
    [err, error] = useState(""),
    [retry, again] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    load(c.signal)
      .then((d) => {
        if (!c.signal.aborted) put(d);
      })
      .catch((e) => {
        if (!c.signal.aborted) error(message(e));
      });
    return () => c.abort();
  }, [retry]);
  if (err)
    return (
      <section role="alert">
        {err}{" "}
        <button
          onClick={() => {
            error("");
            again(retry + 1);
          }}
        >
          Retry
        </button>
      </section>
    );
  return data ? <>{children(data)}</> : <p role="status">Loading records…</p>;
}
export function Timeline({ events }: { events: Span[] }) {
  return (
    <section>
      <div className="panelHead">
        <h2>
          <Workflow />
          Execution timeline
        </h2>
        <Tag>Completed replay</Tag>
      </div>
      <div className="scroller">
        {!events.length && <Empty>No recorded spans.</Empty>}
        {events.map((e) => (
          <details key={e.span_id} className={e.parent_span_id ? "nested" : ""}>
            <summary>
              <span>
                {clean(e.tool || e.operation || e.provider || e.agent)}
              </span>
              <span className={e.outcome === "ok" ? "green" : "orange"}>
                {e.verification || e.outcome} · {e.latency_ms.toFixed(2)} ms
              </span>
            </summary>
            <code>{e.span_id}</code>
            <p>
              {e.agent} {e.decision} {e.error}{" "}
              {e.authorized === undefined
                ? ""
                : e.authorized
                  ? "Authorized"
                  : "Denied"}
            </p>
            {e.evidence_ids?.map((id) => (
              <code key={id}>{id}</code>
            ))}
          </details>
        ))}
      </div>
    </section>
  );
}
export const outageQ =
  "What happens if Shared TSP C becomes unavailable for 12 hours?";
export function Cases({
  w,
  r,
  ask,
  busy,
  go,
  aegis,
}: {
  w: Workspace;
  r?: Run;
  ask: (q: string) => void;
  busy: boolean;
  go: Go;
  aegis: boolean;
}) {
  const questions = [
    "Which single vendor creates the largest exposure?",
    outageQ,
    "What happens to NEXUS if Gemini becomes unavailable?",
    "Find consequential combinations of dependency failures.",
    "Which RBI clauses are relevant?",
  ];
  const [q, set] = useState(questions[0]);
  const refs = r?.claims.flatMap((c) => c.evidence_ids) || [];
  return (
    <>
      <Title
        text={aegis ? "Aegis verification" : "Cortex investigations"}
        info={
          aegis
            ? "Check individual claims against their snapshot evidence."
            : "Investigate a bounded question using the active dependency graph."
        }
      >
        {r && (
          <button onClick={() => go(aegis ? "Cortex" : "Aegis")}>
            <ShieldCheck />
            {aegis ? "View investigation" : "Inspect evidence"}
          </button>
        )}
      </Title>
      {!aegis ? (
        <section>
          <form
            className="tools"
            onSubmit={(e) => {
              e.preventDefault();
              ask(q);
            }}
          >
            <input
              className="question"
              aria-label="Investigation question"
              required
              maxLength={512}
              value={q}
              onChange={(e) => set(e.target.value)}
            />
            <button className="primary" disabled={busy || !q.trim()}>
              Investigate <ArrowRight />
            </button>
          </form>
          <div className="chips">
            {questions.map((x, i) => (
              <button key={x} title={x} onClick={() => set(x)}>
                {
                  [
                    "Largest exposure",
                    "Shared TSP outage",
                    "Provider resilience",
                    "Failure pairs",
                    "RBI references",
                  ][i]
                }
              </button>
            ))}
          </div>
        </section>
      ) : null}
      {!r ? (
        <section>
          <Empty>No investigation recorded for this session.</Empty>
          {aegis && (
            <button onClick={() => go("Cortex")}>Start in Cortex</button>
          )}
        </section>
      ) : (
        <div className="split equal">
          <div className="stack">
            <section>
              <div className="chips">
                <Tag tone="purple">{clean(r.mode)}</Tag>
                <Tag>{clean(r.status)}</Tag>
              </div>
              <h3>Recorded result</h3>
              <h2>{r.summary || "Investigation result"}</h2>
              <p>
                {r.tool_calls} tool calls · {r.duration_ms.toFixed(0)} ms ·{" "}
                {r.telemetry} telemetry
              </p>
              <code>{r.investigation_id}</code>
              {r.limitations.map((t) => (
                <p key={t}>{t}</p>
              ))}
              {r.challenger.map((c) => (
                <p key={c.provider}>
                  {c.decision} · {c.provider} shares {c.shared_dependency}
                </p>
              ))}
              {r.rejected.map((x, i) => (
                <p className="red" key={i}>
                  Rejected {x.category} · {x.status}
                </p>
              ))}
              {r.findings.oracle && <PairsTable data={r.findings.oracle} />}
              {r.findings.concentration?.map((x) => (
                <p key={x.service_category}>
                  {x.service_category} · HHI {x.hhi ?? "Unavailable"}
                </p>
              ))}
              {r.findings.common && (
                <p>{r.findings.common.length} documented common-mode pairs</p>
              )}
              {r.regulatory.map((c) => (
                <Regulation key={c.reference} c={c} />
              ))}
            </section>
            <section>
              <h2>Claim ledger</h2>
              {!r.claims.length && (
                <Empty>Not verified · no validated numerical claims.</Empty>
              )}
              {r.claims.map((c) => (
                <details key={c.claim_id}>
                  <summary>
                    {clean(c.metric.replace(/_ids$/, ""))} · {c.value} {c.unit}{" "}
                    <Tag tone={c.status === "VERIFIED" ? "green" : "orange"}>
                      {c.status}
                    </Tag>
                  </summary>
                  <code>{c.subject}</code>
                  <EvidenceList
                    items={w.graph.evidence.filter((e) =>
                      c.evidence_ids.includes(e.evidence_id),
                    )}
                  />
                </details>
              ))}
              <p>
                Checks reflect {w.classification} evidence only. Indeterminate
                availability remains unresolved.
              </p>
            </section>
          </div>
          <div className="stack">
            {aegis && (
              <section>
                <h2>Evidence registry</h2>
                <EvidenceList
                  items={w.graph.evidence.filter((e) =>
                    refs.includes(e.evidence_id),
                  )}
                />
              </section>
            )}
            <Timeline events={r.events} />
          </div>
        </div>
      )}
    </>
  );
}
export function Regulation({ c }: { c: Clause }) {
  const official = /^https:\/\/www\.rbi\.org\.in\//.test(c.official_url);
  return (
    <details>
      <summary>{c.reference}</summary>
      <p>{c.requirement_summary}</p>
      <p>{c.applicability}</p>
      <p>{c.known_limitations}</p>
      <code>{c.evidence_id}</code>
      <p>
        {clean(c.verification_status)} · {c.verification_date}
      </p>
      {official && (
        <a href={c.official_url} target="_blank" rel="noreferrer">
          Official RBI source ↗
        </a>
      )}
    </details>
  );
}
export function PairsTable({ data }: { data: Pairs }) {
  return (
    <>
      <h3>{clean(data.strategy)}</h3>
      <p>
        {data.evaluated} of {data.universe} evaluated · {data.unexplored}{" "}
        unexplored ·{" "}
        {data.complete ? "Complete" : "Bounded search, optimum unknown"}
      </p>
      {data.results.map((r) => (
        <div className="item" key={r.pair.join()}>
          <code>{r.pair.join(" + ")}</code>
          <b>
            {r.impact} points · {r.indeterminate} indeterminate
          </b>
        </div>
      ))}
    </>
  );
}

export const faults = [
  "mirror_provider_failure",
  "mirror_verifier_failure",
  "mirror_telemetry_failure",
  "mirror_oracle_unavailable",
];
export function Reflection({
  w,
  exp,
  run,
  busy,
}: {
  w: Workspace;
  exp?: Experiment;
  run: (s: string) => void;
  busy: boolean;
}) {
  const [picked, select] = useState(exp?.experiment_id ?? faults[0]);
  const [node, choose] = useState("aegis");
  return (
    <>
      <Title
        text="Mirror"
        info="Inspect the dependencies of the intelligence system itself."
      />
      <section>
        <div className="row wrap">
          <div>
            <h2>Controlled experiment</h2>
            <p>Synthetic adapter faults only. No real provider is disrupted.</p>
          </div>
          <div className="tools">
            <select
              disabled={busy}
              aria-label="Experiment"
              value={picked}
              onChange={(e) => select(e.target.value)}
            >
              {faults.map((id) => (
                <option key={id} value={id}>
                  {clean(id.slice(7))}
                </option>
              ))}
            </select>
            <button
              className="primary"
              disabled={busy || w.dataset !== "register-v1"}
              onClick={() => run(picked)}
            >
              <Play />
              Run experiment
            </button>
          </div>
        </div>
        {w.dataset !== "register-v1" && (
          <p>Load the synthetic register first.</p>
        )}
      </section>
      {exp && <ExperimentView x={exp} />}
      <Resource
        key={exp?.fault.investigation_id}
        load={async (s) => {
          const read = <T,>(path: string) =>
            w.api.request<T>("/mirror/" + path, s);
          const [g, health, metrics] = await Promise.all([
            read<Mirror>("dependencies"),
            read<{ status: string; requests: number; fallbacks: number }>(
              "providers",
            ),
            read<{
              investigations: number;
              tool_calls: number;
              controlled_runs: number;
            }>("metrics"),
          ]);
          return {
            g,
            health,
            metrics,
            caps: await read<Record<string, string>>("capabilities"),
          };
        }}
      >
        {({ g, health, metrics, caps }) => (
          <div className="split">
            <section className="graphPanel">
              <div className="panelHead">
                <h2>Intelligence dependencies</h2>
                <Tag>Configuration & observations</Tag>
              </div>
              <MirrorGraph g={g} choose={choose} node={node} />
              <div className="foot">
                <small>
                  Violet · capability | Cyan · component | Dotted · alternative
                  | Dashed · other interaction
                </small>
              </div>
            </section>
            <div className="stack">
              <section>
                <h2>Gemini · {clean(health.status)}</h2>
                <p>
                  {health.requests} observed calls · {health.fallbacks}{" "}
                  fallbacks
                </p>
                <p>
                  {metrics.investigations} retained ordinary runs ·{" "}
                  {metrics.tool_calls} tools · {metrics.controlled_runs}{" "}
                  controlled trials
                </p>
                <details>
                  <summary>Modeled capabilities</summary>
                  {Object.entries(caps).map(([k, v]) => (
                    <p key={k}>
                      {k} · {v}
                    </p>
                  ))}
                </details>
              </section>
              <section>
                <select
                  aria-label="AI component"
                  value={node}
                  onChange={(e) => choose(e.target.value)}
                >
                  {g.nodes.map((n) => (
                    <option key={n.id} value={n.id}>
                      {clean(n.id)} · {n.status}
                    </option>
                  ))}
                </select>
                <div className="scroller">
                  {g.edges
                    .filter((e) => [e.source_id, e.target_id].includes(node))
                    .map((e, i) => (
                      <p key={i}>
                        {e.source_id} → {e.target_id}
                        <small>
                          {e.relation} · {e.classification}
                          <br />
                          {e.evidence_id}
                        </small>
                      </p>
                    ))}
                </div>
              </section>
            </div>
          </div>
        )}
      </Resource>
    </>
  );
}
function MirrorGraph({
  g,
  node,
  choose,
}: {
  g: Mirror;
  node: string;
  choose: (s: string) => void;
}) {
  const network = useMemo(
    () => ({
      nodes: g.nodes.map((x) => ({ ...x, label: x.id })),
      edges: g.edges.map((e, i) => ({
        source: e.source_id,
        target: e.target_id,
        id: "link" + i,
        kind: e.relation,
      })),
    }),
    [g],
  );
  return <GraphView network={network} selected={node} onSelect={choose} />;
}
function ExperimentView({ x }: { x: Experiment }) {
  const a = x.comparison;
  return (
    <section>
      <div className="row wrap">
        <h2>{clean(x.experiment_id)} · recorded trial</h2>
        <Tag tone={a.equal ? "green" : "orange"}>
          {a.equal === null
            ? "Verification incomplete"
            : a.equal
              ? "Verified values match"
              : "Values differ"}
        </Tag>
      </div>
      <div className="twocol">
        {[x.baseline, x.fault].map((r, i) => (
          <div key={r.investigation_id}>
            <h3>{i ? "Fault injected" : "Baseline"}</h3>
            <b>{r.findings.oracle?.strategy || r.mode}</b>
            <p>
              {r.status || "Controlled ranking"} · Telemetry {r.telemetry}
            </p>
            {r.findings.oracle ? (
              <PairsTable data={r.findings.oracle} />
            ) : (
              r.claims.map((c) => (
                <div className="row line" key={c.claim_id}>
                  {clean(c.metric.replace(/_ids$/, ""))}
                  <b>{c.value}</b>
                </div>
              ))
            )}
            {!r.claims.length && <Tag tone="red">Not verified</Tag>}
          </div>
        ))}
      </div>
      <p>
        Fallback {a.fallback ? "activated" : "not activated"}.{" "}
        {a.impacted?.map((k) => k + " · " + a.modeled_after[k]).join(", ")}
      </p>
      {a.preserved && (
        <p>
          Modeled as preserved · {a.preserved.join(", ")}. Language equivalence
          is unproven.
        </p>
      )}
      <details>
        <summary>Fault execution spans</summary>
        <Timeline events={x.fault.events} />
      </details>
    </section>
  );
}
export function Oracle({
  w,
  run,
  busy,
  pairs,
}: {
  w: Workspace;
  run: () => void;
  busy: boolean;
  pairs?: Pairs;
}) {
  const [split, change] = useState("test");
  return (
    <>
      <Title
        text="Oracle research lab"
        info="Recorded synthetic evaluation · candidate priority is not outage probability."
      >
        <button className="primary" disabled={busy} onClick={run}>
          Investigate failure pairs
        </button>
      </Title>
      <Resource
        load={(s) =>
          Promise.all([
            w.api.request<Card>("/oracle/model-card", s),
            w.api.request<Benchmark>("/oracle/benchmarks", s),
            w.api.request<{ neural_enabled: boolean; default: string }>(
              "/oracle/status",
              s,
            ),
          ])
        }
      >
        {([card, bench, status]) => {
          const model = card.runs?.find((m) => m.name === card.selected);
          if (
            !model?.history?.length ||
            !bench.splits?.[split]?.summary ||
            !card.dataset
          )
            return (
              <section role="alert">
                Research records incomplete. Neural ranking remains disabled.
              </section>
            );
          const max = Math.max(
            ...model.history.flatMap((r) => [r.train, r.validation]),
          );
          return (
            <>
              <section>
                <Tag tone="orange">
                  {card.status} · {bench.eligible ? "Review required" : "NO-GO"}
                </Tag>
                <h2>
                  {!card.eligible && "Not approved for default neural ranking"}
                </h2>
                <p>
                  {clean(status.default)} · Neural runtime{" "}
                  {status.neural_enabled ? "enabled" : "disabled"}. Recorded
                  checkpoint{" "}
                  {card.checkpoint_present
                    ? "present, not loaded"
                    : "unavailable"}
                  . Deterministic pruning was chosen for its higher Recall@4 on
                  both complete evaluation splits.
                </p>
              </section>
              {pairs && (
                <section>
                  <h2>Exact outcomes</h2>
                  <PairsTable data={pairs} />
                </section>
              )}
              <div className="split equal">
                <section>
                  <div className="row">
                    <h2>Recall@4</h2>
                    <select
                      aria-label="Benchmark split"
                      value={split}
                      onChange={(e) => change(e.target.value)}
                    >
                      {Object.keys(bench.splits).map((s) => (
                        <option key={s}>{s}</option>
                      ))}
                    </select>
                  </div>
                  <p>Mean across graphs · four exact simulations per method</p>
                  {Object.entries(bench.splits[split].summary)
                    .sort((a, b) => b[1].recall.mean - a[1].recall.mean)
                    .map(([k, v]) => (
                      <div key={k} className="bench">
                        <div className="row">
                          {k}
                          <small>{v.total_ms.mean.toFixed(2)} ms</small>
                          <b>{(100 * v.recall.mean).toFixed(1)}%</b>
                        </div>
                        <div className="meter">
                          <i
                            style={{
                              width: 100 * v.recall.mean + "%",
                              background: k === "gfsrt" ? "var(--purple)" : "",
                            }}
                          />
                        </div>
                      </div>
                    ))}
                </section>
                <section>
                  <h2>
                    {model.name} · {model.parameters.toLocaleString("en-US")}{" "}
                    parameters
                  </h2>
                  <p>{card.architecture}</p>
                  <p>
                    {card.dataset.graphs} graphs ·{" "}
                    {card.dataset.pairs.toLocaleString("en-US")} exact pairs
                  </p>
                  <p>
                    Whole-graph splits ·{" "}
                    {Object.entries(card.config.splits)
                      .map(([k, v]) => k + " " + v)
                      .join(" / ")}
                  </p>
                  <p>
                    Batch {card.config.batch} · learning rate {card.config.lr} ·
                    seeds {card.config.seeds.join(", ")}
                  </p>
                  <details>
                    <summary>Checkpoint identifiers</summary>
                    {card.runs.map((m) => (
                      <code key={m.name}>
                        {m.name} · {m.sha256}
                      </code>
                    ))}
                  </details>
                  <h3>Loss by epoch</h3>
                  <svg
                    className="chart"
                    viewBox="0 0 500 128"
                    role="img"
                    aria-label="Training and validation loss"
                  >
                    <title>Loss history</title>
                    {(["train", "validation"] as const).map((k) => (
                      <polyline
                        key={k}
                        stroke={k === "train" ? "#36d9ef" : "#a78bfa"}
                        strokeWidth="2"
                        fill="none"
                        points={model.history
                          .map((r, i) =>
                            [
                              (i * 496) / (model.history.length - 1) + 2,
                              125 - (120 * r[k]) / max,
                            ].join(","),
                          )
                          .join(" ")}
                      />
                    ))}
                  </svg>
                  <div className="row">
                    <span className="cyan">Training</span>
                    <span className="purple">Validation</span>
                    <small>Best epoch {model.best_epoch}</small>
                  </div>
                  <details>
                    <summary>Loss records</summary>
                    {model.history.map((r, i) => (
                      <code key={i}>
                        {i + 1} · {r.train.toFixed(5)} /{" "}
                        {r.validation.toFixed(5)}
                      </code>
                    ))}
                  </details>
                </section>
              </div>
            </>
          );
        }}
      </Resource>
    </>
  );
}
