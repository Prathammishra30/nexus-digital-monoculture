import Head from "next/head";
import { useState, useEffect, useRef } from "react";
import {
  LayoutDashboard,
  Network,
  Unplug,
  BrainCircuit,
  ShieldCheck,
  ScanEye,
  Cpu,
  ChartNoAxesCombined,
  Files,
  Database,
  ChevronRight,
  Play,
  Activity,
  PanelLeft,
  RotateCcw,
  X,
  ArrowRight,
  ArrowLeft,
  LoaderCircle,
  Fingerprint,
  Building2,
  GitCompare,
} from "lucide-react";
import {
  workspace,
  compare,
  message,
  targets,
  type Run,
  type Experiment,
  type Simulation,
  type Envelope,
  type Workspace,
  type Mitigation,
} from "../services/api";
import { Overview, Synapse, Backup, Kill, Tag } from "../components/Visual";
import {
  Cases,
  Reflection,
  Oracle,
  outageQ,
  faults,
} from "../components/Intelligence";
import { Risk, Reports, Sources } from "../components/Governance";
const groups = [
  {
    name: "Observatory",
    items: [
      ["Overview", LayoutDashboard],
      ["Synapse", Network],
      ["Kill Switch", Unplug],
      ["Mitigation", GitCompare],
    ],
  },
  {
    name: "Intelligence",
    items: [
      ["Cortex", BrainCircuit],
      ["Aegis", ShieldCheck],
      ["Mirror", ScanEye],
      ["Oracle", Cpu],
    ],
  },
  {
    name: "Governance",
    items: [
      ["Risk Analysis", ChartNoAxesCombined],
      ["Reports", Files],
      ["Data Sources", Database],
    ],
  },
] as const;
const steps = [
  "Overview",
  "Synapse",
  "Kill Switch",
  "Kill Switch",
  "Cortex",
  "Aegis",
  "Mitigation",
  "Mirror",
  "Oracle",
];
const guide = [
  "Review the synthetic register",
  "Inspect Shared TSP C",
  "Review the failure target",
  "Inspect modeled impact",
  "Review the investigation",
  "Check supporting evidence",
  "Compare the separate UPI fixture",
  "Inspect controlled fallback",
  "Review the neural decision",
];
const available = (page: string) =>
  groups.find((g) => g.items.some(([n]) => n === page));
export default function Home() {
  const [page, show] = useState("Overview"),
    [compact, toggle] = useState(false);
  const [w, put] = useState<Workspace>(),
    [selected, select] = useState(""),
    [sim, setSim] = useState<Envelope<Simulation>>();
  const [mitigation, setM] = useState<Mitigation>(),
    [run, setRun] = useState<Run>(),
    [experiment, setExp] = useState<Experiment>();
  const [demo, stage] = useState(-1),
    [busy, loading] = useState(true),
    [error, fail] = useState(""),
    [online, connect] = useState(false);
  const active = useRef<AbortController | null>(null);
  const start = (fn: (s: AbortSignal) => Promise<void>) => {
    if (active.current) return;
    const c = new AbortController();
    active.current = c;
    fail("");
    loading(true);
    fn(c.signal)
      .then(() => {
        if (!c.signal.aborted) connect(true);
      })
      .catch((e) => {
        if (!c.signal.aborted) {
          fail(message(e));
          if (/^Backend unavailable|^Request timed out/.test(message(e)))
            connect(false);
        }
      })
      .finally(() => {
        if (active.current === c) {
          active.current = null;
          loading(false);
        }
      });
  };
  function navigate(next: string) {
    show(next);
    window.scrollTo(0, 0);
    history.replaceState(null, "", "#" + encodeURIComponent(next));
  }
  function go(next: string) {
    if (busy && !w) return;
    active.current?.abort();
    active.current = null;
    loading(false);
    fail("");
    stage(-1);
    navigate(next);
  }
  function boot(file?: File, guided = false) {
    start(async (s) => {
      const next = await workspace(s, file);
      if (s.aborted) return;
      put(next);
      select(next.target);
      setSim(undefined);
      setM(undefined);
      setRun(undefined);
      setExp(undefined);
      stage(guided ? 0 : -1);
      if (guided) navigate(steps[0]);
    });
  }
  useEffect(() => {
    const route = location.hash.slice(1).replaceAll("%20", " ");
    if (available(route)) show(route);
    boot();
    const heartbeat = setInterval(() => {
      if (!document.hidden && !active.current)
        import("../services/api")
          .then(({ Client }) =>
            new Client().request(
              "/system/capabilities",
              AbortSignal.timeout(5000),
            ),
          )
          .then(() => connect(true))
          .catch(() => connect(false));
    }, 30000);
    return () => {
      clearInterval(heartbeat);
      active.current?.abort();
      active.current = null;
    };
  }, []);
  const target =
    w && targets(w.graph).some((t) => t.node_id === selected)
      ? selected
      : w?.target || "";
  function pick(id: string) {
    if (busy) return;
    if (id !== selected) {
      setSim(undefined);
      stage(-1);
    }
    select(id);
  }
  async function kill(s: AbortSignal, h: number, id = target) {
    const result = await w!.api.read<Simulation>("/simulate/kill", s, {
      failed_dependency_ids: [id],
      duration_hours: h,
      snapshot_hash: w!.graph.snapshot_hash,
    });
    if (
      result.findings.failed_dependency_ids?.[0] !== id ||
      !result.simulation_id ||
      !Array.isArray(result.findings.dependency_paths) ||
      !Array.isArray(result.findings.affected_institution_ids) ||
      !Array.isArray(result.findings.indeterminate_service_instance_ids) ||
      !Number.isFinite(result.findings.criticality_weighted_impact)
    )
      throw Error("Invalid simulation response.");
    if (!s.aborted) setSim(result);
  }
  async function ask(s: AbortSignal, q: string) {
    const r = await w!.api.request<Run>("/intelligence/investigate", s, {
      question: q,
    });
    if (
      !r.investigation_id ||
      r.snapshot_hash !== w!.graph.snapshot_hash ||
      !Array.isArray(r.events)
    )
      throw Error("Invalid investigation response.");
    if (!s.aborted) setRun(r);
  }
  async function trial(s: AbortSignal, id: string) {
    if (!faults.includes(id)) throw Error("Invalid experiment");
    const exp = await w!.api.request<Experiment>(
      "/mirror/experiments/" + id + "/run",
      s,
      {},
    );
    if (exp.experiment_id !== id || !exp.comparison)
      throw Error("Invalid experiment response.");
    if (!s.aborted) setExp(exp);
  }
  async function backup(s: AbortSignal) {
    const m = await compare(s);
    if (!s.aborted) setM(m);
  }
  function advance(i: number) {
    if (i >= steps.length) {
      stage(-1);
      return;
    }
    start(async (s) => {
      if (i === 1 || i === 2) {
        select(w!.target);
        setSim(undefined);
      }
      if (i === 3) {
        select(w!.target);
        if (
          sim?.findings.failed_dependency_ids[0] !== w!.target ||
          sim.findings.duration_hours !== 12
        )
          await kill(s, 12, w!.target);
      }
      if (i === 4 && !run) await ask(s, outageQ);
      if (i === 6 && !mitigation) await backup(s);
      if (i === 7 && experiment?.experiment_id !== faults[0])
        await trial(s, faults[0]);
      if (!s.aborted) {
        stage(i);
        navigate(steps[i]);
      }
    });
  }
  const group = available(page);
  const pairs = run?.findings.oracle;
  return (
    <div className={compact ? "shell compact" : "shell"}>
      <Head>
        <link rel="icon" href="/nexus.svg" />
        <title>{page + " · NEXUS Observatory"}</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>
      <a className="skip" href="#content">
        Skip navigation
      </a>
      <aside>
        <div className="brand">
          <svg viewBox="0 0 44 44" fill="none" aria-hidden>
            <path
              fill="#38daee"
              d="M3 35V10l7-4 24 22v-9l7-5v21l-7 4L10 17v13z"
            />
            <path
              fill="#799aff"
              d="m16 7 7-4 9 8 9-5v5l-10 7zM3 39l10-7v-9l14 14-7 4-6-6-11 7z"
            />
          </svg>
          <span>NEXUS</span>
        </div>
        <nav>
          {groups.map((g) => (
            <div key={g.name}>
              <h3>{g.name}</h3>
              {g.items.map(([n, Icon]) => (
                <button
                  key={n}
                  title={n}
                  aria-label={n}
                  aria-current={page === n ? "page" : undefined}
                  onClick={() => go(n)}
                >
                  <Icon />
                  <span>{n}</span>
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="runtime" data-online={online}>
          <Activity />
          <div>
            <b>
              {online
                ? "API connected"
                : busy
                  ? "Connecting"
                  : "API unavailable"}
            </b>
            <small>
              {run?.mode.replaceAll("_", " ") || "No execution yet"}
            </small>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <div className="top">
          <button
            className="plain"
            aria-label="Toggle navigation"
            onClick={() => toggle(!compact)}
          >
            <PanelLeft />
          </button>
          <span className="crumb">
            {group?.name} <ChevronRight /> <b>{page}</b>
          </span>
          <div className="context">
            <button
              className="plain dataset"
              onClick={() => go("Data Sources")}
            >
              <Building2 />
              {w?.dataset === "register-v1"
                ? "Co-operative banks"
                : w
                  ? "Uploaded register"
                  : "No dataset"}
            </button>
            {w && (
              <>
                <Tag tone="purple">
                  {w.classification === "SYNTHETIC"
                    ? "SYNTHETIC"
                    : "UNVERIFIED"}
                </Tag>
                <span className="hash" title={w.graph.snapshot_hash}>
                  <Fingerprint />
                  {w.graph.snapshot_hash.slice(0, 8)}
                </span>
              </>
            )}
            <button
              className="demo"
              disabled={busy}
              onClick={() => boot(undefined, true)}
            >
              <Play />
              Demo Mode
            </button>
          </div>
        </div>
        <main id="content" aria-busy={busy}>
          {demo >= 0 && (
            <div className="guide">
              <Tag tone="purple">
                {demo + 1} / {steps.length}
              </Tag>
              <b>{guide[demo]}</b>
              <button
                disabled={busy || !demo}
                onClick={() => advance(demo - 1)}
              >
                <ArrowLeft />
                Back
              </button>
              <button
                disabled={busy}
                className="primary"
                onClick={() => advance(demo + 1)}
              >
                {demo === steps.length - 1 ? "Finish" : "Next"}
                <ArrowRight />
              </button>
              <button disabled={busy} onClick={() => boot(undefined, true)}>
                <RotateCcw />
                Reset demo
              </button>
              <button onClick={() => go(page)}>
                <X />
                Exit
              </button>
            </div>
          )}
          {busy && (
            <div role="status" className="progress">
              <LoaderCircle /> {w ? "Running request…" : "Loading workspace…"}
            </div>
          )}
          {(error || (!online && w && !busy)) && (
            <div role="alert" className="notice red">
              {error || "Backend unavailable. Showing retained results."}{" "}
              <button onClick={() => boot()}>New session</button>
            </div>
          )}
          {w && (
            <div
              className="stack"
              key={w.dataset + w.graph.snapshot_hash + page}
            >
              {page === "Overview" && (
                <Overview w={w} go={go} pick={pick} last={run?.status} />
              )}
              {page === "Synapse" && (
                <Synapse g={w.graph} id={selected} go={go} pick={pick} />
              )}
              {page === "Kill Switch" && (
                <Kill
                  g={w.graph}
                  id={target}
                  result={sim}
                  go={go}
                  pick={pick}
                  run={(h) => {
                    stage(-1);
                    start((s) => kill(s, h));
                  }}
                  busy={busy}
                  reset={() => setSim(undefined)}
                />
              )}
              {page === "Mitigation" && (
                <Backup
                  m={mitigation}
                  busy={busy}
                  run={() => start(backup)}
                  go={go}
                />
              )}
              {(page === "Cortex" || page === "Aegis") && (
                <Cases
                  w={w}
                  go={go}
                  aegis={page === "Aegis"}
                  r={run}
                  busy={busy}
                  ask={(q) => {
                    stage(-1);
                    start((s) => ask(s, q));
                  }}
                />
              )}
              {page === "Mirror" && (
                <Reflection
                  w={w}
                  exp={experiment}
                  run={(id) => {
                    stage(-1);
                    start((s) => trial(s, id));
                  }}
                  busy={busy}
                />
              )}
              {page === "Oracle" && (
                <Oracle
                  w={w}
                  busy={busy}
                  pairs={pairs}
                  run={() =>
                    start(async (s) => {
                      const r = await w.api.request<Run>(
                        "/oracle/investigate",
                        s,
                        {},
                      );
                      if (
                        r.snapshot_hash !== w.graph.snapshot_hash ||
                        !r.findings?.oracle
                      )
                        throw Error("Pair search incomplete.");
                      if (!s.aborted) setRun(r);
                    })
                  }
                />
              )}
              {page === "Risk Analysis" && <Risk w={w} go={go} pairs={pairs} />}
              {page === "Reports" && (
                <Reports
                  w={w}
                  sim={sim}
                  m={mitigation}
                  go={go}
                  busy={busy}
                  download={start}
                />
              )}
              {page === "Data Sources" && (
                <Sources w={w} load={boot} busy={busy} />
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
