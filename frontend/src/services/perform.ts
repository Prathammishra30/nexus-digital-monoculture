import { plan, guide, health } from "./commands";
import {
  options,
  controls,
  filterGraph,
  onPage,
  type Action,
} from "./agentTools";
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
  trial: (s: AbortSignal, id?: string) => Promise<void>;
};
export type Outcome = {
  observed?: string;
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
    case "result": {
      const sim = r.sim;
      if (!sim || sim.snapshot_hash !== w.graph.snapshot_hash)
        return {
          text: "Run a simulation on the current register first.",
          stop: true,
        };
      const f = sim.findings;
      return show(
        "Kill Switch",
        f.affected_institution_ids.length +
          " banks affected · " +
          f.indeterminate_service_instance_ids.length +
          " uncertain services. " +
          f.affected_institution_ids
            .map((id) => nameOf(w.graph, id))
            .join(", "),
      );
    }
    case "disclose": {
      const details = Array.from(
        document.querySelectorAll("main details"),
      ).filter((el) =>
        el
          .querySelector("summary")
          ?.textContent?.trim()
          .toLowerCase()
          .includes(a.term),
      );
      if (details.length !== 1)
        return {
          text: "Which section on this page? Choose one unique heading.",
          stop: true,
        };
      details[0].setAttribute("open", "");
      details[0].scrollIntoView({ block: "center" });
      return { text: "Expanded the matching evidence section." };
    }
    case "experiment":
      await r.trial(s, a.term);
      return show("Mirror", "Completed the isolated experiment.");
    case "select_option": {
      const [page, label] = options[a.field];
      show(page, "");
      const el = (await onPage(s, "main select", label)) as HTMLSelectElement;
      const hits = Array.from(el.options).filter(
        (x) => x.text.toLowerCase().split(" · ")[0] === a.term,
      );
      if (hits.length !== 1)
        return { text: "Which listed option should I select?", stop: true };
      el.value = hits[0].value;
      el.dispatchEvent(new Event("change", { bubbles: true }));
      await new Promise((r) => requestAnimationFrame(r));
      if (el.value !== hits[0].value) throw Error("Selection unavailable.");
      return { text: "Updated " + label + ".", view: page };
    }
    case "summary": {
      const lead = plan("highlight biggest vendor", [], w);
      if (lead.tool === "highlight") r.selected = lead.id;
      return show("Risk Analysis", summary(w));
    }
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
      const matches = await filterGraph(s, a.tool, a.term);
      r.selected = matches.length === 1 ? matches[0] : "";
      return {
        view: "Synapse",
        text: matches.length + " matching nodes.",
        stop: !matches.length,
        observed: matches.length === 1 ? "one_match" : "many_matches",
      };
    }
    case "bank": {
      show("Overview", "");
      const choose = async (selector: string, term?: string) => {
        const el = (await onPage(s, selector)) as HTMLSelectElement;
        const options = Array.from(el.options).filter((o) =>
          term ? o.text.toLowerCase().split(" → ")[0] === term : o.selected,
        );
        if (options.length !== 1)
          throw Error("Choose a listed bank and service.");
        if (term) {
          el.value = options[0].value;
          el.dispatchEvent(new Event("change", { bubbles: true }));
          await new Promise((r) => requestAnimationFrame(r));
          s.throwIfAborted();
        }
        return options[0].value;
      };
      await choose("select[data-bank]", a.term);
      const edge = await choose("select[data-service]", a.service);
      const route = w.graph.edges.find((e) => e.edge_id === edge);
      if (!route) throw Error("Unknown service route.");
      r.selected = route.target_id;
      return {
        view: "Overview",
        text:
          "Selected " + nameOf(w.graph, r.selected) + " for " + a.term + ".",
      };
    }
    case "provider_search":
    case "provider_type": {
      show("Data Sources", "");
      const search = a.tool === "provider_search";
      const el = await onPage(
        s,
        search ? ".inventory input" : ".inventory select",
      );
      const value = search
        ? a.term
        : a.term.replace(/s$/, "").replace(/[- ]/, "_");
      if (!search && !["all", "vendor", "sub_vendor"].includes(value))
        throw Error("Use all, vendor or sub-vendor.");
      Object.getOwnPropertyDescriptor(
        search ? HTMLInputElement.prototype : HTMLSelectElement.prototype,
        "value",
      )!.set!.call(el, value);
      el.dispatchEvent(
        new Event(search ? "input" : "change", { bubbles: true }),
      );
      await new Promise((r) => requestAnimationFrame(r));
      s.throwIfAborted();
      return {
        view: "Data Sources",
        text:
          document.querySelectorAll(".inventory tbody tr").length +
          " matching providers.",
      };
    }
    case "control": {
      const [view, label] = controls[a.control];
      show(view, "");
      const el = await onPage(s, "main button", label);
      s.throwIfAborted();
      el.click();
      if (a.control === "trace_dependency")
        return { view: "Overview", text: "Traced the dashboard dependency." };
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
        w.dataset === "register-v1" &&
        !window.confirm("Approve replacing this workspace with a fresh sample?")
      )
        return { text: "Sample replacement cancelled.", stop: true };
      button.click();
      return { text: "Check the workspace for confirmation.", stop: true };
    }
  }
}
