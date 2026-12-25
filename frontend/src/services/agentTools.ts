import { nameOf, targets, type Workspace } from "./api";
import { plan, type Command } from "./commands";

export type Proposal = {
  tool: string;
  page?: string;
  target?: "largest" | "selected" | "named";
  term?: string;
};
export type Action =
  | Command
  | { tool: "disclose"; term: string }
  | { tool: "select_option"; field: keyof typeof options; term: string }
  | { tool: "experiment"; term: string }
  | { tool: "result" }
  | { tool: "bank"; term: string; service?: string }
  | { tool: "provider_search" | "provider_type"; term: string }
  | { tool: "filter" | "search"; term: string }
  | {
      tool:
        | "backup"
        | "mirror"
        | "summary"
        | "repo"
        | "theme"
        | "graph_export"
        | "sources"
        | "sample"
        | "sample_csv"
        | "end"
        | "report_json";
    }
  | { tool: "control"; control: keyof typeof controls };

export const options = {
  "fixture node": ["Mitigation", "Fixture node"],
  "ai component": ["Mirror", "AI component"],
  "benchmark split": ["Oracle", "Benchmark split"],
} as const;
export const controls = {
  largest_exposure: ["Cortex", "Largest exposure"],
  provider_resilience: ["Cortex", "Provider resilience"],
  failure_pairs: ["Cortex", "Failure pairs"],
  rbi_references: ["Cortex", "RBI references"],
  shared_tsp_outage: ["Cortex", "Shared TSP outage"],
  resume_scrolling: ["Synapse", "Resume page scrolling"],
  sort_providers_by_impact: ["Data Sources", "Impact"],
  sort_providers_by_links: ["Data Sources", "Links"],
  sort_providers_by_name: ["Data Sources", "Provider"],
  reset_view: ["Synapse", "Reset view"],
  best_epoch: ["Oracle", "Best epoch"],
  trace_dependency: ["Overview", "Trace dependency"],
  register_outage: ["Reports", "Register outage"],
  backup_fixture: ["Reports", "Backup fixture"],
  zoom_in: ["Synapse", "Zoom in"],
  zoom_out: ["Synapse", "Zoom out"],
  fit: ["Synapse", "Fit graph"],
  focus: ["Synapse", "Focus neighborhood"],
  gestures: ["Synapse", "Enable graph gestures"],
  replay: ["Kill Switch", "Replay"],
  pause: ["Kill Switch", "Pause"],
  resume: ["Kill Switch", "Resume"],
  recovery: ["Mitigation", "Replay recovery"],
} as const;
export const clarify = (
  text = "Which provider or view do you mean?",
): Action => ({ tool: "answer", text });
const fold = (x: string) => x.normalize("NFKC").toLowerCase().trim();
export function resolveNode(w: Workspace, term: string) {
  const label = fold(term);
  const matches = w.graph.nodes.filter((n) =>
    [nameOf(w.graph, n.node_id), n.label].some((t) => fold(t) === label),
  );
  return matches.length === 1 ? matches[0].node_id : undefined;
}
export function bind(
  step: Proposal,
  q: string,
  w: Workspace,
  views: string[],
  selected: string,
): Action {
  const term = step.term?.trim() || "";
  if (term && !fold(q).includes(fold(term))) return clarify();
  const tool = step.tool;
  if (Object.hasOwn(controls, tool))
    return { tool: "control", control: tool as keyof typeof controls };
  switch (tool) {
    case "open":
      return step.page && views.includes(step.page)
        ? { tool, view: step.page }
        : clarify();
    case "guide":
      return term ? { tool, query: term } : clarify();
    case "investigate":
      return { tool, question: q.replace(/^investigate /i, "") };
    case "fail":
    case "highlight": {
      const duration = q.match(
        /(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h\b|ghante|घंटे)/i,
      );
      const hours = Number(duration?.[1] || 12);
      if (
        !Number.isInteger(hours) ||
        hours < 1 ||
        hours > 8760 ||
        /-\s*\d/.test(q)
      )
        return clarify("Choose 1 to 8760 whole hours.");
      if (step.target === "largest")
        return plan(
          tool +
            " biggest vendor" +
            (tool === "fail" ? " for " + hours + " hours" : ""),
          views,
          w,
        );
      const id =
        step.target === "selected" ? selected : term && resolveNode(w, term);
      if (!id || !w.graph.nodes.some((n) => n.node_id === id))
        return clarify("Which exact node do you mean? Try Shared TSP C.");
      if (tool === "highlight") return { tool, id };
      return targets(w.graph).some((n) => n.node_id === id)
        ? { tool, id, hours, tied: false }
        : clarify("Select a vendor, upstream provider or region first.");
    }
    case "search":
      return term ? { tool, term } : clarify("Which name should I search for?");
    case "filter": {
      const kind = fold(term)
        .replace(/s$/, "")
        .replace(/[ -]/g, "_")
        .replace(/^bank$/, "institution");
      return w.graph.nodes.some((n) => n.entity_type === kind)
        ? { tool, term: kind }
        : clarify("Filter by banks, services or vendors?");
    }
    case "report":
    case "graph_export":
      if (!/export|download|generate|create|banao|बनाओ/i.test(q))
        return clarify("Should I download the report or just open Reports?");
      return { tool };
    case "repo":
    case "backup":
    case "mirror":
    case "summary":
    case "health":
    case "theme":
    case "sources":
      return { tool };
    default:
      return clarify();
  }
}

export function describeManifest(text: string) {
  if (text.length > 65536) throw Error("Manifest too large");
  const manifest = JSON.parse(text);
  if (!manifest || Array.isArray(manifest) || typeof manifest !== "object")
    throw Error("Invalid manifest");
  const count = (field: string) => {
    const deps = manifest[field] ?? {};
    if (
      typeof deps !== "object" ||
      Array.isArray(deps) ||
      Object.values(deps).some((v) => typeof v !== "string")
    )
      throw Error("Invalid dependencies");
    return Object.keys(deps).length;
  };
  if (!("dependencies" in manifest || "devDependencies" in manifest))
    throw Error("Missing dependency map");
  return (
    "package.json · " +
    count("dependencies") +
    " direct dependencies · " +
    count("devDependencies") +
    " development dependencies. Manifest only. Scripts were not run."
  );
}

// Only internal constants select controls. Neither model nor document text can become a selector.
export async function onPage(
  signal: AbortSignal,
  selector: string,
  label?: string,
) {
  for (let i = 0; i < 60; i++) {
    signal.throwIfAborted();
    const node = Array.from(
      document.querySelectorAll<HTMLElement>(selector),
    ).find(
      (n) =>
        !n.closest("dialog") &&
        n.getClientRects().length &&
        (!label ||
          n.getAttribute("aria-label") === label ||
          n.textContent?.trim() === label),
    );
    if (node && !node.matches(":disabled")) return node;
    await new Promise((r) => setTimeout(r, 35));
  }
  throw Error("Control unavailable on this page.");
}

export async function filterGraph(
  signal: AbortSignal,
  kind: "filter" | "search",
  term: string,
) {
  const el = await onPage(
    signal,
    kind === "filter"
      ? 'select[aria-label="Node type"]'
      : 'input[aria-label="Search nodes"]',
  );
  const proto =
    kind === "filter"
      ? HTMLSelectElement.prototype
      : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, term);
  el.dispatchEvent(
    new Event(kind === "filter" ? "change" : "input", { bubbles: true }),
  );
  await new Promise((r) => requestAnimationFrame(r));
  signal.throwIfAborted();
  if ((el as HTMLInputElement).value !== term)
    throw Error("Filter did not apply.");
  const select = (await onPage(
    signal,
    'select[aria-label="Select graph node"]',
  )) as HTMLSelectElement;
  return Array.from(select.options)
    .filter((o) => !!o.value)
    .map((o) => o.value);
}
