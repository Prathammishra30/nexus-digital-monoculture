"""Register-based direct dependency concentration calculations.

HHI here uses service-instance allocations, not transaction shares or outage
probabilities.  Alternative/backup paths are deliberately excluded from the
direct-primary denominator because the register has no traffic allocation data.
"""

from __future__ import annotations

from collections import defaultdict

from nexus_domain import (
    ConcentrationResult,
    ConcentrationStatus,
    GraphSnapshot,
    SystemicNodeKind,
    VendorAllocation,
)


class RegisterConcentrationAnalyzer:
    """Calculate transparent direct-provider concentration from a snapshot."""

    def __init__(self, snapshot: GraphSnapshot) -> None:
        self.snapshot = snapshot
        self._nodes = snapshot.node_by_id
        outbound: dict[str, list] = defaultdict(list)
        for edge in snapshot.edges:
            outbound[edge.source_id].append(edge)
        self._outbound = {key: tuple(sorted(value, key=lambda item: item.edge_id)) for key, value in outbound.items()}

    @staticmethod
    def _criticality(node) -> int | None:
        value = node.metadata_dict.get("criticality")
        if isinstance(value, bool):
            return None
        try:
            value = int(value)
        except (TypeError, ValueError):
            return None
        return value if 1 <= value <= 5 else None

    def _primary_edge(self, service_id: str):
        candidates = [
            edge
            for edge in self._outbound.get(service_id, ())
            if (edge.semantics.value == "REQUIRED" or (edge.semantics.value == "ALTERNATIVE" and edge.metadata_dict.get("provider_role") == "primary"))
            and edge.verification_status.value == "VERIFIED"
            and self._nodes[edge.target_id].entity_type
            in {SystemicNodeKind.VENDOR, SystemicNodeKind.SUB_VENDOR, SystemicNodeKind.CLOUD_PROVIDER}
        ]
        return candidates[0] if len(candidates) == 1 else None

    def hhi_by_service_category(self) -> tuple[ConcentrationResult, ...]:
        """Return standard HHI for direct primary allocations per category."""
        allocation: dict[str, list[tuple[str, str]]] = defaultdict(list)
        limitations: dict[str, list[str]] = defaultdict(list)
        evidence: dict[str, set[str]] = defaultdict(set)
        for service_id, node in sorted(self._nodes.items()):
            if node.entity_type is not SystemicNodeKind.SERVICE:
                continue
            category = node.metadata_dict.get("service")
            category_name = str(category) if category else "UNKNOWN"
            primary = self._primary_edge(service_id)
            if primary is None:
                limitations[category_name].append(
                    f"Excluded {service_id}: no single verified direct primary allocation is declared."
                )
                continue
            allocation[category_name].append((service_id, primary.target_id))
            evidence[category_name].update(primary.evidence_ids)

        categories = sorted(set(allocation).union(limitations))
        results: list[ConcentrationResult] = []
        for category in categories:
            rows = allocation.get(category, [])
            denominator = len(rows)
            if not denominator:
                results.append(
                    ConcentrationResult(
                        service_category=category,
                        status=ConcentrationStatus.INSUFFICIENT_DATA,
                        allocation_unit="verified direct primary service instances",
                        denominator=0,
                        allocations=(),
                        hhi=None,
                        limitations=tuple(sorted(set(limitations[category] + ["No allocable direct primary service instances."]))),
                        evidence_ids=(),
                    )
                )
                continue
            counts: dict[str, int] = defaultdict(int)
            for _, vendor_id in rows:
                counts[vendor_id] += 1
            allocations = tuple(
                VendorAllocation(
                    vendor_id=vendor_id,
                    service_instance_count=count,
                    share_percent=count / denominator * 100,
                )
                for vendor_id, count in sorted(counts.items())
            )
            hhi = sum(item.share_percent**2 for item in allocations)
            results.append(
                ConcentrationResult(
                    service_category=category,
                    status=ConcentrationStatus.AVAILABLE,
                    allocation_unit="verified direct primary service instances",
                    denominator=denominator,
                    allocations=allocations,
                    hhi=hhi,
                    limitations=tuple(
                        sorted(
                            set(
                                limitations[category]
                                + [
                                    "Backups and alternative providers are excluded because no traffic allocation share is declared.",
                                    "This is register-based dependency concentration, not transaction-share concentration or outage probability.",
                                ]
                            )
                        )
                    ),
                    evidence_ids=tuple(sorted(evidence[category])),
                )
            )
        return tuple(results)

    def critical_service_percentage_on_vendor(
        self,
        vendor_id: str,
        *,
        criticality_threshold: int = 4,
    ) -> tuple[int, int, float | None]:
        """Return direct-primary critical-service numerator, denominator, percent."""
        if vendor_id not in self._nodes:
            raise ValueError(f"unknown vendor '{vendor_id}'")
        denominator = 0
        numerator = 0
        for service_id, node in self._nodes.items():
            if node.entity_type is not SystemicNodeKind.SERVICE:
                continue
            criticality = self._criticality(node)
            if criticality is None or criticality < criticality_threshold:
                continue
            primary = self._primary_edge(service_id)
            if primary is None:
                continue
            denominator += 1
            if primary.target_id == vendor_id:
                numerator += 1
        return numerator, denominator, (numerator / denominator * 100 if denominator else None)

    def institution_direct_dependency_counts(self, *, criticality_threshold: int = 4) -> dict[str, dict[str, int]]:
        """Return transparent per-institution counts, not a composite risk score."""
        ownership: dict[str, str] = {}
        for edge in self.snapshot.edges:
            if edge.relationship_type == "OFFERS_SERVICE":
                ownership[edge.target_id] = edge.source_id
        result: dict[str, dict[str, int]] = defaultdict(lambda: {"service_instances": 0, "critical_service_instances": 0})
        for service_id, institution_id in ownership.items():
            node = self._nodes.get(service_id)
            if node is None or node.entity_type is not SystemicNodeKind.SERVICE or self._primary_edge(service_id) is None:
                continue
            result[institution_id]["service_instances"] += 1
            criticality = self._criticality(node)
            if criticality is not None and criticality >= criticality_threshold:
                result[institution_id]["critical_service_instances"] += 1
        return {key: dict(value) for key, value in sorted(result.items())}
