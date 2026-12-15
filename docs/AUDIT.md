# NEXUS Repository Audit (Phase 0)

**Audit Date:** 2026-12-15  
**Target Branch / Commit at Audit Start:** `main` (`106be1f`)  
**Scope:** Full-repository read-through, live execution check, duplication & structural analysis, and pre-execution file move/delete plan.

---

## 1. Executive Summary

The repository is an architectural scaffold ("skeleton") for the **NEXUS Digital Monoculture & Systemic Risk Observatory**. The project structure, documentation, Pydantic schemas, and CI configuration are well organized on paper, and the existing smoke checks pass—but **none of the core domain algorithms, parsers, detectors, graph persistence, or frontend views are implemented**. Almost every engine method and backend service returns hardcoded empty lists, `0.0` scores, or placeholder objects marked `# TODO`.

---

## 2. What Runs (Honest Baseline Results)

All baseline checks were executed before modifying any repository files:

| Check | Command | Exit Code | Observed Result |
| :--- | :--- | :---: | :--- |
| Python bytecode compile | `python -m compileall -q backend nexus_domain ai_engine ai-engine discovery-engine risk-engine graph tests scripts` | `0` | Clean compilation across all Python directories. |
| Architecture validator | `python scripts/validation/validate_architecture.py` | `0` | Prints `Architecture validation: OK`; checks folder presence and imports `nexus_domain`, `ai_engine`, `backend.app.main`. |
| Pytest test suite | `python -m pytest tests/unit tests/contract tests/integration backend/tests ai-engine/tests -v` | `0` | **16 passed** in 0.54s. Tests validate Pydantic models, router/confidence contracts, FastAPI `/health` & `/`, and stub instantiation/zero-value returns. |
| FastAPI live server | `uvicorn backend.app.main:app --host 127.0.0.1 --port 8000` | `0` | Starts cleanly and responds HTTP `200` on `/` and `/health` (`{"status":"healthy",...}`), `/docs`, and `/openapi.json`. |
| Backend API endpoints (via `TestClient`) | Probed all 16 routes in `backend/api/router.py` | `0` | All `/api/v1/*` routes return stubs: empty lists (`[]`), `0.0` scores, `sim_preview`, or `404` (`GET` by ID). Zero persistence or graph reads. |
| Frontend production build | `cd frontend && npm run build` | `0` | Next.js `16.3.6` (Turbopack) builds static `/` and `/404`. |
| Frontend live server | `cd frontend && npm run start -- -p 3000` | `0` | Serves `/` with HTTP `200` (1224-byte placeholder HTML: `NEXUS Observatory / Contract foundation ready for feature implementation.`). |
| Frontend lint | `cd frontend && npm run lint` | **`1` (FAIL)** | Fails: `Invalid project directory provided, no such directory: .../frontend/lint` (`next lint` was removed in Next.js 16; no ESLint config/deps installed). |
| Neo4j scripts | `python scripts/setup/init_neo4j.py` and `python scripts/data/seed_sample_data.py` | `0` | Logs `neo4j driver package is not installed.` and prints `skeleton ready` without executing any Cypher statements. |

**Environment Observations at Audit Time:**
- Python `3.14.3`, Node `v25.6.1`, npm `11.9.0`.
- `make` and `docker` were not present on Windows `PATH` during baseline check (`make` requires an alternative runner or cross-platform script/Makefile support).
- Initially, `neo4j`, `networkx`, `pydantic-settings`, and `python-dotenv` were not installed in the Python environment (`backend/app/config.py` silently fell back to `pydantic.BaseModel`).

---

## 3. What Is a Stub

| Module / Directory | Status | Concrete Details |
| :--- | :--- | :--- |
| `backend/app/dependencies.py` | **Stub** | `get_graph_client()` yields `None`; `get_repository_service()`, `get_dependency_service()`, `get_risk_service()` all `pass` (`None`). |
| `backend/app/main.py` | **Partial** | FastAPI app, CORS, `/`, `/health` work; `lifespan` has `# TODO` for DB connection; `setup_logging()` from `backend/app/logging.py` is never called. |
| `backend/services/*.py` | **Stubs** | `RepositoryService`, `DependencyService`, `GraphService`, `RiskService`, `IntelligenceService` return `[]`, `None`, `True`, or zeroed placeholder models. |
| `backend/api/routes/*.py` | **Stubs** | `repositories.py`, `dependencies.py`, `risk.py`, `simulation.py` do not even call `backend/services/*`; only `intelligence.py` instantiates `IntelligenceService()` (which is itself a stub). |
| `discovery-engine/` | **Stubs** | `DiscoveryPipeline.run()`, `GitHubClient` (`get_repository_info`, `get_file_content`, `list_manifest_files`), `RepositoryFetcher`, all 6 parsers (`npm`, `python`, `java`, `go`, `docker`, `terraform`), all 4 detectors (`ai_model`, `api`, `cloud`, `identity`), and `transform()` in all 3 transformers return `[]`/`{}`/`None`/zeros. Only `RateLimiter` and `build_*_edge()` helpers contain real logic. |
| `risk-engine/` | **Stubs** | `RiskPipeline`, `HerfindahlHirschmanCalculator`, `MonocultureIndexCalculator`, `BlastRadiusCalculator`, `MaintainerRiskCalculator`, `FailureSimulator`, `DiversificationRecommender`, `MonocultureVelocityCalculator` all have `# TODO: Rule: Do not implement full risk formulas yet` and return `0.0`, `1`, `"low"`, or empty models. |
| `ai_engine/` | **Contracts only** | Contains ABCs (`AnalysisAgent`, `GraphAgent`, `OrchestrationAgent`, `EmbeddingProvider`, `BaseModel`, `ModelProvider`, `Transformer`), small in-memory helpers (`ModelRouter`, `ModelRegistry`, `ProviderFactory`, `ConfidenceEvaluator`, `ConsistencyChecker`, `EvidenceValidator`, `SchemaValidator`). `OpenAIProvider` and `AnthropicProvider` subclass `LocalProvider` and make zero real LLM API calls. |
| `graph/neo4j/client.py` | **Stub** | `connect()` wraps `GraphDatabase.driver(...)`; `verify_connectivity()` ignores driver check and returns `True` if `_driver` is truthy; `execute_query()` returns `[]`. Static `.cypher` files under `schema/` and `queries/` are never executed. |
| `scripts/` | **Stubs** | `init_neo4j.py` parses `.cypher` files but does not run them (`# TODO`); `seed_sample_data.py` prints a message and exits (`# TODO`). |
| `frontend/` | **Stub** | `src/pages/index.tsx` is an 11-line placeholder; `src/services/api.ts` only implements `fetchHealthCheck()`; `src/features/*` contain only `README.md` files; `components/`, `hooks/`, `utils/` contain only `.gitkeep`. |

---

## 4. What Is Duplicated

### 4.1 `ai-engine/` vs `ai_engine/`
Both directories exist at the repo root:
- `ai_engine/` is the actual Python-importable runtime package.
- `ai-engine/` is a hyphenated directory (cannot be imported with `import ai-engine` in Python). Out of its **43 files**:
  - **24 files** are pure 1-3 line re-export shims pointing at `ai_engine.*` (`__init__.py`, `agents/*`, `embeddings/embedding_provider.py`, `models/*`, `providers/*`, `transformers/base_transformer.py`, `validation/*`) plus 5 extra `transformers/*.py` files that just re-export `ai_engine.transformers.base_transformer.Transformer`.
  - **7 files** in `ai-engine/schemas/` (`__init__.py` + 6 schema modules) are 1-5 line re-exports of `nexus_domain` (`CanonicalEntity`, `Evidence`).
  - **12 files** are unique to `ai-engine/` and missing from `ai_engine/`: `README.md`, `prompts/*` (6 files), `evaluation/*` (4 files), and `tests/test_platform_contracts.py` (which itself imports from `ai_engine`).

### 4.2 `nexus_domain/` vs `backend/models/` & `ai-engine/schemas/`
- `nexus_domain/contracts.py` is documented as the canonical cross-module source of truth (`docs/architecture/domain-contracts.md`), defining `EntityLayer`, `ConfidenceStatus`, `Evidence`, `CanonicalEntity`, `GraphRelationship`, and `SnapshotMetadata`.
- **Duplicated enums:**
  - `backend/models/dependency.py` redefines `class LayerType(str, Enum)` with the exact same 9 values as `nexus_domain.contracts.EntityLayer`.
  - `backend/models/intelligence.py` redefines `class ConfidenceStatus(str, Enum)` with the exact same 4 values as `nexus_domain.contracts.ConfidenceStatus`.
- **Parallel DTO shapes:** `backend/models/intelligence.py` defines `EvidenceItem` and `InferredEntity` alongside `nexus_domain.Evidence` and `CanonicalEntity` (with slightly different API-facing field names).
- **Schema shims:** `ai-engine/schemas/*` duplicates `nexus_domain` exports.

### 4.3 `frontend/src/types/index.ts` vs Backend Models
- `frontend/src/types/index.ts` defines camelCase interfaces (`RepositorySummary`, `ConcentrationMetric.hhiScore`, `SimulationScenario`) that do not match the snake_case Pydantic JSON contracts in `backend/models/` (`hhi_score`, `top_dominant_entity`, `risk_level`, `SimulationResult`).

---

## 5. What Is Broken

1. **Hyphenated Python packages (`discovery-engine/`, `risk-engine/`, `ai-engine/`):**
   - Invalid Python module names (`import discovery-engine` is a `SyntaxError`).
   - Tests (`tests/unit/test_parsers.py`, `tests/unit/test_risk_calculators.py`, `tests/integration/test_graph_pipeline.py`) hack `sys.path` to insert `discovery-engine/` and `risk-engine/` directly, causing fragile bare imports (`from parsers...`, `from risk_pipeline...`).
   - `pyproject.toml` lists `"discovery-engine*"`, `"ai-engine*"`, `"risk-engine*"` in `[tool.setuptools.packages.find]`.
2. **Broken container / compose setup (`backend/Dockerfile`, `docker-compose.yml`):**
   - `backend/Dockerfile` copies `discovery-engine`, `ai-engine`, `risk-engine`, and **omits `nexus_domain` and `ai_engine`** completely (`import ai_engine` / `import nexus_domain` would fail with `ModuleNotFoundError` inside Docker).
   - `docker-compose.yml` mounts `./ai-engine:/app/ai-engine` (missing `ai_engine` and `nexus_domain`) and forces `backend` to `depends_on: neo4j: condition: service_healthy`.
3. **Broken frontend lint command:**
   - `frontend/package.json` runs `"lint": "next lint"`, which fails with exit code `1` on Next.js `16.3.6`.
4. **Architectural layering violation:**
   - `discovery-engine/transformers/*.py` and `risk-engine/{blast_radius,concentration,maintainer,simulation}/*.py` import `backend.models.*` instead of `nexus_domain` (violating `docs/team/risk_engine_guide.md`).
5. **Hard Neo4j assumption with no fallback graph store:**
   - `backend/app/dependencies.py` and `graph/` provide no working in-memory NetworkX backend; Neo4j is unimplemented and unavailable without Docker.
6. **Zero wired API / UI functionality:**
   - All FastAPI endpoints return static stubs; `frontend/src/pages/index.tsx` makes no API calls.

---

## 6. Pre-Execution File Move & Delete Plan (Phase 0 Step 3)

Every file to be moved or deleted during Phase 0 restructuring is enumerated below **before** executing any filesystem changes.

### 6.1 Files to MOVE: `discovery-engine/` -> `discovery_engine/` (22 files)
- `discovery-engine/__init__.py` -> `discovery_engine/__init__.py`
- `discovery-engine/pipeline.py` -> `discovery_engine/pipeline.py`
- `discovery-engine/detectors/__init__.py` -> `discovery_engine/detectors/__init__.py`
- `discovery-engine/detectors/ai_model_detector.py` -> `discovery_engine/detectors/ai_model_detector.py`
- `discovery-engine/detectors/api_detector.py` -> `discovery_engine/detectors/api_detector.py`
- `discovery-engine/detectors/cloud_detector.py` -> `discovery_engine/detectors/cloud_detector.py`
- `discovery-engine/detectors/identity_detector.py` -> `discovery_engine/detectors/identity_detector.py`
- `discovery-engine/github/__init__.py` -> `discovery_engine/github/__init__.py`
- `discovery-engine/github/client.py` -> `discovery_engine/github/client.py`
- `discovery-engine/github/rate_limiter.py` -> `discovery_engine/github/rate_limiter.py`
- `discovery-engine/github/repository_fetcher.py` -> `discovery_engine/github/repository_fetcher.py`
- `discovery-engine/parsers/__init__.py` -> `discovery_engine/parsers/__init__.py`
- `discovery-engine/parsers/docker_parser.py` -> `discovery_engine/parsers/docker_parser.py`
- `discovery-engine/parsers/go_parser.py` -> `discovery_engine/parsers/go_parser.py`
- `discovery-engine/parsers/java_parser.py` -> `discovery_engine/parsers/java_parser.py`
- `discovery-engine/parsers/npm_parser.py` -> `discovery_engine/parsers/npm_parser.py`
- `discovery-engine/parsers/python_parser.py` -> `discovery_engine/parsers/python_parser.py`
- `discovery-engine/parsers/terraform_parser.py` -> `discovery_engine/parsers/terraform_parser.py`
- `discovery-engine/transformers/__init__.py` -> `discovery_engine/transformers/__init__.py`
- `discovery-engine/transformers/dependency_transformer.py` -> `discovery_engine/transformers/dependency_transformer.py`
- `discovery-engine/transformers/maintainer_transformer.py` -> `discovery_engine/transformers/maintainer_transformer.py`
- `discovery-engine/transformers/provider_transformer.py` -> `discovery_engine/transformers/provider_transformer.py`

### 6.2 Files to MOVE: `risk-engine/` -> `risk_engine/` (14 files)
- `risk-engine/__init__.py` -> `risk_engine/__init__.py`
- `risk-engine/risk_pipeline.py` -> `risk_engine/risk_pipeline.py`
- `risk-engine/blast_radius/__init__.py` -> `risk_engine/blast_radius/__init__.py`
- `risk-engine/blast_radius/calculator.py` -> `risk_engine/blast_radius/calculator.py`
- `risk-engine/concentration/__init__.py` -> `risk_engine/concentration/__init__.py`
- `risk-engine/concentration/hhi.py` -> `risk_engine/concentration/hhi.py`
- `risk-engine/concentration/monoculture_index.py` -> `risk_engine/concentration/monoculture_index.py`
- `risk-engine/maintainer/__init__.py` -> `risk_engine/maintainer/__init__.py`
- `risk-engine/maintainer/maintainer_risk.py` -> `risk_engine/maintainer/maintainer_risk.py`
- `risk-engine/simulation/__init__.py` -> `risk_engine/simulation/__init__.py`
- `risk-engine/simulation/diversification.py` -> `risk_engine/simulation/diversification.py`
- `risk-engine/simulation/failure_simulator.py` -> `risk_engine/simulation/failure_simulator.py`
- `risk-engine/temporal/__init__.py` -> `risk_engine/temporal/__init__.py`
- `risk-engine/temporal/monoculture_velocity.py` -> `risk_engine/temporal/monoculture_velocity.py`

### 6.3 Files to MOVE: Unique files from `ai-engine/` -> `ai_engine/` (12 files)
- `ai-engine/README.md` -> `ai_engine/README.md`
- `ai-engine/prompts/__init__.py` -> `ai_engine/prompts/__init__.py`
- `ai-engine/prompts/analysis_prompts.py` -> `ai_engine/prompts/analysis_prompts.py`
- `ai-engine/prompts/architecture_prompts.py` -> `ai_engine/prompts/architecture_prompts.py`
- `ai-engine/prompts/dependency_prompts.py` -> `ai_engine/prompts/dependency_prompts.py`
- `ai-engine/prompts/maintainer_prompts.py` -> `ai_engine/prompts/maintainer_prompts.py`
- `ai-engine/prompts/provider_prompts.py` -> `ai_engine/prompts/provider_prompts.py`
- `ai-engine/evaluation/__init__.py` -> `ai_engine/evaluation/__init__.py`
- `ai-engine/evaluation/benchmark.py` -> `ai_engine/evaluation/benchmark.py`
- `ai-engine/evaluation/metrics.py` -> `ai_engine/evaluation/metrics.py`
- `ai-engine/evaluation/test_cases/README.md` -> `ai_engine/evaluation/test_cases/README.md`
- `ai-engine/tests/test_platform_contracts.py` -> `ai_engine/tests/test_platform_contracts.py`

### 6.4 Files to DELETE: Duplicate shims in `ai-engine/` (31 files)
All 31 files below are 1-5 line re-export shims duplicating `ai_engine/` or `nexus_domain/`:
- `ai-engine/__init__.py`
- `ai-engine/agents/analysis_agent.py`
- `ai-engine/agents/graph_agent.py`
- `ai-engine/agents/orchestration_agent.py`
- `ai-engine/embeddings/embedding_provider.py`
- `ai-engine/models/base_model.py`
- `ai-engine/models/model_config.py`
- `ai-engine/models/model_router.py`
- `ai-engine/providers/anthropic_provider.py`
- `ai-engine/providers/base_provider.py`
- `ai-engine/providers/local_provider.py`
- `ai-engine/providers/openai_provider.py`
- `ai-engine/providers/provider_factory.py`
- `ai-engine/schemas/__init__.py`
- `ai-engine/schemas/architecture_schema.py`
- `ai-engine/schemas/dependency_schema.py`
- `ai-engine/schemas/extraction_schema.py`
- `ai-engine/schemas/maintainer_schema.py`
- `ai-engine/schemas/provider_schema.py`
- `ai-engine/schemas/transformation_schema.py`
- `ai-engine/transformers/__init__.py`
- `ai-engine/transformers/architecture_transformer.py`
- `ai-engine/transformers/base_transformer.py`
- `ai-engine/transformers/dependency_transformer.py`
- `ai-engine/transformers/maintainer_transformer.py`
- `ai-engine/transformers/provider_transformer.py`
- `ai-engine/transformers/semantic_transformer.py`
- `ai-engine/validation/confidence.py`
- `ai-engine/validation/consistency_checker.py`
- `ai-engine/validation/evidence_validator.py`
- `ai-engine/validation/schema_validator.py`

*(Empty hyphenated directories `ai-engine/`, `discovery-engine/`, and `risk-engine/` will be removed once their moves/deletions complete.)*

---

## 7. Phase 0 Completion Verification

The move/delete plan in section 6 has been completed. The current repository
contains only the importable `ai_engine`, `discovery_engine`, and
`risk_engine` packages. `nexus_domain` remains the canonical shared-contract
package; it is not a duplicate package to merge.

The graph boundary is now `graph.base.GraphStore`, with
`graph.memory.NetworkXGraphStore` as the zero-infrastructure default and
`graph.neo4j.Neo4jGraphStore` as an optional adapter. FastAPI dependency
injection selects the configured store, defaulting to `GRAPH_BACKEND=memory`.

The following checks were repeated against the completed Phase 0 structure on
2026-12-15:

| Check | Command | Result |
| :--- | :--- | :--- |
| Python test suite | `python -m pytest tests/unit tests/contract tests/integration backend/tests ai_engine/tests -v` | **22 passed**; one FastAPI/TestClient deprecation warning. |
| Architecture validation | `python scripts/validation/validate_architecture.py` | Passed (`Architecture validation: OK`). |
| Docker-free startup | `python scripts/demo.py --check` | Passed; backend `/health` and frontend `/` both returned HTTP 200 with `GRAPH_BACKEND=memory`, and both processes shut down cleanly. |
| Frontend production build | `cd frontend && npm run build` | Passed. |
| Frontend lint | `cd frontend && npm run lint` | **Fails**: the script calls `next lint`, which Next.js 16 no longer supports. This remains a known baseline issue. |

`make demo` is defined in the repository Makefile and invokes the same
Docker-free launcher. GNU Make and Docker are not installed on the audited
Windows host, so the literal `make demo` command could not be executed there;
`python scripts/demo.py --check` is the verified cross-platform equivalent.
The README now documents both paths.

No product features were added during Phase 0. The legacy discovery, risk,
API, AI, seed-data, and frontend layers remain scaffolding as documented
above; later phases must replace those stubs with the co-operative-bank MVP.
