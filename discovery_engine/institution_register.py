"""Deterministic CSV/JSON ingestion for an Institution Vendor Register.

This is a local-file import path. It does not scan third-party systems, infer
missing dependencies, or perform risk/outage calculations.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from graph import GraphStore, create_graph_store
from nexus_domain import (
    InstitutionVendorRegister,
    InstitutionVendorRegisterRecord,
    RegisterGraphLoadSummary,
    node_ids_for_record,
)

REGISTER_SOURCE = "institution_vendor_register"
REQUIRED_CSV_COLUMNS = frozenset(
    {"institution", "service", "vendor", "vendor_category", "criticality"}
)
SAMPLE_REGISTER_PATH = Path(__file__).resolve().parents[1] / "datasets" / "samples" / "coop_banks_demo.csv"


class InstitutionVendorRegisterFormatError(ValueError):
    """Raised when a register file has an unsupported shape or missing columns."""


def _classification_value(record: InstitutionVendorRegisterRecord) -> str | None:
    return record.data_classification.value if record.data_classification else None


def _properties(**values: Any) -> dict[str, Any]:
    """Omit unset optional values before persisting graph metadata."""
    return {key: value for key, value in values.items() if value is not None}


def _register_from_rows(
    rows: Sequence[Mapping[str, Any]],
    source_name: str,
) -> InstitutionVendorRegister:
    return InstitutionVendorRegister(
        source_name=source_name,
        records=[InstitutionVendorRegisterRecord.model_validate(dict(row)) for row in rows],
    )


def load_institution_vendor_register(path: str | Path) -> InstitutionVendorRegister:
    """Load and validate a CSV or JSON Institution Vendor Register from disk."""
    register_path = Path(path)
    if not register_path.is_file():
        raise FileNotFoundError(f"Institution Vendor Register not found: {register_path}")

    suffix = register_path.suffix.casefold()
    if suffix == ".csv":
        with register_path.open("r", encoding="utf-8-sig", newline="") as register_file:
            reader = csv.DictReader(register_file)
            fieldnames = set(reader.fieldnames or [])
            missing_columns = sorted(REQUIRED_CSV_COLUMNS - fieldnames)
            if missing_columns:
                joined = ", ".join(missing_columns)
                raise InstitutionVendorRegisterFormatError(f"CSV is missing required columns: {joined}")
            rows = [row for row in reader if any(value not in (None, "") for value in row.values())]
        return _register_from_rows(rows, source_name=register_path.name)

    if suffix == ".json":
        with register_path.open("r", encoding="utf-8") as register_file:
            payload = json.load(register_file)
        if isinstance(payload, list):
            return _register_from_rows(payload, source_name=register_path.name)
        if isinstance(payload, dict):
            if "records" not in payload:
                raise InstitutionVendorRegisterFormatError("JSON object must contain a 'records' array")
            payload = dict(payload)
            payload.setdefault("source_name", register_path.name)
            return InstitutionVendorRegister.model_validate(payload)
        raise InstitutionVendorRegisterFormatError("JSON register must be an array or an object with 'records'")

    raise InstitutionVendorRegisterFormatError("Register file must use a .csv or .json extension")


def load_register_into_graph(
    register: InstitutionVendorRegister,
    store: GraphStore,
) -> RegisterGraphLoadSummary:
    """Load supplied observations into a graph without clearing existing data.

    The resulting topology is institution -> service -> vendor, followed by
    optional vendor -> sub-vendor and reported hosting-region links. A reported
    region is metadata supplied by the register, not a verified data-flow path.
    """
    store.connect()
    for record in register.records:
        node_ids = node_ids_for_record(record)
        classification = _classification_value(record)
        common = _properties(source=REGISTER_SOURCE, data_classification=classification)

        store.upsert_node(
            node_ids.institution_id,
            "institution",
            record.institution,
            _properties(**common, institution_name=record.institution),
        )
        store.upsert_node(
            node_ids.service_id,
            "service",
            record.service.value,
            _properties(
                **common,
                institution_id=node_ids.institution_id,
                service=record.service.value,
                criticality=record.criticality,
            ),
        )
        store.upsert_node(
            node_ids.vendor_id,
            "vendor",
            record.vendor,
            _properties(
                **common,
                vendor_category=record.vendor_category,
                vendor_role="direct",
            ),
        )

        edge_properties = _properties(
            **common,
            criticality=record.criticality,
            vendor_category=record.vendor_category,
            relationship_role="direct_declared_dependency",
        )
        store.upsert_edge(
            node_ids.institution_id,
            node_ids.service_id,
            "OFFERS_SERVICE",
            edge_properties,
        )
        store.upsert_edge(
            node_ids.service_id,
            node_ids.vendor_id,
            "DEPENDS_ON",
            edge_properties,
        )

        hosting_subject_id = node_ids.vendor_id
        if node_ids.sub_vendor_id and record.sub_vendor:
            store.upsert_node(
                node_ids.sub_vendor_id,
                "vendor",
                record.sub_vendor,
                _properties(**common, vendor_role="sub_vendor"),
            )
            store.upsert_edge(
                node_ids.vendor_id,
                node_ids.sub_vendor_id,
                "DEPENDS_ON",
                _properties(**common, relationship_role="reported_sub_vendor"),
            )
            hosting_subject_id = node_ids.sub_vendor_id

        if node_ids.hosting_region_id and record.hosting_region:
            store.upsert_node(
                node_ids.hosting_region_id,
                "hosting_region",
                record.hosting_region,
                _properties(**common, reported_by_register=True),
            )
            store.upsert_edge(
                hosting_subject_id,
                node_ids.hosting_region_id,
                "HOSTED_IN",
                _properties(**common, reported_by_register=True),
            )

    nodes = store.list_nodes()
    stats = store.stats()
    return RegisterGraphLoadSummary(
        records_loaded=len(register.records),
        institution_count=sum(node.get("node_type") == "institution" for node in nodes),
        service_count=sum(node.get("node_type") == "service" for node in nodes),
        vendor_count=sum(node.get("node_type") == "vendor" for node in nodes),
        hosting_region_count=sum(node.get("node_type") == "hosting_region" for node in nodes),
        node_count=stats["nodes"],
        edge_count=stats["edges"],
    )


def load_sample_register_into_memory() -> tuple[GraphStore, RegisterGraphLoadSummary]:
    """Load the synthetic co-operative-bank sample into the default graph store."""
    store = create_graph_store()
    register = load_institution_vendor_register(SAMPLE_REGISTER_PATH)
    return store, load_register_into_graph(register, store)
