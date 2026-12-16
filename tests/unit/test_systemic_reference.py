"""Independent Boolean oracle for complete, ready, acyclic synthetic graphs."""

from itertools import combinations, product
from random import Random

import pytest

from nexus_domain import (
    AvailabilityStatus,
    DependencySemantics,
    SimulationRequest,
    SystemicNodeKind,
)
from risk_engine.counterfactual import CounterfactualEngine
from tests.systemic_fixtures import edge, node, snapshot


def satisfiable_states(requirements, failed):
    """Enumerate all assignments, keeping exactly those satisfying the model.

    Each row is a tuple of clauses. A clause specifies one or more providers
    that can fulfil one requirement. No traversal or production graph code
    participates in the reference calculation.
    """
    for state in product((False, True), repeat=len(requirements)):
        if all(
            state[index]
            == (index not in failed and all(any(state[p] for p in clause) for clause in row))
            for index, row in enumerate(requirements)
        ):
            yield state


def generate_dag(seed):
    # Only larger indices can supply a node, which guarantees acyclicity.
    random = Random(seed)
    requirements = []
    for index in range(5):
        providers = list(range(index + 1, 5))
        random.shuffle(providers)
        clauses = []
        while providers:
            count = random.randint(1, min(2, len(providers)))
            clauses.append(providers[:count])
            del providers[:count]
            if random.random() < 0.4:
                break
        requirements.append(clauses)
    return requirements


def as_snapshot(requirements):
    nodes = [node("service:target", SystemicNodeKind.SERVICE, criticality=4)]
    nodes += [node(f"vendor:v{i}", SystemicNodeKind.VENDOR) for i in range(1, len(requirements))]
    edges = []
    for index, clauses in enumerate(requirements):
        source = nodes[index].node_id
        for number, clause in enumerate(clauses):
            for provider in clause:
                target = nodes[provider].node_id
                if len(clause) == 1:
                    edges.append(edge(source, target))
                else:
                    edges.append(
                        edge(
                            source,
                            target,
                            semantics=DependencySemantics.ALTERNATIVE,
                            group=f"group:g{index}-{number}",
                        )
                    )
    return snapshot(nodes, edges), [n.node_id for n in nodes]


@pytest.mark.parametrize("seed", [7, 13, 31, 47, 53, 71, 97, 103, 137, 173, 191, 257])
def test_seeded_dags_match_brute_force_truth_tables_and_are_monotonic(seed):
    requirements = generate_dag(seed)
    graph, names = as_snapshot(requirements)
    engine = CounterfactualEngine(graph)
    unavailable = {}
    for size in range(1, len(names)):
        for indexes in combinations(range(1, len(names)), size):
            failed = frozenset(indexes)
            (expected,) = satisfiable_states(requirements, failed)
            result = engine.simulate(SimulationRequest(failed_dependency_ids=tuple(names[i] for i in indexes)))
            actual = {entry.node_id: entry.status for entry in result.availability}
            assert actual == {
                name: AvailabilityStatus.AVAILABLE if live else AvailabilityStatus.UNAVAILABLE
                for name, live in zip(names, expected)
            }, (seed, requirements, indexes)
            assert result.criticality_weighted_impact == (0 if expected[0] else 4)
            down = {name for name in names if actual[name] == AvailabilityStatus.UNAVAILABLE}
            for subset, also_down in unavailable.items():
                if subset < failed:
                    assert also_down <= down, (seed, subset, failed)
            unavailable[failed] = down
