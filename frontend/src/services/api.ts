export const accountMode = process.env.NEXT_PUBLIC_ACCOUNT_MODE;
export const accountsEnabled =
  accountMode === "optional" || accountMode === "required";
const apiUrl = process.env.NEXT_PUBLIC_API_URL || "/api/v1";
// The hosted app and API have unrelated site names. Keep Strict cookies
// first-party, and keep direct loopback and custom gateways unchanged.
export const hostedAccounts =
  accountsEnabled &&
  apiUrl === "https://nexus-digital-monoculture.onrender.com/api/v1";
export function guestDemo() {
  return (
    accountMode === "optional" &&
    typeof window !== "undefined" &&
    new URLSearchParams(window.location.search).get("demo") === "1"
  );
}
const directBase = (
  accountsEnabled &&
  typeof window !== "undefined" &&
  ["localhost", "127.0.0.1"].includes(window.location.hostname)
    ? apiUrl.replace(
        /^http:\/\/(localhost|127\.0\.0\.1)(?=:)/,
        "http://" + window.location.hostname,
      )
    : apiUrl
).replace(/\/$/, "");
export const BASE = hostedAccounts ? "/api/nexus" : directBase;
export const hostedGuest =
  hostedAccounts || (!accountsEnabled && BASE.startsWith("https://"));

// A sleeping web service can take a minute to answer the first preflight.
// Wait for the original sample session rather than retrying a POST.
export function requestTimeoutMs(path: string, hosted = hostedGuest) {
  return hosted && path === "/sessions?dataset_id=register-v1"
    ? 90_000
    : 12_000;
}

export type Vertex = {
  node_id: string;
  entity_type: string;
  label: string;
  verification_status: string;
  provenance: string;
  evidence_ids: string[];
  metadata: { key: string; value_json: string }[];
};
export type Edge = {
  edge_id: string;
  source_id: string;
  target_id: string;
  semantics: string;
  relationship_type: string;
  verification_status: string;
  alternative_group_id?: string;
  readiness?: string;
  evidence_ids: string[];
};
export type Evidence = {
  evidence_id: string;
  description: string;
  source_type: string;
  source_path: string;
  verification_status: string;
};
export type Graph = {
  nodes: Vertex[];
  edges: Edge[];
  snapshot_hash: string;
  evidence: Evidence[];
};
export type Spof = {
  unavailable_service_instance_ids: string[];
  dependency_id: string;
  affected_institution_ids: string[];
  criticality_weighted_impact: number;
  threshold_institutions: number;
};
export type Summary = {
  institutions: Record<string, { critical_service_instances: number }>;
  service_count: number;
  spofs: Spof[];
  critical_allocations: Record<string, [number, number, number | null]>;
};
export type Hhi = {
  service_category: string;
  hhi: number | null;
  denominator: number;
  allocations: {
    vendor_id: string;
    share_percent: number;
    service_instance_count: number;
  }[];
};
export type Envelope<T> = {
  dataset_id: string;
  classification: string;
  simulation_id: string;
  snapshot_hash: string;
  findings: T;
  assumptions: string;
};
export type Simulation = {
  failed_dependency_ids: string[];
  duration_hours: number;
  affected_institution_ids: string[];
  unavailable_service_instance_ids: string[];
  affected_vendor_ids: string[];
  critical_service_instance_ids: string[];
  indeterminate_service_instance_ids: string[];
  criticality_weighted_impact: number;
  dependency_paths: { node_ids: string[]; edge_ids: string[] }[];
  limitations: string[];
  evidence_ids: string[];
};
export type Common = {
  primary_path: { node_ids: string[] };
  backup_path: { node_ids: string[] };
  shared_upstream_dependency_id: string;
};
export type Comparison = {
  comparisons: {
    baseline: Simulation;
    modified: Simulation;
    impact_reduction: number;
    explanation: string;
    restored_service_ids: string[];
  }[];
};
export type Span = {
  agent: string;
  tool?: string;
  operation?: string;
  provider?: string;
  outcome: string;
  verification?: string;
  decision?: string;
  error?: string;
  latency_ms: number;
  span_id: string;
  parent_span_id: string | null;
  authorized?: boolean;
  evidence_ids?: string[];
};
export type Claim = {
  claim_id: string;
  subject: string;
  metric: string;
  value: number;
  unit: string;
  evidence_ids: string[];
  status: string;
};
export type Pairs = {
  strategy: string;
  universe: number;
  evaluated: number;
  unexplored: number;
  complete: boolean;
  results: { pair: string[]; impact: number; indeterminate: number }[];
};
export type Clause = {
  reference: string;
  official_url: string;
  applicability: string;
  requirement_summary: string;
  verification_status: string;
  verification_date: string;
  known_limitations: string;
  evidence_id: string;
};
export type Run = {
  question?: string;
  investigation_id: string;
  snapshot_hash: string;
  mode: string;
  status: string;
  claims: Claim[];
  summary: string;
  events: Span[];
  tool_calls: number;
  duration_ms: number;
  limitations: string[];
  rejected: { status: string; category: string }[];
  challenger: {
    provider: string;
    decision: string;
    shared_dependency: string;
  }[];
  regulatory: Clause[];
  findings: {
    oracle?: Pairs;
    mirror?: { summary: string };
    concentration?: Hhi[];
    common?: Common[];
  };
  telemetry: string;
};
export type Experiment = {
  experiment_id: string;
  baseline: Run;
  fault: Run;
  comparison: {
    equal: boolean | null;
    fallback: boolean;
    preserved: string[];
    impacted: string[];
    modeled_after: Record<string, string>;
  };
};
export type Workspace = {
  publicDemo?: boolean;
  provider: string;
  api: Client;
  graph: Graph;
  summary: Summary;
  hhi: Hhi[];
  common: Common[];
  uploads: boolean;
  classification: string;
  dataset: string;
  target: string;
};
export type Mitigation = {
  graph: Graph;
  api: Client;
  common: Common;
  result: Envelope<Comparison>;
};
export type Report = {
  regulatory: { clauses: Clause[]; product_scope_disclaimer: string };
  result: Envelope<Simulation | Comparison>;
};
export type Model = {
  sha256: string;
  name: string;
  parameters: number;
  best_epoch: number;
  history: { train: number; validation: number }[];
};
export type Card = {
  status: string;
  selected: string;
  architecture: string;
  config: {
    splits: Record<string, number>;
    batch: number;
    lr: number;
    seeds: number[];
  };
  dataset: { graphs: number; pairs: number };
  checkpoint_present: boolean;
  runs: Model[];
  eligible: boolean;
};
export type Benchmark = {
  eligible: boolean;
  splits: Record<
    string,
    {
      summary: Record<
        string,
        { recall: { mean: number }; total_ms: { mean: number } }
      >;
    }
  >;
};
export type Mirror = {
  nodes: { id: string; type: string; status: string }[];
  edges: {
    source_id: string;
    target_id: string;
    relation: string;
    classification: string;
    evidence_id: string;
  }[];
};
export type Session = {
  access_token: string;
  dataset_id: string;
  expires_in: number;
};
export function validateSnapshot(
  hash: string,
  record: { snapshot_hash: string },
) {
  if (!hash || hash !== record?.snapshot_hash)
    throw Error("Snapshot changed. Reload the dataset before continuing.");
}
export function message(e: unknown) {
  return e instanceof Error ? e.message : "Request failed";
}
export function checkFile(file: File) {
  if (!/\.(csv|json)$/i.test(file.name) || file.size > 65536 || file.size === 0)
    throw Error("Choose a non-empty CSV or JSON file up to 64 KiB.");
}
export class Client {
  private bearer = "";
  hash = "";
  async request<T>(
    path: string,
    signal: AbortSignal,
    body?: object,
    download = false,
  ): Promise<T> {
    const file = body instanceof File;
    const timeout = AbortSignal.timeout(requestTimeoutMs(path));
    let res: Response;
    try {
      res = await fetch(BASE + path, {
        signal: AbortSignal.any([signal, timeout]),
        cache: "no-store",
        credentials: accountsEnabled && !guestDemo() ? "include" : "omit",
        redirect: "error",
        method: body ? "POST" : "GET",
        headers: {
          ...(this.bearer ? { Authorization: "Bearer " + this.bearer } : {}),
          ...(body
            ? {
                "Content-Type":
                  file && /\.csv$/i.test(body.name)
                    ? "text/csv"
                    : "application/json",
              }
            : {}),
        },
        body: body ? (file ? body : JSON.stringify(body)) : undefined,
      });
    } catch {
      throw Error(
        timeout.aborted
          ? "Request timed out. Check the backend."
          : "Backend unavailable. Check your connection.",
      );
    }
    if (!res.ok)
      throw Error(
        (
          {
            401: "Session expired. Start a new session.",
            403: "Operation not authorized.",
            404: path.startsWith("/sessions?")
              ? "API configuration mismatch. Check the gateway URL and version."
              : "Record unavailable or expired.",
            409: "Snapshot or dataset mismatch.",
            413: "File too large.",
            422: "Invalid input. Check the file schema or scenario.",
            429: "Request limit reached. Wait a minute before retrying.",
          } as Record<number, string>
        )[res.status] || "Backend request failed (" + res.status + ").",
      );
    if (res.headers.get("content-type")?.includes("text/html") && !download)
      throw Error("API configuration mismatch. Check the gateway URL.");
    if (download) return (await res.blob()) as T;
    const data = await res.json().catch(() => null);
    if (!data || typeof data !== "object") throw Error("Invalid API response.");
    if (this.hash && "snapshot_hash" in data) validateSnapshot(this.hash, data);
    return data;
  }
  async revoke() {
    if (!this.bearer) return;
    const response = await fetch(BASE + "/sessions/current", {
      method: "DELETE",
      credentials: accountsEnabled && !guestDemo() ? "include" : "omit",
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(6000),
      headers: { Authorization: "Bearer " + this.bearer },
    });
    if (response.status !== 204 && response.status !== 401)
      throw Error(
        "Session deletion unavailable. Retry or allow the session to expire.",
      );
    this.bearer = "";
  }
  async start(id: string, signal: AbortSignal) {
    const s = await this.request<Session>(
      "/sessions?dataset_id=" + encodeURIComponent(id),
      signal,
      {},
    );
    if (!s.access_token || s.dataset_id !== id)
      throw Error("Invalid session response.");
    this.bearer = s.access_token;
  }
  async read<T>(path: string, signal: AbortSignal, body?: object) {
    const data = await this.request<Envelope<T>>(path, signal, body);
    if (!data.snapshot_hash || data.findings == null)
      throw Error("Incomplete API response.");
    if (this.hash) validateSnapshot(this.hash, data);
    return data;
  }
}
export async function workspace(signal: AbortSignal, file?: File) {
  const api = new Client();
  if (file) checkFile(file);
  await api.start("register-v1", signal);
  if (file) await api.read("/register/upload", signal, file);
  const graph = await api.read<Graph>("/graph", signal);
  const data = graph.findings;
  validateSnapshot(graph.snapshot_hash, data);
  if (
    !Array.isArray(data.edges) ||
    !Array.isArray(data.nodes) ||
    !data.nodes.length ||
    data.nodes.length > 400 ||
    data.edges.length > 600
  )
    throw Error("No graph available in this dataset.");
  api.hash = graph.snapshot_hash;
  const [summary, hhi, common] = await Promise.all([
    api.read<Summary>("/risk/summary", signal),
    api.read<Hhi[]>("/risk/concentration", signal),
    api.read<Common[]>("/risk/common-mode", signal),
  ]);
  if (
    !summary.findings.institutions ||
    !Array.isArray(summary.findings.spofs) ||
    !Array.isArray(hhi.findings) ||
    !Array.isArray(common.findings)
  )
    throw Error("Incomplete risk response.");
  const [cap, scenarios] = await Promise.all([
    api.request<{ uploads: boolean; mode: string }>(
      "/system/capabilities",
      signal,
    ),
    api.request<{ id: string; target: string }[]>("/scenarios", signal),
  ]);
  // Public sessions have no institutional identity for the protected AI routes.
  const publicDemo = cap.mode === "PUBLIC_DEMO";
  const model = publicDemo
    ? null
    : await api
        .request<{ gemini_configured: boolean }>(
          "/intelligence/models/status",
          signal,
        )
        .catch(() => null);
  const target =
    (file
      ? null
      : scenarios.find((s) => s.id === "shared_tsp_outage")?.target) ||
    data.nodes.find((n) => n.entity_type === "vendor")?.node_id ||
    "";
  return {
    api,
    graph: data,
    publicDemo,
    provider: publicDemo
      ? "Offline commands"
      : model
        ? model.gemini_configured
          ? "Gemini configured"
          : "Offline engine"
        : "Provider unknown",
    summary: summary.findings,
    hhi: hhi.findings,
    common: common.findings,
    uploads: cap.uploads,
    classification: graph.classification,
    dataset: graph.dataset_id,
    target,
  };
}
export async function compare(signal: AbortSignal): Promise<Mitigation> {
  const api = new Client();
  await api.start("complete-v2", signal);
  const pairs = await api.read<Common[]>("/risk/common-mode", signal);
  if (!pairs.findings.length)
    throw Error("No common upstream evidence available.");
  api.hash = pairs.snapshot_hash;
  const result = await api.read<Comparison>(
    "/scenarios/independent_backup_mitigation/run",
    signal,
    {},
  );
  const graph = await api.read<Graph>("/graph", signal);
  validateSnapshot(api.hash, graph.findings);
  if (!result.findings.comparisons?.length)
    throw Error("Invalid proposal. No comparison returned.");
  return { api, graph: graph.findings, common: pairs.findings[0], result };
}
export function save(blob: Blob, name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
export const clean = (s: string) =>
  s.replaceAll("_", " ").replace(/^SYNTHETIC Co-operative Bank /, "Bank ");
export function nameOf(g: Graph, id: string) {
  const n = g.nodes.find((n) => n.node_id === id);
  if (
    n?.label === id &&
    g.nodes.some((node) => node.node_id === "service:demo:upi")
  ) {
    return (
      (
        {
          "institution:demo": "Demo bank",
          "vendor:tsp": "Primary",
          "vendor:backup": "Backup",
          "vendor:independent": "Independent",
          "region:shared": "Shared region",
          "region:other": "Other region",
        } as Record<string, string>
      )[id] || id
    );
  }
  if (!n) return id;
  const bank =
    n.entity_type === "service"
      ? g.edges.find(
          (e) => e.target_id === id && e.relationship_type === "OFFERS_SERVICE",
        )?.source_id
      : null;
  return bank
    ? clean(g.nodes.find((x) => x.node_id === bank)?.label || bank) +
        " · " +
        n.label
    : clean(n.label);
}
export function targets(g: Graph) {
  return g.nodes.filter((n) =>
    ["vendor", "region", "sub_vendor", "cloud_provider"].includes(
      n.entity_type,
    ),
  );
}
