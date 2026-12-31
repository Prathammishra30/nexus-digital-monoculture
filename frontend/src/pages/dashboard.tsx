import { ThemeSwitch, Wordmark } from "../components/Brand";
import { RegisterInfo } from "../components/RegisterInfo";
import { NexusAI } from "../components/NexusAI";
import { useNavigationMotion } from "../components/Motion";
import type { ReviewState } from "../components/Review";
import Head from "next/head";
import { useState, useEffect, useRef } from "react";
import {
  LayoutDashboard,
  Bell,
  Menu,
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
  GitCompare,
} from "lucide-react";
import {
  workspace,
  hostedGuest,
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
import { accountsEnabled } from "../services/api";
import { AccountAction, AccountGate } from "../components/AccountGate";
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
const screenOrder: string[] = groups.flatMap((group) =>
  group.items.map((item) => item[0]),
);
const fullSteps = [
  "Overview",
  "Synapse",
  "Kill Switch",
  "Kill Switch",
  "Mitigation",
  "Cortex",
  "Aegis",
  "Mirror",
  "Reports",
];
const fullGuide = [
  "Review the synthetic register",
  "Inspect Shared TSP C",
  "Review the failure target",
  "Inspect modeled impact",
  "Compare the separate UPI fixture",
  "Review the investigation",
  "Check supporting evidence",
  "Inspect controlled fallback",
  "Read the executive report",
];
const identityViews = new Set(["Cortex", "Aegis", "Mirror", "Oracle"]);
const guestSteps = fullSteps.filter((view) => !identityViews.has(view));
const guestGuide = fullGuide.filter((_, i) => !identityViews.has(fullSteps[i]));
const available = (page: string) =>
  groups.find((g) => g.items.some(([n]) => n === page));
export default function Home() {
  if (!accountsEnabled) return <Workspace account={null} />;
  return (
    <AccountGate>
      {(account) => <Workspace key={account ?? "guest"} account={account} />}
    </AccountGate>
  );
}

function Workspace({ account }: { account: string | null }) {
  const [page, show] = useState("Overview"),
    [compact, toggle] = useState(false);
  const [w, put] = useState<Workspace>(),
    [selected, select] = useState(""),
    [sim, setSim] = useState<Envelope<Simulation>>();
  const [mitigation, setM] = useState<Mitigation>(),
    [run, setRun] = useState<Run>(),
    [experiment, setExp] = useState<Experiment>();
  const steps = w?.publicDemo ? guestSteps : fullSteps;
  const guide = w?.publicDemo ? guestGuide : fullGuide;
  const restricted = w?.publicDemo && identityViews.has(page);
  const [demo, stage] = useState(-1),
    [busy, loading] = useState(true),
    [error, fail] = useState(""),
    [online, connect] = useState(false);
  const [mobile, setMobile] = useState(false),
    [speed, pace] = useState(1),
    [notice, notify] = useState(""),
    [generation, newSession] = useState(0);
  const [review, saveReview] = useState<ReviewState>();
  useNavigationMotion(screenOrder.indexOf(page), demo);
  const drawer = useRef<HTMLDialogElement>(null),
    menu = useRef<HTMLButtonElement>(null);
  const initialSample = useRef<number | null>(null);
  const active = useRef<AbortController | null>(null);
  const start = (fn: (s: AbortSignal) => Promise<unknown>) => {
    if (active.current) return;
    const c = new AbortController();
    active.current = c;
    notify("");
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
    drawer.current?.close();
    show(next);
    document.getElementById("content")?.focus({ preventScroll: true });
    if (location.hash !== "#" + encodeURIComponent(next))
      history.replaceState(
        { ...history.state, nexusY: window.scrollY },
        "",
        location.href,
      );
    window.scrollTo(0, 0);
    if (location.hash !== "#" + encodeURIComponent(next))
      history.pushState(
        { ...history.state, nexusY: 0 },
        "",
        "#" + encodeURIComponent(next),
      );
  }
  function go(next: string) {
    initialSample.current = null;
    if (busy && !w) return;
    notify("");
    active.current?.abort();
    active.current = null;
    loading(false);
    fail("");
    stage(-1);
    navigate(next);
  }
  function logout() {
    if (!w || active.current) return;
    start(async (signal) => {
      const results = await Promise.allSettled([
        w.api.revoke(),
        mitigation?.api.revoke(),
      ]);
      if (results.some((r) => r.status === "rejected"))
        throw Error(
          "Deletion incomplete. Retry End session or wait for expiry.",
        );
      if (signal.aborted) return;
      saveReview(undefined);
      put(undefined);
      select("");
      setSim(undefined);
      setRun(undefined);
      setM(undefined);
      setExp(undefined);
      stage(-1);
      navigate("Overview");
      notify("Session ended. Server access revoked.");
    });
  }
  function boot(file?: File, guided = false) {
    start(async (s) => {
      const next = await workspace(s, file);
      if (s.aborted) return;
      initialSample.current = !file && !guided ? performance.now() : null;
      put(next);
      saveReview(undefined);
      newSession((n) => n + 1);
      if (!guided && w)
        notify(
          file
            ? "Register loaded. Review the new snapshot."
            : "Synthetic sample loaded in a fresh session.",
        );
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
    const responsive = matchMedia("(max-width: 950px), (max-height: 679px)");
    const adapt = () => {
      drawer.current?.close();
      setMobile(responsive.matches);
    };
    adapt();
    responsive.addEventListener("change", adapt);
    function route() {
      let key = "";
      try {
        key = decodeURIComponent(location.hash.slice(1)) || "Overview";
      } catch {
        key = "Missing";
      }
      show(available(key) ? key : "Missing");
    }
    function restore() {
      initialSample.current = null;
      drawer.current?.close();
      if (document.getElementById("content")?.dataset.loaded === "true") {
        active.current?.abort();
        active.current = null;
        loading(false);
        fail("");
        notify("");
      }
      stage(-1);
      route();
      const target = history.state?.nexusY ?? 0;
      requestAnimationFrame(() => {
        document.getElementById("content")?.focus({ preventScroll: true });
        window.scrollTo(0, target);
      });
    }
    route();
    window.addEventListener("popstate", restore);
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
      window.removeEventListener("popstate", restore);
      responsive.removeEventListener("change", adapt);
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
    return result;
  }
  async function ask(s: AbortSignal, q: string) {
    if (w?.publicDemo)
      throw Error("Investigations require an authorized workspace.");
    const r = await w!.api.request<Run>("/intelligence/investigate", s, {
      question: q,
    });
    if (
      !r.investigation_id ||
      r.snapshot_hash !== w!.graph.snapshot_hash ||
      !Array.isArray(r.events)
    )
      throw Error("Invalid investigation response.");
    if (!s.aborted) setRun({ ...r, question: q });
    return r;
  }
  async function trial(s: AbortSignal, id: string) {
    if (w?.publicDemo)
      throw Error("Experiments require an authorized workspace.");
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
      if (steps[i] === "Cortex" && !run) await ask(s, outageQ);
      if (i === 4 && !mitigation) await backup(s);
      if (steps[i] === "Mirror" && experiment?.experiment_id !== faults[0])
        await trial(s, faults[0]);
      if (!s.aborted) {
        stage(i);
        navigate(steps[i]);
      }
    });
  }
  useEffect(() => {
    if (demo < 0) return;
    function shortcut(e: KeyboardEvent) {
      if (
        busy ||
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        document.querySelector("dialog[open]") ||
        (e.target as Element).closest("input,textarea,select,[contenteditable]")
      )
        return;
      if (e.key === "ArrowRight") advance(demo + 1);
      if (e.key === "ArrowLeft" && demo > 0) advance(demo - 1);
      if (
        !e.defaultPrevented &&
        e.key === "Escape" &&
        !document.fullscreenElement
      )
        go(page);
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  });
  function follow(event: React.MouseEvent<HTMLAnchorElement>, view: string) {
    if (event.altKey || event.ctrlKey || event.shiftKey || event.metaKey)
      return;
    event.preventDefault();
    go(view);
  }
  const navigation = (
    <aside>
      <button
        className="brand"
        aria-label="NEXUS workspace overview"
        title="NEXUS workspace overview"
        onClick={() => go("Overview")}
      >
        <Wordmark />
      </button>
      <a
        className="backToHome"
        href="/"
        aria-label="Back to home"
        title="Back to home"
      >
        <ArrowLeft aria-hidden="true" />
        <span>Back to home</span>
      </a>
      {accountsEnabled && <AccountAction account={account} />}
      <nav aria-label="Workspace">
        {groups.map((g) => (
          <div key={g.name}>
            <div className="group">{g.name}</div>
            {g.items.map(([n, Icon]) => (
              <a
                href={"#" + encodeURIComponent(n)}
                key={n}
                title={n}
                aria-label={n}
                aria-current={page === n ? "page" : undefined}
                onClick={(e) => follow(e, n)}
              >
                <Icon />
                <span>{n}</span>
              </a>
            ))}
          </div>
        ))}
      </nav>
      <div className="runtime" data-online={online}>
        <Activity />
        <div>
          <b>
            {online ? "API connected" : busy ? "Connecting" : "API unavailable"}
          </b>
          <small>
            {run?.mode.replaceAll("_", " ") ||
              w?.provider ||
              "No execution yet"}
          </small>
        </div>
      </div>
    </aside>
  );
  const group = available(page);
  const pairs = run?.findings.oracle;
  return (
    <div
      className={compact && !mobile ? "shell compact" : "shell"}
      data-view={page}
      data-recording={demo >= 0}
    >
      <Head>
        <meta
          name="description"
          content={
            page +
            " · Explore modeled bank dependencies, outages and resilience evidence."
          }
        />
        <meta name="robots" content="noindex,nofollow" />

        <meta property="og:title" content="NEXUS Observatory" />
        <link rel="apple-touch-icon" href="/nexus.svg" />
        <link rel="icon" href="/nexus.svg" />
        <title>{page + " · NEXUS Observatory"}</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>
      <a
        className="skip"
        href="#content"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById("content")?.focus();
        }}
      >
        Skip navigation
      </a>
      {!mobile && navigation}
      <dialog
        ref={drawer}
        aria-label="Navigation"
        onClick={(e) => {
          if (e.target === e.currentTarget) drawer.current?.close();
        }}
        onClose={() => menu.current?.focus()}
      >
        <div>
          <button
            className="close"
            aria-label="Close navigation"
            onClick={() => drawer.current?.close()}
          >
            <X />
          </button>
          {mobile && navigation}
        </div>
      </dialog>
      <div className="workspace">
        <div className="top">
          <button
            className="plain navToggle"
            ref={menu}
            aria-label={mobile ? "Open navigation" : "Toggle navigation"}
            aria-haspopup={mobile ? "dialog" : undefined}
            aria-expanded={mobile ? undefined : !compact}
            onClick={() =>
              mobile ? drawer.current?.showModal() : toggle(!compact)
            }
          >
            {mobile ? (
              <Menu />
            ) : (
              <>
                <PanelLeft />
                <span aria-hidden>Navigation</span>
              </>
            )}
          </button>
          <span className="crumb">
            {group?.name} <ChevronRight /> <b>{page}</b>
          </span>
          <div className="context">
            <NexusAI
              guided={demo >= 0}
              key={String(generation) + !!w}
              w={w}
              page={page}
              views={screenOrder}
              sim={sim}
              busy={busy}
              selected={selected}
              backup={backup}
              trial={(s, id) => trial(s, id || faults[0])}
              simulate={kill}
              investigate={ask}
              openView={(view, id) => {
                if (id && view === "Kill Switch") select(id);
                else if (id) pick(id);
                go(view);
              }}
            />
            <ThemeSwitch />
            <details
              className="alerts"
              onBlur={(e) => {
                if (!e.currentTarget.contains(e.relatedTarget))
                  e.currentTarget.open = false;
              }}
              onKeyDown={(e) => {
                if (e.key === "Escape") {
                  e.currentTarget.open = false;
                  e.currentTarget.querySelector("summary")?.focus();
                }
              }}
            >
              <summary
                aria-label="Session notifications"
                title="Session notifications"
              >
                <Bell />
                {(error || !online || notice) && <i />}
              </summary>
              <section>
                <h2>Session notifications</h2>
                <p>
                  {error ||
                    (!online
                      ? "The API is unavailable. Retry when connected."
                      : notice || "No new session messages.")}
                </p>
                {w && (
                  <p>
                    {
                      w.graph.edges.filter(
                        (edge) => edge.verification_status !== "VERIFIED",
                      ).length
                    }{" "}
                    links lack verification. Check Synapse before relying on the
                    model.
                  </p>
                )}
              </section>
            </details>
            {w ? (
              <RegisterInfo key={generation} w={w} go={go} />
            ) : (
              <button
                className="plain dataset"
                onClick={() => go("Data Sources")}
              >
                No dataset
              </button>
            )}
            {demo < 0 && (
              <button
                className="demo"
                disabled={busy}
                onClick={() => {
                  if (
                    w &&
                    online &&
                    !error &&
                    page === "Overview" &&
                    initialSample.current !== null &&
                    performance.now() - initialSample.current < 30000
                  ) {
                    initialSample.current = null;
                    select(w.target);
                    stage(0);
                    saveReview(undefined);
                    newSession((n) => n + 1);
                    navigate("Overview");
                    return;
                  }
                  if (
                    !w ||
                    w.dataset === "register-v1" ||
                    confirm("Replace this workspace with the synthetic tour?")
                  )
                    boot(undefined, true);
                }}
              >
                <Play />
                Demo Mode
              </button>
            )}
          </div>
        </div>
        <main id="content" tabIndex={-1} data-loaded={!!w} aria-busy={busy}>
          {demo >= 0 && (
            <div className="guide">
              <Tag tone="purple">
                {demo + 1} / {steps.length}
              </Tag>
              <b>{guide[demo]}</b>
              <select
                aria-label="Playback speed"
                value={speed}
                onChange={(e) => pace(Number(e.target.value))}
              >
                {[0.5, 1, 1.5].map((n) => (
                  <option key={n} value={n}>
                    {n}×
                  </option>
                ))}
              </select>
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
              <LoaderCircle />
              {w ? "Running request…" : "Loading workspace…"}
            </div>
          )}
          {busy && !w && hostedGuest && (
            <section className="panel">
              <h1>Opening the synthetic demo</h1>
              <p>
                The server may take about a minute to wake up after a period
                of inactivity. Keep this tab open while the register loads.
              </p>
            </section>
          )}
          {(error || (!online && w && !busy)) && (
            <div role="alert" className="notice red">
              {error || "Backend unavailable. Showing retained results."}{" "}
              <button onClick={() => boot()}>New session</button>
            </div>
          )}
          {notice && (
            <div className="notice green" role="status">
              {notice}
            </div>
          )}
          {!group && (
            <section>
              <h1>Unknown view</h1>
              <button onClick={() => go("Overview")}>Return to Overview</button>
            </section>
          )}
          {!w && !busy && !error && (
            <button onClick={() => boot()}>Start new session</button>
          )}
          {restricted && (
            <section className="panel">
              <h1>{page}</h1>
              <p>
                This view requires an authorized workspace. The public demo
                uses synthetic data and offline commands.
              </p>
              <button onClick={() => go("Kill Switch")}>Open Kill Switch</button>
            </section>
          )}
          {w && !restricted && (
            <div
              className={
                group?.name === "Observatory"
                  ? "stack observatoryView"
                  : "stack"
              }
              key={generation + w.dataset + w.graph.snapshot_hash + page}
            >
              {page === "Overview" && (
                <Overview
                  simulate={(id) => {
                    pick(id);
                    start(async (signal) => {
                      await kill(signal, 12, id);
                      if (!signal.aborted) navigate("Kill Switch");
                    });
                  }}
                  guided={demo >= 0}
                  review={review}
                  saveReview={saveReview}
                  w={w}
                  go={go}
                  pick={pick}
                  last={run?.status}
                />
              )}
              {page === "Synapse" && (
                <Synapse g={w.graph} id={selected} go={go} pick={pick} />
              )}
              {page === "Kill Switch" && (
                <Kill
                  g={w.graph}
                  id={target}
                  speed={speed}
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
                  pick={pick}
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
              {page === "Risk Analysis" && (
                <Risk pick={pick} w={w} go={go} pairs={pairs} />
              )}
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
                <Sources
                  key={w.graph.snapshot_hash}
                  trace={(id) => {
                    pick(id);
                    go("Synapse");
                  }}
                  w={w}
                  load={boot}
                  busy={busy}
                />
              )}
            </div>
          )}
        </main>
        <footer>
          © {new Date().getFullYear()} NEXUS{" "}
          <a href="#Data%20Sources" onClick={(e) => follow(e, "Data Sources")}>
            Dataset & sources
          </a>
          <a href="#Reports" onClick={(e) => follow(e, "Reports")}>
            Reports
          </a>
          <a href="/privacy-policy">Privacy Policy</a>
          <a href="/terms-and-conditions">Terms and Conditions</a>
          <a href="/cookie-policy">Cookie Policy</a>
          <a href="/refund-policy">Refund Policy</a>
          {w && (
            <button
              disabled={busy}
              className="endSession"
              onClick={() => {
                if (
                  window.confirm(
                    "End this session and revoke access to current results? This cannot be undone.",
                  )
                )
                  logout();
              }}
            >
              End session
            </button>
          )}
        </footer>
      </div>
    </div>
  );
}
