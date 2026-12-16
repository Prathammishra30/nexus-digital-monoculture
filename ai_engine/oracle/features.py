"""Bounded structural summaries. No simulator calls, identifiers or labels as features."""

from itertools import combinations

import networkx as nx

TYPES = ("vendor", "sub_vendor", "region", "cloud_provider")
SCHEMA = "structural-v1"
MAX_IDS = 24


def candidates(graph):
    ids = sorted(n.node_id for n in graph.nodes if n.entity_type.value in TYPES)
    if len(ids) > MAX_IDS or len(graph.nodes) > 400 or len(graph.edges) > 600:
        raise ValueError("unsupported graph size")
    return ids, list(combinations(ids, 2))


def encode(graph):
    ids, pairs = candidates(graph)
    dag = nx.DiGraph()
    nodes = graph.node_by_id
    dag.add_nodes_from(nodes)
    weights = {
        i: n.metadata_dict["criticality"]
        for i, n in nodes.items()
        if n.entity_type.value == "service"
    }
    options = {}
    for edge in graph.edges:
        if edge.semantics.value == "NOT_A_DEPENDENCY":
            continue
        dag.add_edge(edge.source_id, edge.target_id)
        if edge.semantics.value == "ALTERNATIVE":
            options.setdefault(edge.source_id, set()).add(edge.target_id)
    if not nx.is_directed_acyclic_graph(dag):
        raise ValueError("cyclic graph")
    reach = {i: nx.ancestors(dag, i) for i in ids}
    services = {i: reach[i] & weights.keys() for i in ids}
    downstream = {i: nx.descendants(dag, i) for i in ids}
    unknown = {
        e.source_id
        for e in graph.edges
        if e.verification_status.value != "VERIFIED" or e.semantics.value == "UNKNOWN"
    }

    def mass(group):
        return sum(weights[x] for x in group)

    total = max(sum(weights.values()), 1)
    scale = max(len(weights), 1)
    features = []
    for i in ids:
        group = services[i]
        features.append(
            [
                TYPES.index(nodes[i].entity_type.value),
                dag.in_degree(i) / scale,
                dag.out_degree(i) / 4,
                len(group) / scale,
                mass(group) / total,
                len(group & options.keys()) / scale,
                len(downstream[i]) / 8,
                float(bool(({i} | downstream[i]) & unknown)),
                sum(weights[x] >= 4 for x in group) / scale,
            ]
        )
    interactions = []
    scores = {"reach": [], "union": [], "pruning": []}
    for a, b in pairs:
        left, right = services[a], services[b]
        shared = left & right
        combined = left | right
        interactions.append(
            [
                len(shared) / scale,
                mass(shared) / total,
                len(downstream[a] & downstream[b]) / 8,
                float(a in downstream[b] or b in downstream[a]),
                len(combined & options.keys()) / scale,
            ]
        )
        scores["reach"].append(len(left) + len(right))
        scores["union"].append(mass(combined))
        exposed = reach[a] | reach[b] | {a, b}
        # Discount groups with a structurally untouched route. Does not verify readiness.
        scores["pruning"].append(
            mass(x for x in combined if not options.get(x, set()) - exposed)
        )
    return {
        "ids": ids,
        "pairs": pairs,
        "x": features,
        "z": interactions,
        "total": total,
        "scores": scores,
    }


def order(pairs, scores):
    return sorted(range(len(pairs)), key=lambda i: (-scores[i], pairs[i]))
