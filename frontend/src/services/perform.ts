import { guide, health } from "./commands";
import { controls, filterGraph, onPage, type Action } from "./agentTools";
import { summary } from "./planner";
import {
  nameOf,
  save,
  type Workspace,
  type Simulation,
  type Envelope,
  type Run,
} from "./api";

type Runtime = {
  w: Workspace;
  selected: string;
  sim?: Envelope<Simulation>;
  signal: AbortSignal;
  openView: (v: string, id?: string) => void;
  simulate: (
    s: AbortSignal,
    h: number,
    id: string,
  ) => Promise<Envelope<Simulation>>;
  investigate: (s: AbortSignal, q: string) => Promise<Run>;
  backup: (s: AbortSignal) => Promise<void>;
  trial: (s: AbortSignal) => Promise<void>;
};
export type Outcome = {
  text: string;
  view?: string;
  stop?: boolean;
  manifest?: boolean;
};
export async function perform(a: Action, r: Runtime): Promise<Outcome> {
  const { w, signal: s } = r;
  s.throwIfAborted();
  function show(view: string, text: string, id?: string) {
    s.throwIfAborted();
    r.openView(view, id);
    return { text, view };
  }
  switch (a.tool) {
    case "answer":
      return { text: a.text, stop: true };
    case "open":
      return show(a.view, "Opened " + a.view + ".");
    case "guide":
      return { text: await guide(a.query) };
    case "health":
      return { text: await health(w, s) };
    case "summary":
      return show("Risk Analysis", summary(w));
    case "highlight": {
      const name = nameOf(w.graph, a.id);
      if (r.selected !== a.id) r.sim = undefined;
      r.selected = a.id;
      return show("Synapse", "Selected " + name + ".", a.id);
    }
    case "fail": {
      const sim = await r.simulate(s, a.hours, a.id);
      if (
        sim.snapshot_hash !== w.graph.snapshot_hash ||
        sim.findings.failed_dependency_ids[0] !== a.id
      )
        throw Error("Snapshot or target mismatch.");
      r.sim = sim;
      r.selected = a.id;
      const f = sim.findings;
      return show(
        "Kill Switch",
        nameOf(w.graph, a.id) +
          (a.tied ? " (tied for largest)" : "") +
          " · " +
          a.hours +
          " h · " +
          f.affected_institution_ids.length +
          " banks affected, " +
          f.unavailable_service_instance_ids.length +
          " services unavailable. " +
          f.indeterminate_service_instance_ids.length +
          " uncertain. Evidence · " +
          sim.snapshot_hash.slice(0, 8),
        a.id,
      );
    }
    case "report_json":
    case "report": {
      if (
        !r.sim?.simulation_id ||
        r.sim.snapshot_hash !== w.graph.snapshot_hash
      )
        return {
          text: "Run a simulation on the current register first.",
          stop: true,
        };
      const format = a.tool === "report_json" ? "json" : "html";
      const blob = await w.api.request<Blob>(
        "/report?simulation_id=" +
          encodeURIComponent(r.sim.simulation_id) +
          "&format=" +
          format,
        s,
        undefined,
        true,
      );
      s.throwIfAborted();
      if (
        !blob.type.startsWith(
          format === "html" ? "text/html" : "application/json",
        ) ||
        !blob.size
      )
        throw Error("Invalid report.");
      save(blob, "nexus-report." + format);
      return show(
        "Reports",
        format.toUpperCase() + " download requested for the active simulation.",
      );
    }
    case "backup":
      await r.backup(s);
      return show(
        "Mitigation",
        "Compared an independent backup in the separate UPI fixture.",
      );
    case "mirror":
      await r.trial(s);
      return show(
        "Mirror",
        "Completed the isolated provider failure experiment.",
      );
    case "investigate": {
      const run = await r.investigate(s, a.question);
      return show(
        "Cortex",
        run.mode.replaceAll("_", " ") +
          " · " +
          run.status +
          " · " +
          run.summary,
      );
    }
    case "repo":
      return {
        text: "Choose a local package.json. Only dependency maps are counted in this browser.",
        manifest: true,
        stop: true,
      };
    case "search":
    case "filter": {
      show("Synapse", "");
      const n = await filterGraph(s, a.tool, a.term);
      return { view: "Synapse", text: n + " matching nodes.", stop: n === 0 };
    }
    case "control": {
      const [view, label] = controls[a.control];
      show(view, "");
      const el = await onPage(s, "main button", label);
      s.throwIfAborted();
      el.click();
      return { view, text: label + " requested." };
    }
    case "theme":
      document.dispatchEvent(new Event("nexus-theme"));
      return { text: "Switched theme." };
    case "graph_export":
      save(
        new Blob(
          [
            JSON.stringify(
              { classification: w.classification, graph: w.graph },
              null,
              2,
            ),
          ],
          { type: "application/json" },
        ),
        "nexus-graph.json",
      );
      return { text: "Graph JSON download requested." };
    case "sources":
      return show(
        "Data Sources",
        w.uploads
          ? "Choose a synthetic CSV or JSON file and confirm the upload."
          : "Sample only. Uploads are disabled.",
      );
    case "sample_csv": {
      show("Data Sources", "");
      const el = await onPage(s, "main a", "Sample CSV");
      s.throwIfAborted();
      el.click();
      return { view: "Data Sources", text: "Sample CSV download requested." };
    }
    case "end":
    case "sample": {
      const end = a.tool === "end";
      if (!end) show("Data Sources", "");
      const button = await onPage(
        s,
        end ? "footer button" : "main button",
        end ? "End session" : "Load synthetic sample",
      );
      s.throwIfAborted();
      if (
        !end &&
        !window.confirm("Approve replacing this workspace with a fresh sample?")
      )
        return { text: "Sample replacement cancelled.", stop: true };
      button.click();
      return { text: "Check the workspace for confirmation.", stop: true };
    }
  }
}
