import { useEffect, useRef, useState } from "react";
import { ArrowUp, X } from "lucide-react";
import { guide, health, plan } from "../services/commands";
import {
  message,
  nameOf,
  save,
  type Workspace,
  type Simulation,
  type Envelope,
  type Run,
} from "../services/api";

type Props = {
  w?: Workspace;
  views: string[];
  page: string;
  busy: boolean;
  sim?: Envelope<Simulation>;
  openView: (view: string, id?: string) => void;
  simulate: (
    signal: AbortSignal,
    hours: number,
    id: string,
  ) => Promise<Envelope<Simulation>>;
  investigate: (signal: AbortSignal, q: string) => Promise<Run>;
};
type Phase = "idle" | "thinking" | "acting" | "done";
function Mark() {
  return (
    <svg viewBox="0 0 28 28" aria-hidden="true" className="nexusMark">
      <path
        d="M5 9 14 4l9 6-3 12H8L5 9l15 13M8 22l15-12M14 4v11"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      {[
        [5, 9],
        [14, 4],
        [23, 10],
        [20, 22],
        [8, 22],
        [14, 15],
      ].map(([cx, cy]) => (
        <circle
          key={cx + ":" + cy}
          cx={cx}
          cy={cy}
          r="2.6"
          fill="currentColor"
        />
      ))}
    </svg>
  );
}
export function NexusAI({
  w,
  views,
  busy,
  sim,
  openView,
  simulate,
  investigate,
  page,
}: Props) {
  const dialog = useRef<HTMLDialogElement>(null),
    field = useRef<HTMLInputElement>(null),
    active = useRef<AbortController | null>(null);
  const [phase, setPhase] = useState<Phase>("idle"),
    [result, setResult] = useState(""),
    [trace, setTrace] = useState(""),
    [input, setInput] = useState("");
  const [receipt, showReceipt] = useState("");
  const running = phase === "thinking" || phase === "acting";
  function open(prefix = "") {
    if (!dialog.current || document.querySelector("dialog[open]")) return;
    if (prefix) setInput(prefix);
    dialog.current.showModal();
    field.current?.focus();
    if (!prefix) field.current?.select();
  }
  useEffect(() => {
    let prefix = "";
    function key(e: KeyboardEvent) {
      if (e.isComposing || e.defaultPrevented || e.altKey) return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (dialog.current?.open) dialog.current.close();
        else open();
        return;
      }
      if (
        e.ctrlKey ||
        e.metaKey ||
        document.querySelector("dialog[open]") ||
        (e.target as HTMLElement)?.closest?.(
          "input,textarea,select,[contenteditable]",
        )
      ) {
        prefix = "";
        return;
      }
      prefix =
        e.key.length === 1 ? (prefix + e.key.toLowerCase()).slice(-6) : "";
      if (prefix === "nexus,") {
        prefix = "";
        e.preventDefault();
        open("Nexus, ");
      }
    }
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("keydown", key);
      active.current?.abort();
    };
  }, []);
  function cancel() {
    if (active.current) {
      active.current.abort();
      active.current = null;
      setPhase("idle");
      setTrace("Cancelled");
      setResult("");
    }
  }
  async function execute(raw: string) {
    if (busy || active.current || !raw.trim()) return;
    const c = new AbortController();
    active.current = c;
    const s = c.signal;
    setPhase("thinking");
    setTrace("Matching request locally");
    setResult("");
    showReceipt("");
    let mode = "Offline",
      action = "Policy check";
    function finish(text: string, view?: string, id?: string) {
      if (s.aborted) return;
      active.current = null;
      setResult(text);
      setTrace(mode + " · " + action);
      setPhase("done");
      if (view) {
        showReceipt(view);
        dialog.current?.close();
        openView(view, id);
      }
    }
    try {
      const intent = plan(raw, views, w);
      if (intent.tool === "answer") return finish(intent.text);
      if (intent.tool === "guide") {
        action = "Search → read project index";
        return finish(await guide(intent.query));
      }
      if (!w) return finish("No active workspace. Start a new session.");
      setPhase("acting");
      setTrace("Running " + intent.tool);
      switch (intent.tool) {
        case "open":
          action = "Open view";
          return finish("Opened " + intent.view + ".", intent.view);
        case "highlight":
          action = "Find provider → select node";
          return finish(
            "Selected " + nameOf(w.graph, intent.id) + ".",
            "Synapse",
            intent.id,
          );
        case "fail": {
          action = "Resolve vendor → simulate → read evidence";
          const r = await simulate(s, intent.hours, intent.id);
          const f = r.findings;
          return finish(
            nameOf(w.graph, intent.id) +
              (intent.tied ? " (tied for largest)" : "") +
              " · " +
              intent.hours +
              " h · " +
              f.affected_institution_ids.length +
              " banks affected, " +
              f.unavailable_service_instance_ids.length +
              " services unavailable. " +
              f.indeterminate_service_instance_ids.length +
              " uncertain. See Source evidence.",
            "Kill Switch",
            intent.id,
          );
        }
        case "report": {
          action = "Check simulation → export HTML";
          if (
            !sim?.simulation_id ||
            sim.snapshot_hash !== w.graph.snapshot_hash
          )
            return finish("Run a simulation on the current register first.");
          const blob = await w.api.request<Blob>(
            "/report?simulation_id=" +
              encodeURIComponent(sim.simulation_id) +
              "&format=html",
            s,
            undefined,
            true,
          );
          if (s.aborted) return;
          if (!blob.type.startsWith("text/html") || !blob.size)
            throw Error("Invalid report.");
          save(blob, "nexus-report.html");
          return finish(
            "HTML download requested for the active simulation.",
            "Reports",
          );
        }
        case "health":
          action = "Read snapshot → check endpoints and verification";
          return finish(await health(w, s));
        case "investigate": {
          mode = "Cortex";
          action = "Plan → investigate → verify";
          const r = await investigate(s, intent.question);
          mode = r.mode.replaceAll("_", " ");
          return finish(r.status + " · " + r.summary, "Cortex");
        }
      }
    } catch (e) {
      finish("FIX · " + message(e) + " No result confirmed.");
    }
  }
  return (
    <>
      <button
        className="nexusLaunch"
        aria-label="Nexus AI"
        aria-haspopup="dialog"
        aria-keyshortcuts="Control+K Meta+K"
        title="Nexus AI · Ctrl or Cmd + K"
        data-state={phase}
        onClick={() => open()}
      >
        <Mark />
        Nexus AI
      </button>
      <dialog
        ref={dialog}
        className="aiDesk"
        aria-label="Nexus AI"
        data-state={phase}
        onClose={cancel}
        onKeyDown={(e) => e.stopPropagation()}
      >
        <div className="aiHeader">
          <Mark />
          <h2>Nexus AI</h2>
          <span>{phase}</span>
          <button
            className="plain"
            aria-label="Close Nexus AI"
            onClick={() => dialog.current?.close()}
          >
            <X />
          </button>
        </div>
        <p>
          Offline tools · {w?.classification || "No workspace"}. Use
          “investigate …” to call Cortex ({w?.provider || "unavailable"}). Use
          fictional requests only.
        </p>
        <form
          className="aiInput"
          onSubmit={(e) => {
            e.preventDefault();
            void execute(input);
          }}
        >
          <input
            ref={field}
            aria-label="Nexus command"
            value={input}
            placeholder="Nexus, fail the biggest vendor"
            maxLength={240}
            autoComplete="off"
            onChange={(e) => setInput(e.target.value)}
          />
          <button
            aria-label="Run command"
            disabled={busy || running || !input.trim()}
          >
            <ArrowUp />
          </button>
        </form>
        <div className="suggestions">
          {[
            "Explain the graph",
            "What is broken",
            "Fail the biggest vendor",
            "Generate a report",
            "Investigate largest exposure",
          ].map((q) => (
            <button
              key={q}
              disabled={busy || running}
              onClick={() => {
                setInput(q);
                void execute(q);
              }}
            >
              {q}
            </button>
          ))}
        </div>
        <div role="status">
          {trace && <small>{trace}</small>}
          {result && <p className="aiResult">{result}</p>}
        </div>
      </dialog>
      {receipt === page && (
        <div className="aiReceipt" role="status">
          <small>{trace}</small>
          {result}
          <button
            aria-label="Dismiss action"
            className="plain"
            onClick={() => showReceipt("")}
          >
            <X />
          </button>
        </div>
      )}
    </>
  );
}
