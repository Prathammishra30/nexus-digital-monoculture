import { type Workspace, nameOf } from "./api";
import { plan } from "./commands";
import {
  bind,
  clarify,
  controls,
  options,
  resolveNode,
  type Proposal,
  type Action,
} from "./agentTools";

type Piece = { q: string; proposal?: Proposal };
const aliases: Record<string, string> = {
  dashboard: "Overview",
  "graph explorer": "Synapse",
  discovery: "Data Sources",
  "ai assistant": "Cortex",
  risk: "Risk Analysis",
  graph: "Synapse",
};
const disallowed =
  /\b(?:sk-|AIza|ghp_|github_pat_|AKIA)|[\w-]{32,}|\.ssh|\.npmrc|\.netrc|\.p12\b|\.key\b|private key|bearer\s|\.aws|kubeconfig|\.secrets?|ssh-rsa/i;

function normalize(q: string) {
  return q
    .normalize("NFKC")
    .trim()
    .toLowerCase()
    .replace(/[?!.,]+$/, "")
    .replace(/^nexus(?: ai)?[,\s:]+/, "")
    .replace(
      /^(?:(?:please|pls|plz|hey|can you|could you|mujhe|ab|now|just)\s+)+/,
      "",
    )
    .replace(/\b(?:plz|please|pls)$/, "")
    .replace(/\b(?:opne|opn)\b/g, "open")
    .replace(/\b(?:grahp|grph|grapgh)\b/g, "graph")
    .replace(/\b(?:vendro|vender|vndor)\b/g, "vendor")
    .replace(/\b(?:bigest|biggst|largest|sabse bada|sabse bade)\b/g, "biggest")
    .replace(/\b(?:simulte|simualte|fial)\b/g, "fail")
    .replace(/\breprot\b/g, "report")
    .replace(/^(.*?)\s+(?:khol do|kholo|dikhao|दिखाओ)$/, "show $1")
    .replace(/^(.*?)\s+(?:ko )?(?:fail|band|down) (?:kar do|karo)$/, "fail $1")
    .replace(/\s+ko$/, "")
    .replace(/\s+/g, " ")
    .trim();
}
export function local(
  q: string,
  w: Workspace,
  views: string[],
  selected: string,
): Action {
  const t = normalize(q);
  if (
    /^(?:what happened|what was the impact|explain (?:that|the result)|show (?:the )?(?:last )?result|who was affected)$/.test(
      t,
    )
  )
    return { tool: "result" };
  if (
    !t.startsWith("what if ") &&
    /^(?:who|which|what).*(?:biggest|top|switch off|most exposed)/.test(t)
  )
    return { tool: "summary" };
  if (t === "inspect evidence" || t === "show evidence")
    return { tool: "open", view: "Aegis" };
  if (t === "open report" || t === "report options")
    return { tool: "open", view: "Reports" };
  if (t === "explore failure pairs") return { tool: "open", view: "Oracle" };
  if (t === "simulate selection" || t === "run simulation")
    return bind({ tool: "fail", target: "selected" }, t, w, views, selected);
  const section = t.match(/^(?:expand|inspect section) (.+)$/);
  if (section) return { tool: "disclose", term: section[1] };
  for (const field of Object.keys(options) as (keyof typeof options)[]) {
    if (t.startsWith(field + " "))
      return { tool: "select_option", field, term: t.slice(field.length + 1) };
  }
  const fault = t.match(
    /^test (provider failure|verifier failure|telemetry failure|oracle unavailable)$/,
  );
  if (fault)
    return {
      tool: "experiment",
      term: "mirror_" + fault[1].replaceAll(" ", "_"),
    };
  const bank = t.match(/^(?:choose|select) (bank \d+)(?: (.+))?$/);
  if (bank) return { tool: "bank", term: bank[1], service: bank[2] };
  const inventory = t.match(/^(search providers|provider type) (.+)$/);
  if (inventory)
    return {
      tool:
        inventory[1] === "provider type" ? "provider_type" : "provider_search",
      term: inventory[2],
    };
  const view = t.replace(/^(?:open|show|take me to|go to) (?:the )?/, "");
  if (Object.hasOwn(aliases, view))
    return { tool: "open", view: aliases[view] };
  if (
    /^(?:end session|load (?:the |synthetic )?sample|(?:download |export )?sample csv)$/.test(
      t,
    )
  )
    return {
      tool:
        t === "end session"
          ? "end"
          : t.includes("csv")
            ? "sample_csv"
            : "sample",
    };
  if (
    /^(?:upload|import|manage) (?:a |the )?(?:csv|json|register|file|data sources?)$/.test(
      t,
    )
  )
    return { tool: "sources" };
  if (/^(?:switch|toggle|change) theme$/.test(t)) return { tool: "theme" };
  if (
    /^(?:analy[sz]e|inspect|scan) (?:this |a |my |the )?(?:repo(?:sitory)?|package.json)/.test(
      t,
    )
  )
    return { tool: "repo" };
  if (/^(?:export|download) (?:the )?graph/.test(t))
    return { tool: "graph_export" };
  if (/^(?:generate|export|download) (?:the )?json report/.test(t))
    return { tool: "report_json" };
  if (/^(?:report banao|make (?:a )?report|export it|download it)$/.test(t))
    return { tool: "report" };
  if (
    /^(?:compare|test|try|add) (?:an? |the )?(?:independent )?(?:backup|mitigation)/.test(
      t,
    )
  )
    return { tool: "backup" };
  if (
    /^(?:run mirror|simulate (?:ai |gemini )?provider failure|test offline fallback)/.test(
      t,
    )
  )
    return { tool: "mirror" };
  if (
    /^(?:summari[sz]e(?: risk)?|risk summary|how many banks|what is my exposure)/.test(
      t,
    )
  )
    return { tool: "summary" };
  const control = t
    .replace(/ graph$/, "")
    .replace(/^focus neighborhood$/, "focus")
    .replace(/^replay recovery$/, "recovery")
    .replaceAll(" ", "_");
  if (Object.hasOwn(controls, control))
    return { tool: "control", control: control as keyof typeof controls };
  const filter = t.match(/^(?:filter(?: graph)?(?: by| to)?|show only) (.+)$/);
  if (filter)
    return bind({ tool: "filter", term: filter[1] }, t, w, views, selected);
  const search = t.match(
    /^(?:search(?: (?:graph|nodes))?(?: for)?|find) (.+)$/,
  );
  if (search && !t.startsWith("find vendor ") && !/\.(md|tsx?|py)$/.test(t))
    return { tool: "search", term: search[1] };
  const task = t.match(
    /^(show|highlight|fail|simulate(?: failure of)?|switch off|what if) (?:the )?(.+?)(?: goes down| fails)?(?: for (\d+) (?:hours?|hrs?|ghante))?$/,
  );
  if (task) {
    const tool =
      task[1] === "show" || task[1] === "highlight" ? "highlight" : "fail";
    const name = task[2];
    if (
      /^(?:it|this|that|that one|this one|selected(?: vendor)?|same one|usko|wahi|isko)$/.test(
        name,
      )
    )
      return bind({ tool, target: "selected" }, t, w, views, selected);
    if (/^(?:biggest|top) (vendor|provider)$/.test(name))
      return bind({ tool, target: "largest" }, t, w, views, selected);
    if (resolveNode(w, name))
      return bind({ tool, term: name, target: "named" }, t, w, views, selected);
  }
  if (resolveNode(w, t))
    return bind(
      { tool: "highlight", term: t, target: "named" },
      t,
      w,
      views,
      selected,
    );
  if (
    /^(?:fail|simulate|show it|do it|show that one|what if|highlight)$/.test(t)
  )
    return clarify();
  const command = plan(t, views, w);
  if (command.tool === "answer" && command.text.startsWith("I don't know"))
    return clarify(
      "I don't know which action you mean. Should I open a view, explain a feature or simulate a vendor failure?",
    );
  return command;
}

export type Memory = { tools: string[]; pending?: string };
export async function prepare(
  raw: string,
  w: Workspace,
  page: string,
  views: string[],
  selected: string,
  memory: Memory,
  signal: AbortSignal,
  observed = "none",
) {
  const check = plan(raw, views, w);
  const refuse = check.tool === "answer" && check.text.startsWith("Refused");
  if (
    refuse ||
    disallowed.test(raw.normalize("NFKC")) ||
    /^(delete|remove|execute|run shell|edit code)\b/i.test(raw.trim())
  )
    return { mode: "Offline mode", pieces: [] as Piece[], blocked: true };
  const q =
    memory.pending && resolveNode(w, normalize(raw))
      ? memory.pending + " " + raw
      : raw;
  const pieces: Piece[] = q
    .split(/\s*(?:,\s*then\s+|;|\s+(?:and then|then|and|phir|और)\s+)\s*/i)
    .map((q) => ({ q }));
  if (
    pieces.length > 1 &&
    pieces.some(({ q }) =>
      ["sample", "end"].includes(local(q, w, views, selected).tool),
    )
  )
    throw Error("Request a session change separately and confirm it.");
  if (pieces.length > 5)
    throw Error("Please split that into at most five actions.");
  // Keep approvals and source selection entirely local. Never offer these to a remote model.
  if (
    !w.publicDemo &&
    !pieces.every(({ q }) =>
      [
        "control",
        "result",
        "report_json",
        "graph_export",
        "end",
        "bank",
        "sample",
        "sample_csv",
        "provider_search",
        "provider_type",
        "select_option",
        "disclose",
        "experiment",
        "repo",
      ].includes(local(q, w, views, selected).tool),
    ) &&
    !/expand |inspect section|ai component|benchmark split|fixture node|test (?:provider|telemetry|oracle|verifier)|choose bank|select bank|sort providers|provider type|search providers|propose|review|session|sample|upload|\.json|\.py|\.tsx?|\.md/i.test(
      q,
    )
  ) {
    try {
      const reply = await w.api.request<{
        needs_result?: boolean;
        provider: string;
        steps: Proposal[];
      }>("/intelligence/chat", signal, {
        question: q,
        observed,
        page,
        selected: !!selected,
        previous: memory.tools,
        snapshot_hash: w.graph.snapshot_hash,
      });
      if (
        ["gemini", "claude"].includes(reply.provider) &&
        Array.isArray(reply.steps) &&
        reply.steps.length > 0 &&
        reply.steps.length <= 5
      ) {
        return {
          more: reply.needs_result === true,
          mode: reply.provider === "gemini" ? "Gemini" : "Claude",
          pieces: reply.steps.map((proposal, i) => ({
            q: pieces.length === reply.steps.length ? pieces[i].q : q,
            proposal,
          })) as Piece[],
          blocked: false,
        };
      }
    } catch (error) {
      signal.throwIfAborted();
      if (
        error instanceof Error &&
        /expired|authorized|limit reached|mismatch/.test(error.message)
      )
        throw error;
    }
  }
  return { mode: "Offline mode", pieces, blocked: false };
}

export function resolvePiece(
  piece: Piece,
  w: Workspace,
  views: string[],
  selected: string,
) {
  const { proposal, q } = piece;
  if (!proposal) return local(q, w, views, selected);
  const action = bind(proposal, q, w, views, selected);
  if (action.tool === "answer" && proposal.tool === "clarify")
    return local(q, w, views, selected);
  return action;
}
export function summary(w: Workspace) {
  const { summary: s, graph: g } = w;
  const largest = plan("highlight biggest vendor", [], w);
  const lead =
    largest.tool === "highlight"
      ? s.spofs.find((n) => n.dependency_id === largest.id)
      : undefined;
  return (
    Object.keys(s.institutions).length +
    " banks · " +
    s.service_count +
    " services. " +
    (lead
      ? nameOf(g, lead.dependency_id) +
        " affects " +
        lead.affected_institution_ids.length +
        " banks losing critical services."
      : "No qualifying vendor.") +
    " Snapshot " +
    g.snapshot_hash.slice(0, 8)
  );
}
