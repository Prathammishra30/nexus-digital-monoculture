import { X } from "lucide-react";
import {
  nameOf,
  clean,
  targets,
  type Workspace,
  type Graph,
  type Vertex,
} from "../services/api";

export const kind = (type: string) =>
  ({
    institution: "Bank",
    service: "Service",
    vendor: "Vendor",
    sub_vendor: "Sub-vendor",
    region: "Region",
    cloud_provider: "Cloud provider",
  })[type] || clean(type);
export function NetworkKey({ graph: g }: { graph: Graph }) {
  const types = [...new Set(g.nodes.map((n) => n.entity_type))];
  return (
    <div className="netKey" role="group" aria-label="Network legend">
      {types.map((t) => (
        <span key={t}>
          <i className={t} />
          {kind(t)}
        </span>
      ))}
      <span>
        <i className="offers" />
        Offers service
      </span>
      <span>
        <i className="required" />
        Required →
      </span>
      {g.edges.some((e) => e.semantics === "UNKNOWN") && (
        <span>
          <i className="uncertain" />
          Unknown
        </span>
      )}
      {g.edges.some((e) => e.semantics === "ALTERNATIVE") && (
        <span>
          <i className="alternative" />
          Alternative
        </span>
      )}
      <span>
        <i className="direct" />
        Direct link
      </span>
      <span>
        <i className="traced" />
        Traced path
      </span>
    </div>
  );
}

export function NodeDetails({
  id,
  w,
  choose,
  simulate,
  configure,
  trace,
}: {
  id: string;
  w: Workspace;
  choose: (id: string) => void;
  simulate: (id: string) => void;
  configure: (id: string) => void;
  trace: string[];
}) {
  const { graph: g, summary } = w;
  const node = g.nodes.find((n) => n.node_id === id);
  if (!node) return null;
  const canFail = targets(g).some((n) => n.node_id === id);
  const result = summary.spofs.find((s) => s.dependency_id === id);
  const links = g.edges.filter((e) => e.source_id === id || e.target_id === id);
  function follow(fn: (id: string) => void) {
    if (document.fullscreenElement) void document.exitFullscreen();
    fn(id);
  }
  return (
    <section
      id="node-details"
      tabIndex={-1}
      className="inspector nodeCard"
      aria-label="Node details"
      aria-live="polite"
    >
      <div className="row">
        <span className="eyeline">{kind(node.entity_type)}</span>
        <button
          className="plain"
          aria-label="Clear selection"
          onClick={() => choose("")}
        >
          <X />
        </button>
      </div>
      <h2>{nameOf(g, id)}</h2>
      {trace.length > 0 && (
        <p className="pathReadout">
          {trace
            .map((x) => g.nodes.find((n) => n.node_id === x))
            .map((n) =>
              n?.entity_type === "service"
                ? n.label
                : nameOf(g, n?.node_id || ""),
            )
            .join(" → ")}
        </p>
      )}
      {result ? (
        <>
          <p>
            <b>
              {result.affected_institution_ids.length} banks lose a critical
              service
            </b>
          </p>
          <ul className="affectedList">
            {result.affected_institution_ids.map((b) => (
              <li key={b}>{nameOf(g, b)}</li>
            ))}
          </ul>
        </>
      ) : (
        <p>
          {canFail
            ? "No shared critical outage reported above the current threshold. Run a simulation for impact."
            : "Failure simulation applies to providers and regions. Select a connected dependency below."}
        </p>
      )}
      {canFail && (
        <div className="runChoices">
          <button
            className="primary"
            title="Run the default 12-hour scenario"
            onClick={() => follow(simulate)}
          >
            Simulate failure
          </button>
          <small>12 hours</small>
          <button className="link" onClick={() => follow(configure)}>
            Simulate selection
          </button>
          <small>Set duration</small>
        </div>
      )}
      <details>
        <summary>Direct connections · {links.length}</summary>
        {links.map((e) => (
          <button
            className="link"
            key={e.edge_id}
            onClick={() =>
              choose(e.source_id === id ? e.target_id : e.source_id)
            }
          >
            {e.source_id === id ? "→" : "←"}{" "}
            {nameOf(g, e.source_id === id ? e.target_id : e.source_id)}
          </button>
        ))}
      </details>
    </section>
  );
}

export function NodeTable({
  selected,
  nodes,
  w,
  choose,
}: {
  selected: string;
  nodes: Vertex[];
  w: Workspace;
  choose: (id: string) => void;
}) {
  const g = w.graph;
  return (
    <div
      className="netTable"
      tabIndex={0}
      role="region"
      aria-label="Network table"
    >
      <table>
        <caption>
          {nodes.length} nodes · outgoing register relationships
        </caption>
        <thead>
          <tr>
            <th scope="col">Name and type</th>
            <th scope="col">Depends on or offers</th>
            <th scope="col">Critical exposure</th>
          </tr>
        </thead>
        <tbody>
          {nodes.map((n) => {
            const links = g.edges.filter((e) => e.source_id === n.node_id);
            const result = w.summary.spofs.find(
              (s) => s.dependency_id === n.node_id,
            );
            return (
              <tr key={n.node_id} data-current={selected === n.node_id}>
                <th scope="row">
                  <button className="link" onClick={() => choose(n.node_id)}>
                    {nameOf(g, n.node_id)}
                  </button>
                  <small>{kind(n.entity_type)}</small>
                </th>
                <td>
                  {links.length
                    ? links.map((e) => (
                        <div key={e.edge_id}>
                          <button
                            className="link"
                            onClick={() => choose(e.target_id)}
                          >
                            {nameOf(g, e.target_id)}
                          </button>
                          <small>
                            {clean(e.relationship_type)} · {clean(e.semantics)}{" "}
                            · {e.verification_status}
                          </small>
                        </div>
                      ))
                    : "No outgoing links"}
                </td>
                <td>
                  {result
                    ? result.affected_institution_ids
                        .map((b) => nameOf(g, b))
                        .join(", ")
                    : "No threshold result"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
