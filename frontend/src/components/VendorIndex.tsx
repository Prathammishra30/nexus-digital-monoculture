import { useMemo, useState } from "react";
import { ArrowUp, ArrowUpRight } from "lucide-react";
import { nameOf, type Workspace } from "../services/api";
import { Counter, Fold, useReflow } from "./Motion";

type Sort = "name" | "links" | "impact";
export function VendorIndex({
  w,
  trace,
}: {
  w: Workspace;
  trace: (id: string) => void;
}) {
  const [query, setQuery] = useState(""),
    [scope, filter] = useState("all"),
    [sort, by] = useState<Sort>("name"),
    [ascending, asc] = useState(true);
  const rows = useMemo(() => {
    const g = w.graph;
    const links = new Map<string, string[]>();
    for (const edge of g.edges) {
      const list = links.get(edge.target_id) ?? [];
      list.push(nameOf(g, edge.source_id));
      links.set(edge.target_id, list);
    }
    return g.nodes
      .filter((n) => ["vendor", "sub_vendor"].includes(n.entity_type))
      .map((n) => {
        const id = n.node_id;
        const affected = w.summary.spofs.find((f) => f.dependency_id === id)
          ?.affected_institution_ids.length;
        const incoming = links.get(id) ?? [];
        return {
          id,
          name: nameOf(g, id),
          type: n.entity_type,
          links: incoming.length,
          incoming,
          impact: affected,
          verification: n.verification_status,
        };
      });
  }, [w]);
  const visible = rows
    .filter(
      (r) =>
        (scope === "all" || scope === r.type) &&
        r.name.toLowerCase().includes(query.trim().toLowerCase()),
    )
    .sort((a, b) => {
      const x = a[sort],
        y = b[sort];
      if (x === undefined || y === undefined)
        return x === y ? a.id.localeCompare(b.id) : x === undefined ? 1 : -1;
      return (
        (ascending ? 1 : -1) *
          (typeof x === "string"
            ? x.localeCompare(String(y), "en", { numeric: true })
            : x - Number(y)) || a.id.localeCompare(b.id)
      );
    });
  const { root, capture } = useReflow(visible.map((r) => r.id));
  return (
    <section className="inventory">
      <div className="panelHead">
        <h2>Vendor register</h2>
        <div role="status">
          <Counter value={visible.length} /> of {rows.length} providers
        </div>
      </div>
      <p>
        Incoming links show direct relationships. Impact counts institutions in
        the single-point-of-failure results. A dash means no qualifying result.
      </p>
      <div className="tools">
        <label>
          Find vendor
          <input
            type="search"
            autoComplete="off"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <label>
          Provider type
          <select value={scope} onChange={(e) => filter(e.target.value)}>
            <option value="all">All providers</option>
            <option value="vendor">Vendors</option>
            <option value="sub_vendor">Sub-vendors</option>
          </select>
        </label>
      </div>
      <div ref={root}>
        {visible.length ? (
          <table>
            <caption className="sr">
              Vendor dependencies and modeled exposure
            </caption>
            <thead>
              <tr>
                {(["name", "links", "impact"] as const).map((key, i) => (
                  <th
                    key={key}
                    scope="col"
                    aria-sort={
                      sort === key
                        ? ascending
                          ? "ascending"
                          : "descending"
                        : "none"
                    }
                  >
                    <button
                      className="plain"
                      onClick={(event) => {
                        event.currentTarget.focus({ preventScroll: true });
                        capture();
                        asc(key === sort ? !ascending : key === "name");
                        by(key);
                      }}
                    >
                      {["Provider", "Links", "Impact"][i]}
                      <ArrowUp />
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {visible.map((r) => (
                <tr key={r.id} data-row={r.id}>
                  <td>
                    <Fold label={r.name}>
                      <small>
                        {r.type === "vendor" ? "Vendor" : "Sub-vendor"} ·{" "}
                        {r.verification}
                      </small>
                      <p>
                        {r.incoming.join(", ") || "No incoming links recorded."}
                      </p>
                      <button className="link" onClick={() => trace(r.id)}>
                        Trace in Synapse <ArrowUpRight />
                      </button>
                    </Fold>
                  </td>
                  <td>{r.links}</td>
                  <td>{r.impact ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p>
            No providers match.{" "}
            <button
              onClick={() => {
                setQuery("");
                filter("all");
              }}
            >
              Clear filters
            </button>
          </p>
        )}
      </div>
    </section>
  );
}
