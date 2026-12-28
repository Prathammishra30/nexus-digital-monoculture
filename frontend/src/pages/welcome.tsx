import Head from "next/head";
import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  ArrowDown,
  Menu,
  X,
  Plus,
  FileJson,
  ChartPie,
  TrendingUp,
  ScanSearch,
  ShieldCheck,
  FileText,
  Sparkles,
  Network,
  GitFork,
  Boxes,
  Building2,
  Server,
  Unplug,
} from "lucide-react";
import { Wordmark, ThemeSwitch } from "../components/Brand";
import { accountsEnabled, accountMode } from "../services/api";
import { Horizon, Illustration } from "../components/NetworkArt";
import { Pipeline } from "../components/Pipeline";
import { describeManifest } from "../services/agentTools";
import s from "../welcome.module.css";

const links = [
  ["Features", "features"],
  ["Use cases", "uses"],
  ["How it works", "pipeline"],
  ["FAQ", "faq"],
];
const features = [
  [
    "Dependency Graph",
    "Trace a service back to its vendor and the providers behind it.",
  ],
  [
    "Vendor concentration (HHI)",
    "See which services rely on the smallest pool of providers.",
  ],
  [
    "Failure Simulation",
    "Take one provider offline in a scenario and follow the effects.",
  ],
];
const more = [
  [ChartPie, "Service exposure", "See which banks share a critical provider."],
  [
    TrendingUp,
    "Research",
    "The Digital Monoculture Index and Monoculture Velocity are proposed measures. The demo uses HHI.",
  ],
  [
    ScanSearch,
    "Risk Analysis",
    "Find providers that support critical services at several banks.",
  ],
  [
    ShieldCheck,
    "Mitigation",
    "Check whether a backup still depends on the failed provider.",
  ],
  [
    FileText,
    "Reports",
    "Export the findings and assumptions behind a scenario.",
  ],
  [Sparkles, "Nexus AI", "Ask for a failure test and see which tools ran."],
] as const;
const faq = [
  [
    "What is digital monoculture?",
    "It’s what happens when many systems rely on the same technology. Two banks may use different apps yet share a payment switch. A single outage can then interrupt both.",
  ],
  [
    "Can I analyse a GitHub repository?",
    "Choose Review package.json and select a local package.json. NEXUS counts direct and development dependencies in your browser. It does not fetch GitHub URLs, run scripts or discover hidden vendors.",
  ],
  [
    "Where does the banking data come from?",
    "The dashboard opens a synthetic register of fictional banks, services and vendors. The examples illustrate shared dependencies and do not describe real institutions.",
  ],
  [
    "Does a simulation predict an outage?",
    "No. It shows what follows from a hypothetical failure and the dependencies recorded in the register. Missing evidence can leave an outcome uncertain.",
  ],
  [
    "Do I need an AI key?",
    "No. The sample graph, simulations and reports work without an external model. Nexus AI has a limited offline mode for supported requests.",
  ],
];
function Heading({
  label,
  title,
  line,
}: {
  label: string;
  title: string;
  line: string;
}) {
  return (
    <div className={s.heading}>
      <span>{label}</span>
      <h2>{title}</h2>
      <p>{line}</p>
    </div>
  );
}
function Inspect() {
  const dialog = useRef<HTMLDialogElement>(null);
  const [result, show] = useState("");
  const request = useRef(0);
  return (
    <>
      <button className={s.action} onClick={() => dialog.current?.showModal()}>
        Review package.json <ArrowRight />
      </button>
      <dialog
        ref={dialog}
        className={s.manifest}
        aria-labelledby="manifest-title"
        onClose={() => {
          request.current++;
          show("");
        }}
      >
        <button aria-label="Close" onClick={() => dialog.current?.close()}>
          <X />
        </button>
        <FileJson />
        <h2 id="manifest-title">Review package.json</h2>
        <p>
          Choose a package.json file up to 64 KiB. This check counts declared
          dependencies in your browser. No upload, GitHub scan or script
          execution.
        </p>
        <label>
          Local package.json
          <input
            type="file"
            accept=".json"
            onChange={async (e) => {
              const file = e.target.files?.[0];
              if (!file) return;
              e.target.value = "";
              const id = ++request.current;
              if (file.name !== "package.json" || file.size > 65536) {
                show("Choose package.json up to 64 KiB.");
                return;
              }
              show("Reading package.json…");
              try {
                const text = await file.text();
                if (id === request.current) show(describeManifest(text));
              } catch {
                if (id === request.current)
                  show(
                    "Could not read dependency maps. Check the JSON and try again.",
                  );
              }
            }}
          />
        </label>
        <p role="status">{result}</p>
        <a href="/dashboard">
          Open synthetic demo <ArrowRight />
        </a>
      </dialog>
    </>
  );
}
function Navigation() {
  const [menu, set] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const header = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!menu) return;
    // WebKit may blur the button before dispatching a tap on a menu link.
    function outside(event: Event) {
      if (
        event.target instanceof Node &&
        !header.current?.contains(event.target)
      )
        set(false);
    }
    function escape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        set(false);
        toggle.current?.focus();
      }
    }
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [menu]);
  return (
    <header ref={header} className={s.bar}>
      <a href="#start" aria-label="NEXUS home" className={s.logo}>
        <Wordmark />
      </a>
      <button
        ref={toggle}
        aria-label={menu ? "Close menu" : "Open menu"}
        aria-controls="links"
        aria-expanded={menu}
        className={s.menu}
        onClick={(event) => {
          // WebKit can leave focus on the document after a pointer click.
          event.currentTarget.focus({ preventScroll: true });
          set(!menu);
        }}
      >
        {menu ? <X /> : <Menu />}
      </button>
      <nav id="links" aria-label="On this page" data-open={menu}>
        {links.map(([label, id]) => (
          <a key={id} href={"#" + id} onClick={() => set(false)}>
            {label}
          </a>
        ))}
      </nav>
      <div>
        <a
          className={s.ai}
          aria-label="Nexus AI"
          href="/dashboard?assistant=open"
        >
          <Sparkles /> <span>Nexus AI</span>
        </a>
        <ThemeSwitch />
        {accountsEnabled && (
          <a className={s.signIn} href="/login">
            Sign in
          </a>
        )}
        <a className={s.open} href="/dashboard">
          Open dashboard <ArrowUpRight />
        </a>
      </div>
    </header>
  );
}
function Preview({ graph }: { graph: boolean }) {
  const name = graph ? "network" : "hhi";
  const title = graph
    ? "Follow a dependency beyond the first vendor."
    : "See where one provider dominates.";
  return (
    <article className={s.row}>
      <div>
        <span>{graph ? "Dependency mapping" : "Risk analysis"}</span>
        <h2>{title}</h2>
        <p>
          {graph
            ? "Pick a bank and a service. Follow the links to see which other institutions share the same upstream provider."
            : "Compare primary vendor shares for each service. Expand a row to see which allocations went into its concentration score."}
        </p>
        <a href={graph ? "/dashboard" : "/dashboard#Risk%20Analysis"}>
          {graph ? "Explore the graph" : "Compare services"} <ArrowRight />
        </a>
      </div>
      <figure>
        {["light", "dark"].map((mode) => (
          <Image
            key={mode}
            data-mode={mode}
            src={"/welcome/" + name + "-" + mode + ".png"}
            width={graph ? 831 : 600}
            height={graph ? 757 : 602}
            unoptimized
            alt={
              graph
                ? "NEXUS dependency network with banks, services and vendors"
                : "NEXUS concentration by service with HHI bars"
            }
          />
        ))}
        <figcaption>Synthetic demonstration</figcaption>
      </figure>
    </article>
  );
}
const uses = [
  [
    Network,
    "Find a shared dependency",
    "See which banks rely on the same provider, even when their services have different names.",
    "Synapse",
  ],
  [
    Unplug,
    "Test an outage",
    "Follow a simulated failure to the services that go down.",
    "Kill Switch",
  ],
  [
    GitFork,
    "Check a backup",
    "Compare the original path with a proposed alternative.",
    "Mitigation",
  ],
  [
    FileText,
    "Share evidence",
    "Take the results and their limitations into a review.",
    "Reports",
  ],
] as const;
function Uses() {
  return (
    <section id="uses" className={s.uses}>
      <div className={s.wrap}>
        <Heading
          label="Use cases"
          title="What if a vendor goes offline?"
          line="Try the question on a synthetic register of co-operative banks."
        />
        <div className={s.bento}>
          {uses.map(([Icon, title, line, view], i) => (
            <a key={title} href={"/dashboard#" + encodeURIComponent(view)}>
              <div aria-hidden="true" className={s.diagram}>
                {i === 0 ? (
                  <>
                    <Building2 />
                    <Building2 />
                    <Icon />
                    <Server />
                  </>
                ) : (
                  <>
                    <Icon />
                    <Icon />
                    <Icon />
                  </>
                )}
              </div>
              <div>
                <h3>
                  {title}
                  <ArrowUpRight />
                </h3>
                <p>{line}</p>
              </div>
            </a>
          ))}
        </div>
      </div>
    </section>
  );
}
export default function Welcome() {
  useEffect(() => {
    if (
      !("IntersectionObserver" in window) ||
      matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      return;
    const observer = new IntersectionObserver((entries) =>
      entries.forEach(({ target, isIntersecting }) => {
        if (isIntersecting) {
          target.classList.add(s.arrive);
          observer.unobserve(target);
        }
      }),
    );
    document
      .querySelectorAll("." + s.row + ", ." + s.heading)
      .forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);
  return (
    <div className={s.welcome} id="start">
      <Head>
        <link rel="icon" href="/nexus.svg" />
        <title>
          NEXUS · Digital Monoculture &amp; Systemic Risk Observatory
        </title>
        <meta
          name="description"
          content="Trace shared dependencies, simulate vendor failures and compare backups with NEXUS by Team Nexus."
        />
      </Head>
      <a className="skip" href="#welcome-content">
        Skip navigation
      </a>
      <Navigation />
      <main id="welcome-content">
        <div className={s.hero}>
          <Horizon className={s.horizon} />
          <div className={s.intro}>
            <h1>
              Find the weak point
              <br /> before it breaks everything.
            </h1>
            <p>
              Trace a shared bank vendor, simulate an outage and see which
              services would go down together.
            </p>
            <div>
              <a
                className={s.action}
                href={
                  accountMode === "optional"
                    ? "/dashboard?demo=1"
                    : "/dashboard"
                }
              >
                Try the bank demo <ArrowRight />
              </a>
              <a href="#pipeline">
                How it works <ArrowDown />
              </a>
            </div>
          </div>
        </div>
        <section className={s.wrap} id="features">
          <Heading
            label="Nexus features"
            title="See what your systems share"
            line="Start with a dependency map. Then put it to the test."
          />
          <div className={s.features}>
            {features.map(([title, line], i) => (
              <article key={title}>
                <Illustration kind={i} className={s.drawing} />
                <h3>{title}</h3>
                <p>{line}</p>
              </article>
            ))}
          </div>
          <div className={s.more}>
            {more.map(([Icon, title, line]) => (
              <article key={title}>
                <h3>
                  <Icon />
                  {title}
                </h3>
                <p>{line}</p>
              </article>
            ))}
          </div>
          <div className={s.repoReview}>
            <span>
              Checking software dependencies? Review a local manifest in your
              browser.
            </span>
            <Inspect />
          </div>
          <Preview graph />
          <Preview graph={false} />
        </section>
        <Uses />
        <section id="pipeline" className={s.wrap}>
          <Heading
            label="How it works"
            title="From source to simulation"
            line="Select a step to explore the NEXUS pipeline."
          />
          <Pipeline />
        </section>
        <section className={s.wrap} id="faq">
          <Heading
            label="FAQ"
            title="Common questions"
            line="About the data, the demo and what the results mean."
          />
          <div className={s.faq}>
            {faq.map(([q, a]) => (
              <details key={q}>
                <summary>
                  {q}
                  <Plus />
                </summary>
                <p>{a}</p>
              </details>
            ))}
          </div>
          <div className={s.cta}>
            <div>
              <h2>Which single vendor can switch off your bank?</h2>
              <p>Find out in the synthetic banking demo.</p>
              <a href="/dashboard" className={s.action}>
                Open dashboard <ArrowRight />
              </a>
            </div>
            <div aria-hidden="true">
              <Boxes />
            </div>
          </div>
        </section>
      </main>
      <footer className={s.wrap}>
        <div className={s.columns}>
          <a href="#start" aria-label="NEXUS back to top" className={s.logo}>
            <Wordmark />
          </a>
          <div>
            <strong>Explore</strong>
            {links.map(([title, id]) => (
              <a key={id} href={"#" + id}>
                {title}
              </a>
            ))}
          </div>
          <div>
            <strong>Workspace</strong>
            <a href="/dashboard">Overview</a>
            <a href="/dashboard#Synapse">Synapse</a>
            <a href="/dashboard#Reports">Reports</a>
            <a href="/dashboard#Data%20Sources">Data Sources</a>
          </div>
          <div>
            <strong>Policies</strong>
            <a href="/privacy-policy">Privacy</a>
            <a href="/terms-and-conditions">Terms and conditions</a>
            <a href="/cookie-policy">Cookies</a>
            <a href="/refund-policy">Refunds</a>
          </div>
        </div>
        <div className={s.word} aria-hidden="true">
          NEXUS
        </div>
        <div className={s.credit}>
          © Team Nexus<a href="#start">Back to top ↑</a>
        </div>
      </footer>
    </div>
  );
}
