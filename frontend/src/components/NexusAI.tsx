import { useEffect, useRef, useState } from "react";
import { ArrowUp, X } from "lucide-react";
import { prepare, resolvePiece, type Memory } from "../services/planner";
import { perform } from "../services/perform";
import { describeManifest } from "../services/agentTools";
import {
  message,
  nameOf,
  type Workspace,
  type Simulation,
  type Envelope,
  type Run,
} from "../services/api";

type Props = {
  selected: string;
  backup: (signal: AbortSignal) => Promise<void>;
  trial: (signal: AbortSignal, id?: string) => Promise<void>;
  w?: Workspace;
  views: string[];
  page: string;
  guided: boolean;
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
const reviewServer =
  process.env.NODE_ENV === "development" &&
  process.env.NEXT_PUBLIC_LOCAL_REVIEW === "1";
type Entry = { tool: string; outcome: string; elapsed: number };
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
  selected,
  backup,
  trial,
  investigate,
  page,
  guided,
}: Props) {
  const memory = useRef<Memory>({ tools: [] });
  const lastFocus = useRef<{ id: string; source: string } | undefined>(
    undefined,
  );
  const [events, log] = useState<Entry[]>([]);
  const [history, remember] = useState<Entry[]>([]);
  const [retry, setRetry] = useState("");
  const current = useRef({ name: "", start: 0 });
  function startStep(name: string) {
    current.current = { name, start: performance.now() };
    setTrace("Running " + name + "…");
  }
  function endStep(outcome: string) {
    const { name, start } = current.current;
    if (!name) return;
    current.current.name = "";
    const entry = {
      tool: name,
      outcome: outcome.split("\n")[0].slice(0, 180),
      elapsed: Math.round(performance.now() - start),
    };
    log((list) => [...list, entry]);
    if (name !== "Plan") remember((list) => [...list, entry].slice(-10));
  }
  const [manifest, setManifest] = useState(false);

  const developmentReview = reviewServer && !guided;
  const dialog = useRef<HTMLDialogElement>(null),
    field = useRef<HTMLInputElement>(null),
    active = useRef<AbortController | null>(null);
  const [phase, setPhase] = useState<Phase>("idle"),
    [result, setResult] = useState(""),
    [trace, setTrace] = useState(""),
    [input, setInput] = useState("");
  const [receipt, showReceipt] = useState("");
  useEffect(() => {
    if (receipt && (receipt !== page || (receipt === "Kill Switch" && !sim)))
      showReceipt("");
  }, [page, receipt, sim]);
  const [ticket, setTicket] = useState("");
  const [approving, setApproving] = useState(false);
  async function approve() {
    if (!developmentReview || !ticket || approving) return;
    setApproving(true);
    setPhase("acting");
    setTrace("Approved → apply reviewed change → test");
    setTicket("");
    try {
      const reply = await fetch("/__review/approve", {
        method: "POST",
        headers: { "X-Review": ticket },
        redirect: "error",
        credentials: "omit",
        signal: AbortSignal.timeout(40000),
      });
      const data = await reply.json();
      setResult(data.message);
    } catch {
      setResult("Outcome unknown. Check git diff before retrying.");
    } finally {
      setApproving(false);
      setPhase("done");
    }
  }
  const running = phase === "thinking" || phase === "acting";
  function open(prefix = "") {
    if (!dialog.current || document.querySelector("dialog[open]")) return;
    if (prefix) setInput(prefix);
    dialog.current.showModal();
    field.current?.focus();
    if (!prefix) field.current?.select();
  }
  useEffect(() => {
    if (w && new URLSearchParams(location.search).get("assistant") === "open") {
      const url = new URL(location.href);
      url.searchParams.delete("assistant");
      window.history.replaceState(window.history.state, "", url);
      open();
    }
  }, [w]);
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
    const close = () => dialog.current?.close();
    window.addEventListener("popstate", close);
    document.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("popstate", close);
      document.removeEventListener("keydown", key);
      active.current?.abort();
    };
  }, []);
  function cancel() {
    setTicket("");
    if (active.current) {
      endStep("Stopped by you");
      active.current.abort();
      active.current = null;
      setPhase("idle");
      setTrace("Cancelled");
      setResult("");
    }
  }
  async function execute(raw: string) {
    if (busy || approving || active.current || !raw.trim()) return;
    setTicket("");
    const c = new AbortController();
    active.current = c;
    const s = AbortSignal.any([c.signal, AbortSignal.timeout(30000)]);
    setManifest(false);
    log([]);
    setRetry("");
    setPhase("thinking");
    setTrace("Checking scope and planning");
    setResult("");
    showReceipt("");
    let mode = "Offline",
      action = "Policy check";
    function finish(text: string, view?: string) {
      if (c.signal.aborted) return;
      active.current = null;
      setResult(text);
      setTrace(mode + " · " + action);
      setPhase("done");
      if (view) {
        showReceipt(view);
        dialog.current?.close();
      }
    }
    try {
      if (
        developmentReview &&
        /^(?:nexus, *)?propose[ _]fix$/i.test(raw.trim())
      ) {
        action = "Review local documentation diff";
        const code = window.prompt(
          "Enter the private code from npm run review. Never use an API key.",
        );
        if (!code) return finish("Preview cancelled.");
        const reply = await fetch("/__review/preview", {
          method: "POST",
          headers: { "X-Review": code },
          redirect: "error",
          credentials: "omit",
          signal: s,
        });
        const data = await reply.json();
        if (!reply.ok || !data.ticket || !data.diff)
          return finish(
            "No approved proposal. Check the development session and feature branch.",
          );
        if (!s.aborted) setTicket(data.ticket);
        return finish(
          "Branch " +
            data.branch +
            " · Documentation only. Approval expires in 60 seconds. Apply and run frontend unit tests, restoring the file on failure.\n\n" +
            data.diff,
        );
      }
      if (!w) return finish("No active workspace. Start a new session.");
      startStep("Plan");
      if (
        !/propose|delete|end session|sample|secret|password|token|key|\.env|[\w-]{32,}/i.test(
          raw,
        )
      )
        setRetry(raw);
      const focus =
        lastFocus.current?.source === selected
          ? lastFocus.current.id
          : selected;
      let request = await prepare(
        raw,
        w,
        page,
        views,
        focus,
        memory.current,
        s,
      );
      s.throwIfAborted();
      mode = request.mode;
      endStep(mode + " · " + request.pieces.length + " actions");
      if (request.blocked) {
        setInput("");
        setRetry("");
        return finish(
          "Refused. KILL · Private data, shell commands and destructive instructions are blocked.",
        );
      }
      const runtime = {
        w,
        selected: focus,
        sim,
        signal: s,
        openView,
        simulate,
        investigate,
        backup,
        trial,
      };
      const completed: string[] = [];
      let view: string | undefined;
      let response = "";
      memory.current.pending = undefined;
      setPhase("acting");
      const queue = [...request.pieces];
      let replans = 0;
      while (queue.length) {
        if (completed.length >= 5) throw Error("Step limit reached.");
        const piece = queue.shift()!;
        s.throwIfAborted();
        const tool = resolvePiece(piece, w, views, runtime.selected);
        action = tool.tool;
        startStep(tool.tool === "control" ? tool.control : action);
        setTrace(mode + " · Running " + action);
        await new Promise((r) => requestAnimationFrame(r));
        s.throwIfAborted();
        const outcome = await perform(tool, runtime);
        s.throwIfAborted();
        response = outcome.text;
        endStep(response);
        if (["summary", "search", "filter"].includes(action))
          lastFocus.current = { id: runtime.selected, source: selected };
        if (["highlight", "fail", "bank"].includes(action))
          lastFocus.current = undefined;
        completed.push(action);
        if (outcome.manifest) setManifest(true);
        if (outcome.stop) {
          if (
            tool.tool === "answer" &&
            /^(?:fail|highlight|simulate)\b/i.test(piece.q)
          )
            memory.current.pending = /highlight/i.test(piece.q)
              ? "highlight"
              : "fail";
          view = undefined;
          break;
        }
        view = outcome.view;
        if (
          ![
            "result",
            "experiment",
            "disclose",
            "select_option",
            "bank",
            "provider_search",
            "provider_type",
            "answer",
            "control",
            "sample",
            "sample_csv",
            "report_json",
            "end",
          ].includes(action)
        ) {
          memory.current.tools = [...memory.current.tools, action].slice(-6);
        }
        if (!queue.length && request.more) {
          if (++replans > 2 || completed.length >= 5)
            throw Error("Plan limit reached.");
          startStep("Check result");
          const observed =
            outcome.observed ||
            (action === "fail" ? "simulation_ready" : "checked");
          request = await prepare(
            raw,
            w,
            view || page,
            views,
            runtime.selected,
            memory.current,
            s,
            observed,
          );
          s.throwIfAborted();
          mode = request.mode;
          endStep(mode + " · " + observed);
          if (mode === "Offline mode" || request.blocked) {
            response +=
              " Offline mode. Ask for the remaining action separately.";
            break;
          }
          if (request.pieces.some((p) => p.proposal?.tool === action))
            throw Error("Repeated action blocked.");
          queue.push(...request.pieces);
        }
        if (request.pieces.length > 1)
          await new Promise((r) => requestAnimationFrame(r));
      }
      action = completed.join(" → ");
      finish(response, view);
    } catch (e) {
      if (c.signal.aborted) return;
      endStep(s.aborted ? "Timed out" : "Failed");
      if (s.aborted) {
        active.current = null;
        setPhase("done");
        setTrace("Stopped");
        setResult("FIX · Time limit reached. Check the last completed step.");
        return;
      }
      finish("FIX · " + message(e) + " No further steps were run.");
    }
  }
  const primary = sim
    ? ["Compare backup", "Now show that one"]
    : page === "Synapse" && selected
      ? ["Fail it", "Focus neighborhood"]
      : page === "Reports"
        ? ["Generate a report", "Risk summary"]
        : ["Risk summary", "Explain the graph"];
  const more = [
    "Explain the graph",
    "What is broken",
    "Fail the biggest vendor",
    "Generate a report",
    "Investigate largest exposure",
    ...(developmentReview ? ["Propose fix"] : []),
  ].filter((q) => !primary.includes(q));
  function suggestion(q: string) {
    return (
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
    );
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
        onKeyDown={(e) => {
          if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
            e.preventDefault();
            dialog.current?.close();
          }
          e.stopPropagation();
        }}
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
          {w?.classification || "No workspace"} · {page}
          {w && selected && <> · {nameOf(w.graph, selected)}</>}
          <br />
          Use fictional requests only. Configured providers can receive your
          question.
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
            placeholder="Try “Risk summary”"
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
          {running && !approving && (
            <button type="button" onClick={cancel}>
              Stop
            </button>
          )}
          {!running && retry && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void execute(retry)}
            >
              Retry
            </button>
          )}
          {primary.map(suggestion)}
          <details className="morePrompts">
            <summary>More actions</summary>
            <div className="chips">{more.map(suggestion)}</div>
          </details>
        </div>
        <div role="status">
          {trace && <small>{trace}</small>}
          {events.length > 0 && (
            <ol className="agentEvents" aria-label="Live tool results">
              {events.map((entry, i) => (
                <li key={i}>
                  <strong>{entry.tool}</strong>
                  <span>{entry.outcome}</span>
                  <small>{entry.elapsed} ms</small>
                </li>
              ))}
            </ol>
          )}
          {result && <p className="aiResult">{result}</p>}
          {result.split("\n").map((line, i) => {
            const match = line.match(
              /^(?:Refused\. )?(KILL|FIX|MANAGE) · (.+)$/,
            );
            return match ? (
              <span key={i} className="agentFinding" data-level={match[1]}>
                <strong>{match[1]}</strong> {match[2]}
              </span>
            ) : null;
          })}
        </div>
        {history.length > 0 && (
          <details className="agentHistory">
            <summary>Recent actions · this session</summary>
            {history.map((entry, i) => (
              <p key={i}>
                <b>{entry.tool}</b> · {entry.outcome}
              </p>
            ))}
          </details>
        )}
        {manifest && (
          <label>
            Local package.json
            <input
              type="file"
              accept=".json"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                if (file.name !== "package.json" || file.size > 65536) {
                  setResult("Choose package.json up to 64 KiB.");
                  return;
                }
                try {
                  setResult(describeManifest(await file.text()));
                } catch {
                  setResult("Invalid package.json dependency maps.");
                }
              }}
            />
          </label>
        )}
        {developmentReview && ticket && (
          <button disabled={approving} onClick={approve}>
            Approve
          </button>
        )}
      </dialog>
      {receipt === page && (
        <div className="aiReceipt" role="status">
          <small>
            {trace} · {events.reduce((n, x) => n + x.elapsed, 0)} ms · Reopen
            Nexus AI for steps
          </small>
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
