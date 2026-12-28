import { VendorIndex } from "./VendorIndex";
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
  pick,
  w,
  go,
  pairs,
}: {
  pick: (id: string) => void;
  w: Workspace;
  go: Go;
  pairs?: Pairs;
}) {
  function inspect(id: string) {
    pick(id);
    go("Synapse");
  }
  const [g, s] = [w.graph, w.summary];
  const highest = w.hhi
    .filter((h) => h.hhi !== null)
    .sort((a, b) => Number(b.hhi) - Number(a.hhi))[0];
  return (
    <>
      <Title
        text="Risk analysis"
        info="Compare service concentration and identify providers that could interrupt critical services."
      >
        <button className="primary" onClick={() => go("Oracle")}>
          Explore failure pairs
        </button>
      </Title>
      <div className="split equal">
        <section>
          <h2>Concentration by service</h2>
          {highest && (
            <div className="riskLeader">
              <strong>
                {highest.hhi?.toLocaleString("en-US", {
                  maximumFractionDigits: 0,
                })}
              </strong>
              <div>
                Highest HHI
                <p>
                  {w.hhi
                    .filter((h) => h.hhi === highest.hhi)
                    .map((h) => h.service_category)
                    .join(" · ")}
                </p>
              </div>
            </div>
          )}
          <p>
            HHI measures how much a service relies on a few vendors. It adds the
            squared percentage shares of verified primary service instances on a
            scale of 0–10,000. A higher score means more concentration. Each
            instance counts equally, regardless of transaction volume.
          </p>
          {w.hhi.map((h) => (
            <details key={h.service_category}>
              <summary>
                {h.service_category} · {h.denominator} allocations{" "}
                <b>
                  {h.hhi === null
                    ? "Unknown"
                    : h.hhi.toLocaleString("en-US", {
                        maximumFractionDigits: 0,
                      })}
                </b>
                {h.hhi !== null && (
                  <span className="meter">
                    <i style={{ width: h.hhi / 100 + "%" }} />
                  </span>
                )}
              </summary>
              {h.hhi !== null && (
                <p>
                  {h.allocations
                    .map(
                      (a) =>
                        "(" +
                        a.service_instance_count +
                        "/" +
                        h.denominator +
                        " × 100)²",
                    )
                    .join(" + ")}{" "}
                  ≈ {h.hhi.toFixed(1)}
                </p>
              )}
              {h.allocations.map((a) => (
                <button
                  className="item"
                  onClick={() => inspect(a.vendor_id)}
                  key={a.vendor_id}
                >
                  {nameOf(g, a.vendor_id)} · {a.service_instance_count} /{" "}
                  {h.denominator} ({a.share_percent.toFixed(1)}%)
                </button>
              ))}
            </details>
          ))}
          <h3>Share of critical services by vendor</h3>
          <p>Criticality ≥ 4 · verified direct primaries only</p>
          {Object.entries(s.critical_allocations).map(([id, [n, d, p]]) => (
            <button className="item row" key={id} onClick={() => inspect(id)}>
              {nameOf(g, id)}
              <b>
                {n}/{d} · {p === null ? "Unknown" : p.toFixed(1) + "%"}
              </b>
            </button>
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
                <button
                  className="link"
                  onClick={() => inspect(t.dependency_id)}
                >
                  View in Synapse
                </button>{" "}
                · Threshold · {t.threshold_institutions} institutions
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
  trace,
  w,
  load,
  busy,
}: {
  w: Workspace;
  trace: (id: string) => void;
  load: (f?: File) => void;
  busy: boolean;
}) {
  const [file, set] = useState<File>();
  const g = w.graph;
  const [bank, setBank] = useState("");
  const [page, setPage] = useState(0);
  const perPage = 6;
  const serviceIds = new Set(
    g.edges
      .filter(
        (e) => e.source_id === bank && e.relationship_type === "OFFERS_SERVICE",
      )
      .map((e) => e.target_id),
  );
  const services = g.nodes.filter(
    (n) => n.entity_type === "service" && (!bank || serviceIds.has(n.node_id)),
  );
  const start = page * perPage;
  const end = Math.min(start + perPage, services.length);
  return (
    <>
      <Title
        text="Data sources"
        info="Institution Vendor Register · use fictional data only."
      />
      <div className="notice orange">
        Do not upload confidential banking data. This demonstration uses
        temporary sessions. Loading replaces the active workspace.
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
            <button
              disabled={busy}
              className="primary"
              onClick={() => {
                if (
                  w.dataset === "register-v1" ||
                  confirm("Replace this upload with the sample?")
                )
                  load();
              }}
            >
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
              <p id="upload-help">
                Required for import only. Use fictional records you may share to
                build a temporary graph. A successful import replaces this
                workspace.{" "}
                <a href="/privacy-policy" target="_blank" rel="noreferrer">
                  Privacy (new tab)
                </a>{" "}
                ·{" "}
                <a
                  href="/terms-and-conditions"
                  target="_blank"
                  rel="noreferrer"
                >
                  Terms (new tab)
                </a>
              </p>
              <div
                className="drop"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  if (!busy) set(e.dataTransfer.files[0]);
                }}
              >
                Drop one register or choose a file
                <input
                  name="register"
                  disabled={busy}
                  aria-describedby="upload-help"
                  aria-label="Register file"
                  type="file"
                  accept=".csv,.json"
                  onChange={(e) => set(e.target.files?.[0])}
                />
                {file && <small>Selected · {file.name}</small>}
              </div>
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
      <VendorIndex w={w} trace={trace} />
      <section>
        <h2>Active dataset · {w.classification}</h2>
        <code>{g.snapshot_hash}</code>
        <button
          onClick={() =>
            save(
              new Blob(
                [
                  JSON.stringify(
                    { classification: w.classification, graph: g },
                    null,
                    2,
                  ),
                ],
                { type: "application/json" },
              ),
              "nexus-graph.json",
            )
          }
        >
          Export graph JSON
        </button>
        <h3>Register preview</h3>
        <div className="previewControls">
          <label>
            Filter by bank
            <select
              value={bank}
              onChange={(e) => {
                setBank(e.target.value);
                setPage(0);
              }}
            >
              <option value="">All banks</option>
              {g.nodes
                .filter((n) => n.entity_type === "institution")
                .map((n) => (
                  <option key={n.node_id} value={n.node_id}>
                    {nameOf(g, n.node_id)}
                  </option>
                ))}
            </select>
          </label>
          <div className="chips">
            <button disabled={!page} onClick={() => setPage(page - 1)}>
              Previous
            </button>
            <span role="status">
              {services.length
                ? start + 1 + "–" + end + " of " + services.length
                : "No services"}
            </span>
            <button
              disabled={end >= services.length}
              onClick={() => setPage(page + 1)}
            >
              Next
            </button>
          </div>
        </div>
        <div className="scroller previewRows">
          {services.slice(start, end).map((n) => (
            <div key={n.node_id} className="row line">
              <span>{nameOf(g, n.node_id)}</span>
              <span>
                Linked to{" "}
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
  const [saved, mark] = useState("");
  const [useBackup, choose] = useState(!sim && !!m);
  const result = useBackup ? m?.result : sim;
  const api = useBackup ? m?.api : w.api;
  const path =
    "/report?simulation_id=" + encodeURIComponent(result?.simulation_id || "");
  return (
    <>
      <Title
        text="Resilience reports"
        info="Review one simulated outage and its evidence before exporting."
      />
      <div className="chips">
        <button
          disabled={!sim}
          aria-pressed={!useBackup}
          onClick={() => {
            mark("");
            choose(false);
          }}
        >
          Register outage
        </button>
        <button
          disabled={!m}
          aria-pressed={useBackup}
          onClick={() => {
            mark("");
            choose(true);
          }}
        >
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
                  <Tag>
                    {report.result.classification} · {report.result.dataset_id}
                  </Tag>
                  <h2>
                    Failure of{" "}
                    {before.failed_dependency_ids
                      .map((id) => nameOf(useBackup ? m!.graph : w.graph, id))
                      .join(", ")}
                  </h2>
                  <Impact data={before} />
                  {pair && (
                    <>
                      <h3>After hypothetical backup</h3>
                      <Impact data={pair.modified} />
                    </>
                  )}
                  <p>{before.limitations.join(" ")}</p>
                  <details>
                    <summary>Snapshot ID</summary>
                    <code>{result.snapshot_hash}</code>
                  </details>
                  <div className="chips">
                    <button onClick={() => window.print()}>Print</button>
                    {["html", "json"].map((format) => (
                      <button
                        disabled={busy}
                        key={format}
                        className={format === "html" ? "primary" : ""}
                        onClick={() =>
                          download(async (s) => {
                            mark("");
                            save(
                              await api.request<Blob>(
                                path + "&format=" + format,
                                s,
                                undefined,
                                true,
                              ),
                              "nexus-report." + format,
                            );
                            mark(format.toUpperCase() + " download requested.");
                          })
                        }
                      >
                        <Download />
                        Export {format.toUpperCase()}
                      </button>
                    ))}
                  </div>
                  <div role="status">{saved}</div>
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
            No simulation selected. Run an outage in Kill Switch for a register
            report, or test the separate UPI example in Mitigation for a backup
            report.
          </Empty>
          <button className="primary" onClick={() => go("Kill Switch")}>
            Open Kill Switch
          </button>
        </section>
      )}
    </>
  );
}
