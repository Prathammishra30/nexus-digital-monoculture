# Institution Vendor Register Mode

This is NEXUS's primary co-operative-bank input mode. It accepts a local,
institution-supplied register and creates an in-memory dependency topology.
It does not scan third-party systems, estimate failure probabilities, calculate
risk scores, simulate outages, or make a compliance determination.

## Supported input

CSV and JSON records use these fields:

| Field | Required | Notes |
| :--- | :---: | :--- |
| `institution` | Yes | Institution-supplied name. |
| `service` | Yes | `UPI`, `IMPS`, `ATM`, `CBS`, `Mobile Banking`, or `Email`. |
| `vendor` | Yes | Direct vendor named by the institution. |
| `vendor_category` | Yes | Category supplied by the institution; Phase 1 does not AI-normalize it. |
| `criticality` | Yes | Integer from 1 through 5, retained as supplied. |
| `hosting_region` | No | Reported location metadata, not a validated data-flow claim. |
| `sub_vendor` | No | Reported downstream vendor. |
| `data_classification` | No | `SYNTHETIC` for generated demonstration data only. |

JSON may be either an array of records or an object with a `records` array.
The loader uses the Python standard library (`csv` / `json`) and Pydantic
validation, so it adds no database or heavy dependency.

## Stable graph shape

Every identifier is deterministic and explicitly typed:

```text
institution:<institution-slug>
service:<institution-slug>:<service-slug>
vendor:<vendor-slug>
sub_vendor:<sub-vendor-slug>
region:<hosting-region-slug>
```

The imported topology is:

```text
institution -[OFFERS_SERVICE]-> service -[DEPENDS_ON]-> vendor
                                                |
                                                +-[DEPENDS_ON]-> sub_vendor
vendor or sub_vendor -[HOSTED_IN]-> hosting_region
```

The service-to-vendor `DEPENDS_ON` edge has
`relationship_role=direct_declared_dependency`. It represents a dependency
declared in the register; it does not prove that an outage will disable the
service. A reported `sub_vendor` is stored as a separately typed node with
`relationship_role=reported_sub_vendor`. A reported hosting region is retained
as supplied metadata, not as evidence of an end-to-end flow.

Alternative vendors are intentionally not inferred. A later reviewed input
will use a distinct `CANDIDATE_ALTERNATIVE` edge from a service to a vendor,
with an explicit review/activation status. It will not be treated as an active
or tested backup until supporting evidence is recorded. This keeps direct
dependencies, proposed alternatives, and sub-vendors distinguishable.

The loader never clears its target `GraphStore`, so existing Software Supply
Chain nodes remain intact when this mode is loaded into the same graph.

## Synthetic demo fixture

[`datasets/samples/coop_banks_demo.csv`](../datasets/samples/coop_banks_demo.csv)
contains only invented entities. Every row is labelled `SYNTHETIC`; this is not
institution, customer, vendor, incident, or production data. It contains:

- 25 fictional co-operative banks;
- 12 generic vendor/sub-vendor names;
- 50 declared service records;
- 3 synthetic hosting regions; and
- 12 institutions with a declared UPI dependency on `vendor:shared-tsp-c`.

Loading it into a fresh default NetworkX graph produces 90 nodes and 112 edges.
Those counts and the 12 declared Shared TSP C paths are verified in automated
tests. [`config/scenarios/shared_tsp_outage.json`](../config/scenarios/shared_tsp_outage.json)
is a repeatable configuration fixture that names those existing graph paths;
it does not execute an outage or assert an impact.

## Regulatory mapping boundary

The authoritative source is RBI/DoS/2026-27/437, dated 31 July 2026:
[RBI notification](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13616).
The machine-readable mapping is in
[`config/regulatory_map.json`](../config/regulatory_map.json).

| Clause | Product connection | Boundary | Verification |
| :--- | :--- | :--- | :--- |
| 72(3) | The register is an inventory foundation for later vendor-concentration and exit-planning evidence. | Phase 1 does not assess vendor controls, contracts, exit clauses, or compliance. | **Verify against rbi.org.in** before relying on a changed or superseded Direction. |
| 79 | Declared service/vendor/sub-vendor/region observations can help identify information to collect for a data-flow exercise. | This graph is not a fully validated end-to-end data-flow map. | **Verify against rbi.org.in** before relying on a changed or superseded Direction. |
| 131 | Distinct future alternative-vendor metadata can support contingency planning discussions. | Phase 1 does not assess contingent-resource adequacy or single-point-of-failure controls. | **Verify against rbi.org.in** before relying on a changed or superseded Direction. |

NEXUS does not claim RBI compliance. Institutions must verify the current
Directions, their applicable level, and their own evidence with appropriate
governance and professional review.
