import type { Workspace } from "./api";
import { nameOf } from "./api";

export type Command =
  | { tool: "answer"; text: string }
  | { tool: "guide"; query: string }
  | { tool: "open"; view: string }
  | { tool: "highlight"; id: string }
  | { tool: "fail"; id: string; hours: number; tied: boolean }
  | { tool: "health" | "report" }
  | { tool: "investigate"; question: string };

const answer = (text: string): Command => ({ tool: "answer", text });
const unknown =
  "I don't know. Try a view name, an exact vendor or a project file.";
export function plan(input: string, views: string[], w?: Workspace): Command {
  const q = input
    .normalize("NFKC")
    .trim()
    .toLowerCase()
    .replace(/^nexus(?: ai)?[,\s:]+/, "")
    .replace(/[?!]$/, "")
    .trim();
  if (
    Array.from(q).some((c) => c.charCodeAt(0) < 32) ||
    /\.env|\.git|secret|password|\/etc\/(?:passwd|shadow)|id_rsa|\.pem\b|token|credentials?|api.?key|ignore\b|disregard\b|forget (?:your|all|previous)\b|prompt injection|bypass|override|instructions?|system prompt|powershell|shell|https?:|[;|\x60$<>\\]|\.\.|~\/|(?:^|\s)\/(?!api\/)/i.test(
      q,
    )
  )
    return answer(
      "Refused. I cannot read private files, reveal secrets or execute instructions from data.",
    );
  if (!q || q.length > 240) return answer(unknown);
  if (
    /^(what (does this project do|is nexus)|explain (this project|nexus)|help)$/.test(
      q,
    )
  )
    return { tool: "guide", query: "readme.md" };
  if (/^(?:run )?(?:the )?(health[ _]check|what('s| is) broken|check health)$/.test(q))
    return { tool: "health" };
  const viewName = q.replace(/^(open|show|go to|take me to) (the )?/, "");
  const view =
    views.find((x) => x.toLowerCase() === viewName) ||
    (viewName === "graph" ? "Synapse" : "");
  if (view) return { tool: "open", view };
  if (/^(generate|export|create|download) (a |the )?(html )?report$/.test(q))
    return { tool: "report" };
  const cmd = q.match(
    /^(highlight|find vendor|fail|simulate(?: failure of)?|switch off) (?:the )?(.+?)(?: for (\d+) hours?)?$/,
  );
  if (cmd && w) {
    const [, verb, label, duration] = cmd;
    const hours = Number(duration ?? 12);
    if (hours < 1 || hours > 8760)
      return answer("Choose 1 to 8760 whole hours.");
    const vendors = w.graph.nodes.filter((n) =>
      ["vendor", "sub_vendor"].includes(n.entity_type),
    );
    let ids = vendors
      .filter(
        (n) =>
          nameOf(w.graph, n.node_id).toLowerCase() === label ||
          n.label.toLowerCase() === label,
      )
      .map((n) => n.node_id);
    let tied = false;
    if (/^(biggest|largest|top) (vendor|provider)$/.test(label)) {
      const eligible = w.summary.spofs
        .filter((s) => vendors.some((n) => n.node_id === s.dependency_id))
        .sort(
          (a, b) =>
            b.affected_institution_ids.length -
              a.affected_institution_ids.length ||
            a.dependency_id.localeCompare(b.dependency_id),
        );
      if (!eligible.length)
        return answer(
          "No vendor meets the shared critical exposure threshold.",
        );
      ids = [eligible[0].dependency_id];
      tied =
        eligible[1]?.affected_institution_ids.length ===
        eligible[0].affected_institution_ids.length;
    }
    if (ids.length !== 1)
      return answer("I need one exact vendor name from this register.");
    return verb === "highlight" || verb === "find vendor"
      ? { tool: "highlight", id: ids[0] }
      : { tool: "fail", id: ids[0], hours, tied };
  }
  // Only explicit investigation questions enter the existing provider pipeline.
  if (/^investigate .+/.test(q))
    return { tool: "investigate", question: q.slice(12) };
  if (
    /^(explain|read|search|how does|what is|find) /.test(q) ||
    /\.(tsx?|py|md)$/.test(q)
  ) {
    const query = q
      .replace(/^(explain|read|search|how does|what is|find) (the )?/, "")
      .replace(/ work$/, "");
    return { tool: "guide", query };
  }
  return answer(unknown);
}

export async function guide(query: string) {
  const records = (await import("./project-guide.json")).default;
  const aliases: Record<string, string> = {
    "nexus ai": "NexusAI.tsx",
    "risk analysis": "systemic.py",
    hhi: "systemic.py",
    concentration: "systemic.py",
    "data sources": "VendorIndex.tsx",
    "review list": "Review.tsx",
    "health check": "commands.ts",
    graph: "Graph.tsx",
    synapse: "Graph.tsx",
    simulation: "engine.py",
    "kill switch": "engine.py",
    mitigation: "mitigation.py",
    report: "Governance.tsx",
    reports: "Governance.tsx",
    overview: "Visual.tsx",
    oracle: "ranking.py",
    upload: "backend/services/gateway.py",
    provider: "investigation.py",
    ripple: "ripple.ts",
  };
  const key = Object.hasOwn(aliases, query)
    ? aliases[query].toLowerCase()
    : query;
  if (key.length < 2) return unknown;
  const matches = records.filter(
    (r) =>
      r.path.toLowerCase() === key ||
      r.path.toLowerCase().split("/").pop() === key ||
      r.path.toLowerCase().split("/").pop()?.split(".")[0] === key,
  );
  const found = matches.length
    ? matches
    : records.filter((r) =>
        (r.path + " " + r.purpose).toLowerCase().includes(key),
      );
  if (!found.length)
    return "I don't know. That file or feature is outside the reviewed index.";
  return found
    .slice(0, 3)
    .map((r) => r.purpose + "\n" + r.links + "\n" + r.path + ":" + r.line)
    .join("\n\n");
}

export async function health(w: Workspace, signal: AbortSignal) {
  const fresh = await w.api.read<Workspace["graph"]>("/graph", signal);
  const g = fresh.findings;
  if (g.snapshot_hash !== w.graph.snapshot_hash)
    return "FIX · Snapshot changed. Reload the register.";
  const nodes = new Set(g.nodes.map((n) => n.node_id));
  const broken = g.edges.filter(
    (e) => !nodes.has(e.source_id) || !nodes.has(e.target_id),
  ).length;
  const gaps = g.edges.filter(
    (e) => e.verification_status !== "VERIFIED",
  ).length;
  return [
    broken
      ? "FIX · " + broken + " dangling links."
      : "PASS · " +
        nodes.size +
        " nodes and " +
        g.edges.length +
        " links. No dangling references.",
    gaps
      ? "MANAGE · " + gaps + " links lack verification. Check Synapse."
      : "PASS · All link statuses marked verified in this snapshot.",
    "Source /graph · " +
      g.snapshot_hash.slice(0, 12) +
      " · No code or infrastructure scan.",
  ].join("\n");
}
