# NEXUS 2.0 Architecture Reconciliation

## Phase 4C implementation

[Oracle](ORACLE_ARCHITECTURE.md) ranks simultaneous dependency pairs under a four-simulation budget. Structural pruning remains the operational strategy. The trained transformer is experimental following [held-out evaluation](ORACLE_EVALUATION.md). Earlier sections record historical phase boundaries. Phase 5 has not started.

## Phase 4B implementation

[Mirror](MIRROR_ARCHITECTURE.md) now observes scoped Cortex runs, models capability dependencies and compares controlled failures. See the [API contract](AI_OBSERVABILITY.md). Earlier snapshots below describe previous phases. Oracle and the observatory interface remain deferred.

## Current implementation through Phase 4A

The [gateway](API_ARCHITECTURE.md) serves the deterministic engine. [Cortex](CORTEX_ARCHITECTURE.md) adds conditional LangGraph orchestration and session-scoped events. [Aegis](AEGIS_VERIFICATION.md) checks tools and structured claims. Offline replay is verified. Cloud planning remains untested. The earlier sections below record historical plans and boundaries. Mirror and Oracle remain future phases.

## Phase 2 implementation boundary · 16 December 2026

The offline library runs from a repository checkout. The web application
still exposes the original scaffold. Run `python -m scripts.counterfactual_demo`
to inspect actual scenario results. See the [verification record](PHASE_2_VERIFICATION.md)
for measured timings, test scope and unresolved security findings.

| Module | Responsibility |
| --- | --- |
| `discovery_engine/institution_register.py` | Validate local rows and attach stable edge IDs, evidence and dependency semantics to the NetworkX store. |
| `graph/snapshot.py` and `nexus_domain/systemic.py` | Detach the mutable store into frozen typed records. Canonically hash graph content, provenance, schema version and owner. |
| `risk_engine/counterfactual/engine.py` | Reject cycles, evaluate dependencies under explicit failures and produce paths, single points of failure, common-mode findings and bounded minimal failure sets. |
| `risk_engine/counterfactual/mitigation.py` | Build an isolated hypothetical snapshot and compare identical scenarios, retaining changes in uncertainty. |
| `risk_engine/concentration/systemic.py` | Calculate primary allocations, service-category HHI and critical-service shares. |

Phase 3 should authorize the caller and select an immutable snapshot before
constructing `CounterfactualEngine(snapshot)`. Pass a validated
`SimulationRequest` to `simulate` and retain the returned hash and evidence
scope in each response. Keep unavailable, indeterminate and restored services
separate in both API responses and reports. Legacy risk routes and placeholder
software metrics must stay outside this calculation path.

Sections 1–3 record the **historical** Phase 1.5 assessment on 15 December
2026 at `bcb268c`. The Phase 2 table above supersedes the recorded gaps
for the listed library components.

## 1. Verified baseline and reconciliation

The local history is intact:

```text
bcb268c  Phase 1: Institution Vendor Register foundation
570250a  Phase 0: Docker-free baseline verification
2853325  Phase 0: package reconciliation and NetworkX GraphStore
106be1f  origin/main architecture scaffold
```

At reconciliation `origin/main` resolved to `106be1f`. The implementation
branch was three commits ahead of it. `backup/phase0-verified-570250a`
protects the verified Phase 0 baseline.

| Verification | Actual result |
| :--- | :--- |
| `python -m compileall -q ...` | Passed. |
| `python scripts/validation/validate_architecture.py` | Passed (`Architecture validation: OK`). |
| Full pytest suite | **29 passed**; one FastAPI/TestClient deprecation warning. |
| `python scripts/demo.py --check` | Passed; NetworkX backend `/health` and frontend `/` both returned HTTP 200 without Docker. |
| `npm run build` | Passed. It regenerates the tracked `frontend/next-env.d.ts`; that generated change was restored. |
| Phase 1 fixture | 50 records, 25 institutions, 12 vendor/sub-vendor nodes, 3 regions, 90 nodes, and 112 edges. |

The legacy `npm run lint` failed at baseline. Phase 2 switched to the ESLint CLI.
GNU Make is not on this Windows host's `PATH`, so the verified Windows launch
path is `python scripts/demo.py --check`, while the repository still provides
the `make demo` target for Make-enabled environments.

## 2. What is reusable now

| Existing component | Reuse decision | Important boundary |
| :--- | :--- | :--- |
| `graph.GraphStore`, `NetworkXGraphStore`, factory | Keep as the default offline persistence boundary. | It must gain stable multi-edge identity, clone/snapshot/hash support, and bounded traversals before authoritative simulations. |
| `nexus_domain` Pydantic contracts | Keep as the canonical cross-package contract location. | Preserve legacy `EntityLayer`; add a compatible systemic ontology rather than changing the old enum incompatibly. |
| Phase 1 Institution Vendor Register loader and sample | Keep unchanged as the banking ingestion baseline. | It records declared observations only; it does not prove data flow, availability, or compliance. |
| FastAPI app/config/dependencies | Keep the versioned API root and dependency injection seam. | Existing business services and most routes are stubs; add new contracts/routes without breaking legacy paths. |
| `ai_engine` provider and validation boundaries | Reuse the package boundary only. | Provider adapters and agents are placeholders, not functional AI integrations. |
| `scripts/demo.py` | Keep as the one-command, Docker-free runtime launcher. | It must remain usable with no credentials or network after dependencies are installed. |

## 3. Actual gaps and prompt conflicts

This table describes the baseline before Phase 2.

| Master-prompt requirement | Current state | Reconciliation decision |
| :--- | :--- | :--- |
| Exact counterfactual engine | `risk_engine` HHI, blast-radius, and simulation modules return placeholders. | Build Phase 2 first; do not expose placeholder scores as findings. |
| Provenance-aware graph | Edges have loose dictionaries; NetworkX keys an edge only by `relationship_type`. Same-type declared/observed/inferred edges between the same pair overwrite. | Add immutable edge IDs, provenance, verification status, and a backward-compatible multi-edge key in Phase 2. |
| Systemic banking/AI node taxonomy | Legacy `EntityLayer` covers software layers, not Institution, Service, Vendor, Agent, Tool, or Evidence. | Add a new versioned systemic ontology in `nexus_domain`; do not remove the legacy ontology. |
| AND/OR alternatives | Phase 1 has direct `DEPENDS_ON`; alternatives are documented but not represented. | Add explicit dependency groups and readiness evidence before mitigation claims. |
| APIs listed in the master prompt | Current repository routes are largely static compatibility stubs. | Preserve them; add versioned, typed banking endpoints in Phase 3. |
| Cortex, Aegis, Mirror, Oracle | No LangGraph/LangChain/PyTorch integration exists; current agents are abstract interfaces. | Build deterministic tools first; make every AI layer optional and bounded. |
| Professional UI | Frontend is a minimal Next.js placeholder; Tailwind and Cytoscape are absent. | Begin after stable Phase 3 API contracts; do not animate unverified results. |
| Historical architecture document | `ARCHITECTURE.md` labels the old Neo4j/AI pipeline as production despite current NetworkX default and stubs. | Treat this document as the current plan and add a status link to the legacy document. |

## 4. Target architecture and trust boundary

```text
Local CSV / JSON / synthetic fixture
            |
            v
  Discovery & Register Validation  ----> immutable graph snapshot + evidence IDs
            |                                      |
            v                                      v
        NEXUS SYNAPSE                    NEXUS COUNTERFACTUAL
  typed graph + provenance                 exact, copy-on-read simulation
            |                                      |
            +--------------+-----------------------+
                           |
                           v
              AEGIS policy/evidence gate
                    |                  |
                    v                  v
           OFFLINE deterministic      CORTEX planner/narrator (optional)
                    |                  |
                    +---------> MIRROR local trace ledger
                                      |
                                      v
                             API / UI / HTML report
```

The graph and simulation library runs without model credentials. The target
architecture also requires offline retrieval and report rendering. A future language model
may propose an investigation or narrate only validated facts; it cannot create
an observed dependency, calculate a metric, invoke an unapproved tool, or
override a policy decision.

### 4.1 NEXUS SYNAPSE — compatible graph evolution

The Phase 2 contracts in `nexus_domain/systemic.py` extend the legacy ontology.

- `SystemicNodeKind`: `institution`, `application`, `service`, `vendor`,
  `sub_vendor`, `cloud_provider`, `region`, `ai_provider`, `ai_model`,
  `agent`, `tool`, `data_source`, and `evidence`.
- `EvidenceReference` carries `evidence_id`, `source_type` (`DECLARED`, `OBSERVED`,
  `INFERRED`, `SYNTHETIC`, `UNKNOWN`), source path, description and
  `verification_status` (`VERIFIED`, `UNVERIFIED`, `UNKNOWN`, `REJECTED`).
- `SystemicEdge`: stable `edge_id`, source/target IDs, relationship type,
  provenance, dependency-group ID where relevant, and immutable properties.
- `GraphSnapshot` holds sorted nodes, edges and evidence references plus a
  SHA-256 hash. Timing measurements remain outside semantic identities.

Unknown information remains absent or explicitly `UNKNOWN`; an inferred model
suggestion is never converted into `VERIFIED` or used in an authoritative
simulation without a separate reviewed evidence record.

### 4.2 Dependency semantics

Every service has zero or more **dependency groups**. Every group must evaluate
true for the service to be considered available under the declared model.

| Group semantics | Meaning | Example |
| :--- | :--- | :--- |
| `ALL_OF` | Each member is required. | A CBS service needs both its direct provider and a required sub-vendor. |
| `ANY_OF` | At least one member declared `ready` and independent of the failed chain must remain. | A reviewed, ready backup provider may satisfy a payment-switch group. |
| `UNKNOWN` | The register does not establish the required/alternative relationship. | The engine returns a conditional finding; it must not promise availability. |

An edge with `REQUIRED` semantics is one mandatory input. `ALTERNATIVE`
edges with a common consumer and group ID form a disjunction. The register
models ownership as `NOT_A_DEPENDENCY` and reported hosting as `UNKNOWN`.
See [Dependency semantics](research/DEPENDENCY_SEMANTICS.md).

### 4.3 NEXUS COUNTERFACTUAL — Phase 2 contract

Simulation reads a frozen snapshot and bounded failure targets. Unknown
target IDs and cycles raise validation errors. Outputs across the library include

- snapshot hash and evidence IDs;
- failed target IDs and indeterminate service IDs;
- affected institution/service paths without double counting;
- critical-service IDs and weighted impact derived from declared `criticality`;
- HHI with its explicit service-allocation denominator;
- SPOF threshold and affected-scope criteria;
- deterministic before/after mitigation comparison; and
- limitations and explicit completion status for bounded failure-set searches.

The exact engine is the source of numerical truth. It must cover vendor,
region, multiple-failure, sub-vendor propagation, shared upstream detection,
and hypothetical backups before any learned ranking or multi-agent workflow is
authoritative.

### 4.4 Cortex, Aegis, Mirror, and Oracle

| Subsystem | Phase order | Authority |
| :--- | :--- | :--- |
| **Aegis** | 4A | Deterministic allow-list policy gate before a tool call; validates actor, schema, scope, snapshot, budgets, and evidence references. |
| **Cortex** | 4A | Bounded LangGraph state machine with typed outputs. It may plan/retrieve/narrate but cannot supply final numerical facts. |
| **Challenger** | 4A | Deterministically checks double counts, shared backup chains, incomplete evidence, unsupported regulatory claims, and inferred-as-observed errors. |
| **Mirror** | 4B | Local, OpenTelemetry-compatible trace records and the NEXUS AI dependency graph. Hosted telemetry export remains off by default. |
| **Oracle** | 4C, conditional | Optional graph-aware candidate ranker trained only on exact-engine synthetic labels and graph-held-out evaluation. It stays experimental unless it beats stated deterministic baselines. |

Execution mode must be surfaced in every investigation and trace:
`OFFLINE_DETERMINISTIC`, `LLM_ASSISTED`, or `LOCAL_MODEL_ASSISTED`.

## 5. Module-level implementation order

| Phase | New or changed modules | Exit gate |
| :--- | :--- | :--- |
| **2** | `nexus_domain/systemic.py`; `graph/snapshot.py`; compatible updates to `graph/base.py` and `graph/memory/networkx_store.py`; `risk_engine/counterfactual/`; exact HHI/SPOF/mitigation modules and fixtures/tests. | Exact replayable simulations, explicit AND/OR behavior, complete negative-path tests; no API dependency. |
| **3** | `backend/models/systemic.py`, `backend/services/register_service.py`, `graph_service.py`, `risk_service.py`, and new typed routes for register/graph/risk/simulate/scenarios/report. | Upload-to-result workflow works locally on synthetic data; legacy routes remain compatible. |
| **4A** | `ai_engine/aegis/`, `ai_engine/cortex/`, deterministic offline provider, allow-listed tool adapters, challenger tests. | Missing key and malicious input cannot prevent an offline verified investigation. |
| **4B** | `ai_engine/mirror/`, local trace ledger, AI dependency fixture, isolated provider-failure fault injection. | Trace proves fallback and continued deterministic investigation. |
| **4C** | `ai_engine/oracle/` plus optional PyTorch extras, data generator, training/evaluation scripts, model card. | A trained artifact and graph-held-out benchmark show observed value; otherwise feature is disabled. |
| **5** | Next.js API client, typed view models, Cytoscape visualization, 1080p observatory pages. | UI displays only actual API results, state, evidence, and fallback events. |
| **6** | CI security checks, dependency locking, deployment notes, demo script and recording checklist. | Clean-clone local demo verification and documented deployment boundaries. |

## 6. Five-development-day scope

| Day | Required outcome | Cut first if blocked |
| :--- | :--- | :--- |
| 1 | Phase 2 exact engine, graph snapshot contracts, and deterministic tests. | Neo4j compatibility enhancements. |
| 2 | Phase 3 local FastAPI workflow and HTML report. | Legacy Software Supply Chain feature expansion. |
| 3 | Phase 4A/4B offline investigation, Aegis, Challenger, and Mirror fallback test. | Hosted LangSmith export and streaming. |
| 4 | Phase 5 graph/simulator UI using stable API contracts. | Extra dashboard pages and PDF export. |
| 5 | Security/regression verification, clean-demo rehearsal, documentation, and recording assets. | Oracle training and external deployment. |

Mandatory demo sequence: load the synthetic register, select a vendor failure,
show exact paths/counts/limitations, apply a declared independent mitigation,
show before/after evidence, disable an AI provider in an isolated request, and
show the offline engine still completes. Oracle is not a mandatory demo feature
unless trained and evaluated before the freeze.

## 7. Safe publication path

At the start of Phase 2 the remote `phase-1-institution-vendor-register`
branch was verified at `aa82c66`. The implementation branch
`feat/phase-2-counterfactual-engine` descends from that commit. Review against
`main` includes the earlier phases while `main` remains at `106be1f`.
Publication and merge status are tracked in GitHub.
