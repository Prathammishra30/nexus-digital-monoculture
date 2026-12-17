import { useState } from "react";
import { Download, Upload } from "lucide-react";
import {
  nameOf,
  save,
  BASE,
  type Workspace,
  type Simulation,
  type Envelope,
  type Mitigation,
  type Report,
  type Pairs,
} from "../services/api";
import { Title, Tag, Empty, Impact, EvidenceList, type Go } from "./Visual";
import { Resource, Regulation, PairsTable } from "./Intelligence";

export function Risk({
  w,
  go,
  pairs,
}: {
  w: Workspace;
  go: Go;
  pairs?: Pairs;
}) {
  const [g, s] = [w.graph, w.summary];
  return (
    <>
      <Title
        text="Risk analysis"
        info="Direct primary service allocations and modeled single points of failure."
      >
        <button className="primary" onClick={() => go("Oracle")}>
          Explore failure pairs
        </button>
      </Title>
      <div className="split equal">
        <section>
          <h2>Concentration by service</h2>
          <p>
            HHI = sum of squared percentage shares, on a 0–10,000 scale.
            Denominator is verified primary service instances, not transaction
            volume.
          </p>
          {w.hhi.map((h) => (
            <details key={h.service_category}>
              <summary>
                {h.service_category} · {h.denominator} allocations{" "}
                <b>{h.hhi === null ? "Unknown" : h.hhi.toFixed(0)}</b>
              </summary>
              {h.allocations.map((a) => (
                <p key={a.vendor_id}>
                  {nameOf(g, a.vendor_id)} · {a.service_instance_count} /{" "}
                  {h.denominator} ({a.share_percent.toFixed(1)}%)
                </p>
              ))}
            </details>
          ))}
          <h3>Share of critical services by vendor</h3>
          <p>Criticality ≥ 4 · verified direct primaries only</p>
          {Object.entries(s.critical_allocations).map(([id, [n, d, p]]) => (
            <div className="line row" key={id}>
              {nameOf(g, id)}
              <b>
                {n}/{d} · {p === null ? "Unknown" : p.toFixed(1) + "%"}
              </b>
            </div>
          ))}
        </section>
        <section>
          <h2>Single points of failure</h2>
          <p>Institutions losing a critical service · expand for names</p>
          {!s.spofs.length && <Empty>No qualifying failures.</Empty>}
          {s.spofs.map((t) => (
            <details key={t.dependency_id}>
              <summary>
                {nameOf(g, t.dependency_id)}{" "}
                <b>{t.affected_institution_ids.length} institutions</b>
              </summary>
              <p>
                Application threshold · {t.threshold_institutions} institutions
              </p>
              <p>
                {t.affected_institution_ids
                  .map((id) => nameOf(g, id))
                  .join(", ")}
              </p>
            </details>
          ))}
          <h3>Common-mode dependencies</h3>
          {w.common.length ? (
            w.common.map((c, i) => (
              <p key={i}>{c.shared_upstream_dependency_id}</p>
            ))
          ) : (
            <p>
              No documented common-mode pair. Independence remains unproven.
            </p>
          )}
          {pairs ? (
            <PairsTable data={pairs} />
          ) : (
            <p>Run a bounded search in Oracle to review candidate pairs.</p>
          )}
        </section>
      </div>
    </>
  );
}
export function Sources({
  w,
  load,
  busy,
}: {
  w: Workspace;
  load: (f?: File) => void;
  busy: boolean;
}) {
  const [file, set] = useState<File>();
  const g = w.graph;
  return (
    <>
      <Title
        text="Data sources"
        info="Institution Vendor Register · use fictional data only."
      />
      <div className="notice orange">
        Do not upload confidential banking data. This demonstration uses
        temporary in-memory sessions.
      </div>
      <div className="split equal">
        <section>
          <Tag>Sample dataset</Tag>
          <h2>Synthetic co-operative banks</h2>
          <p>
            Load a fresh synthetic snapshot. Previous results will no longer
            appear in this workspace.
          </p>
          <div className="chips">
            <button disabled={busy} className="primary" onClick={() => load()}>
              Load synthetic sample
            </button>
            <a className="btn" href={BASE + "/register/sample.csv"} download>
              <Download />
              Sample CSV
            </a>
          </div>
        </section>
        <section>
          <h2>Upload a register</h2>
          {w.uploads ? (
            <>
              <p>
                CSV or JSON array · 80 rows maximum · 64 KiB. Use the sample
                headers. A valid upload starts a separate session.
              </p>
              <input
                aria-label="Register file"
                type="file"
                accept=".csv,.json"
                onChange={(e) => set(e.target.files?.[0])}
              />
              <button disabled={!file || busy} onClick={() => load(file)}>
                <Upload />
                Validate and load
              </button>
            </>
          ) : (
            <p>Uploads are disabled in public demo mode.</p>
          )}
        </section>
      </div>
      <section>
        <h2>Active dataset · {w.classification}</h2>
        <code>{g.snapshot_hash}</code>
        <h3>Register preview</h3>
        <div className="scroller">
          {g.nodes
            .filter((n) => n.entity_type === "service")
            .map((n) => (
              <div key={n.node_id} className="row line">
                <span>{nameOf(g, n.node_id)}</span>
                <span>
                  {g.edges
                    .filter((e) => e.source_id === n.node_id)
                    .map((e) => nameOf(g, e.target_id))
                    .join(", ")}
                </span>
                <small>{n.verification_status}</small>
              </div>
            ))}
        </div>
      </section>
    </>
  );
}
export function Reports({
  w,
  sim,
  m,
  go,
  download,
  busy,
}: {
  w: Workspace;
  sim?: Envelope<Simulation>;
  m?: Mitigation;
  go: Go;
  download: (fn: (s: AbortSignal) => Promise<void>) => void;
  busy: boolean;
}) {
  const [useBackup, choose] = useState(!sim && !!m);
  const result = useBackup ? m?.result : sim;
  const api = useBackup ? m?.api : w.api;
  const path =
    "/report?simulation_id=" + encodeURIComponent(result?.simulation_id || "");
  return (
    <>
      <Title
        text="Resilience reports"
        info="Scenario-specific findings and relevant regulatory considerations."
      />
      <div className="chips">
        <button disabled={!sim} onClick={() => choose(false)}>
          Register outage
        </button>
        <button disabled={!m} onClick={() => choose(true)}>
          Backup fixture
        </button>
      </div>
      {result && api ? (
        <Resource
          key={result.simulation_id}
          load={async (s) => {
            const r = await api.request<Report>(path, s);
            if (
              r.result.snapshot_hash !== result.snapshot_hash ||
              r.result.simulation_id !== result.simulation_id
            )
              throw Error("Report snapshot mismatch.");
            return r;
          }}
        >
          {(report) => {
            const f = report.result.findings;
            const pair = "comparisons" in f ? f.comparisons[0] : undefined;
            const before = "comparisons" in f ? f.comparisons[0].baseline : f;
            return (
              <>
                <section>
                  <div className="row wrap">
                    <Tag>
                      {report.result.classification} ·{" "}
                      {report.result.dataset_id}
                    </Tag>
                    <div className="chips">
                      {["html", "json"].map((format) => (
                        <button
                          disabled={busy}
                          key={format}
                          onClick={() =>
                            download(async (s) =>
                              save(
                                await api.request<Blob>(
                                  path + "&format=" + format,
                                  s,
                                  undefined,
                                  true,
                                ),
                                "nexus-report." + format,
                              ),
                            )
                          }
                        >
                          <Download />
                          Export {format.toUpperCase()}
                        </button>
                      ))}
                    </div>
                  </div>
                  <h2>Failure of {before.failed_dependency_ids.join(", ")}</h2>
                  <code>{result.snapshot_hash}</code>
                  <Impact data={before} />
                  {pair && (
                    <>
                      <h3>After hypothetical backup</h3>
                      <Impact data={pair.modified} />
                    </>
                  )}
                  <p>{before.limitations.join(" ")}</p>
                  <details>
                    <summary>Source evidence</summary>
                    {pair ? (
                      pair.baseline.evidence_ids.map((id) => (
                        <code key={id}>{id}</code>
                      ))
                    ) : (
                      <EvidenceList
                        items={w.graph.evidence.filter((e) =>
                          before.evidence_ids.includes(e.evidence_id),
                        )}
                      />
                    )}
                  </details>
                </section>
                <section>
                  <h2>Relevant regulatory considerations</h2>
                  <p>{report.regulatory.product_scope_disclaimer}</p>
                  {report.regulatory.clauses.map((c) => (
                    <Regulation c={c} key={c.reference} />
                  ))}
                </section>
              </>
            );
          }}
        </Resource>
      ) : (
        <section>
          <Empty>
            No simulation selected. Run a scenario to generate a report.
          </Empty>
          <button onClick={() => go("Kill Switch")}>Open Kill Switch</button>
        </section>
      )}
    </>
  );
}
