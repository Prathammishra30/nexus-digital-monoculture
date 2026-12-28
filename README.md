# NEXUS

**Local synthetic demonstration only.** Read the [Phase 5C release assessment](docs/production-readiness/final-readiness-report.md), [PowerShell verification guide](docs/production-readiness/commands.md), [security boundary](SECURITY.md) and [asset notices](ASSET_LICENSES.md). The dashboard footer links to four draft policies and End session. Production and staging settings are intentionally refused.

## NEXUS for Co-operative Banks

**Which single vendor can switch off your bank?** Explore a SYNTHETIC register across 25 fictional institutions. Inspect a provider, simulate failure, separate outages from uncertain outcomes and check claim evidence. The guided comparison uses a separate backup fixture. This demonstration cannot certify compliance or establish actual banking reliability.

With Python 3.14 in a virtual environment and Node 24 or later, install dependencies once.

```sh
python -m pip install -r requirements-phase4a.lock
npm --prefix frontend ci
python scripts/demo.py
```

Alternatively run `make demo` after installation. Open [the local observatory](http://127.0.0.1:3000) and choose **Demo Mode**. Use fictional records only. The default workflow runs locally without Docker, Gemini credentials, PyTorch or a database.

For the [account preview](docs/ACCOUNT_ACCESS.md), run `python scripts/demo.py --accounts`. Choose **Sign in** for a personal session or **Try the bank demo** for a separate synthetic guest workspace. The local inbox accepts fictional contacts only.

For the screening, follow the [two-minute recording script and judge questions](docs/SUBMISSION.md). On Overview choose a bank, select a service and click **Trace dependency**. **Demo Mode** is a separate guided route. The backup comparison always uses a separate synthetic example.

### Nexus AI

Read the [agent guide and page-action table](docs/NEXUS_AGENT.md) for provider setup, tool coverage, manual steps, deployment authentication and limits. Try `choose Bank 02 UPI then fail it`, followed by `now show that one`. Stop cancels outstanding work. Retry submits the request again. Session memory resets on reload. Only fictional questions should be sent to a configured planner.

Click **Nexus AI**, press Ctrl+K or Cmd+K, or type `Nexus,` outside an input. Try `explain the graph`, `what is broken`, `highlight Shared TSP C`, `fail the biggest vendor`, then `generate a report`. The biggest vendor is ranked by distinct institutions losing critical services among qualifying providers. An exact tie is resolved by identifier. Unless specified, the simulation duration is 12 hours. A generated report uses the active register outage. Use Reports for the separate mitigation fixture.

Offline commands use an indexed project guide, session-scoped graph reads and exact tools. The health check checks current graph references and verification flags only. Prefix a fictional question with `investigate` to use the existing Cortex provider policy. The recording launcher forces offline execution. Rebuild citations after changing source using `python scripts/build_project_guide.py`. The static index contains reviewed explanations and symbol/import summaries, never unrestricted file contents. The theme follows system preferences until you toggle it. Only that explicit preference is remembered in local storage.

For a production-build rehearsal run `python scripts/demo.py --recording`. See the [recording guide](docs/RECORDING_GUIDE.md) and [150-second script](docs/DEMO_SCRIPT.md). Local development forwards an unset API base to port 8000. Production needs a same-origin gateway or `NEXT_PUBLIC_API_URL` set before building.

[Browser verification and screenshots](docs/PHASE_5B4_VERIFICATION.md) · [Interface architecture](docs/FRONTEND_ARCHITECTURE.md) · [Security boundaries](docs/FRONTEND_SECURITY.md)

![Synthetic modeled impact of a shared provider failure](docs/screenshots/5b4/kill-switch.png)

## Phase 5B.1 · backend recovery

The HTTP server uses SQLite in `.nexus` for short-lived, server-selected synthetic sessions. No database installation is needed. Start a single worker from a writable directory. Set `NEXUS_STATE_DIR` to select another private directory. Local uploaded registers stay in memory and PUBLIC_DEMO disables uploads. A browser refresh starts a new session. API clients holding the original unexpired bearer can recover synthetic results across a backend restart.

Read the [backend audit](docs/BACKEND_MATURITY_AUDIT.md), [test and latency record](docs/BACKEND_VERIFICATION.md), [API changes](docs/API_ARCHITECTURE.md), [operating limits](docs/SECURITY_LIMITATIONS.md) and [Git integration report](docs/GIT_INTEGRATION_REPORT.md).

## Digital Monoculture & Systemic Risk Observatory

The broader NEXUS research vision explores hidden dependency concentration across modern software ecosystems and common points of failure across applications, packages, APIs, cloud providers, AI models, infrastructure, and maintainers.

### Core Question

> How independent is the digital ecosystem really?

## Current Co-operative-Bank MVP Mode

The primary input is a local **Institution Vendor Register**: institution,
service, direct vendor, category, criticality, and optional sub-vendor or
hosting-region observations. It loads deterministically into the default
in-memory graph without scanning third-party systems or calculating risk
scores. The legacy GitHub Software Supply Chain mode remains in place as a
secondary scaffold.

The supplied [synthetic co-operative-bank fixture](datasets/samples/coop_banks_demo.csv)
is explicitly not real bank or vendor data. See
[the register model and regulatory boundaries](docs/INSTITUTION_VENDOR_REGISTER.md)
before using this mode with an institution-supplied register.

## Engineering Status

The verified NEXUS 2.0 implementation plan, current limitations, threat model,
and research boundaries are documented in
[NEXUS_V2_ARCHITECTURE.md](docs/NEXUS_V2_ARCHITECTURE.md),
[THREAT_MODEL.md](docs/THREAT_MODEL.md), and
[ENGINEERING_DECISIONS.md](docs/ENGINEERING_DECISIONS.md). The bank workflow now connects the exact simulator, offline investigation, evidence review, controlled Mirror experiments and Oracle research records. Neural ranking remains experimental and disabled.

### Planned Core Pipeline

GitHub Repositories
→ Dependency Discovery
→ Transformation
→ Dependency Graph
→ Concentration Analysis
→ Failure Simulation
→ Risk Visualization

### Key Areas

- Dependency Concentration
- Common-Mode Failure
- Cloud & API Dependency
- AI Model Dependency
- Maintainer Concentration
- Temporal Risk / Monoculture Velocity
- Blast Radius Analysis

### Tech Stack

- Python
- FastAPI
- NetworkX (default) / optional Neo4j adapter
- React / Next.js
- Docker (optional)
- GitHub API

---

## The 9 Core Layers

1. **Application Layer**: User-facing services and analyzed GitHub codebases.
2. **Package Layer**: Direct and transitive open source packages (NPM, PyPI, Maven, Go).
3. **API Layer**: Third-party external SaaS APIs (Stripe, Twilio, SendGrid, Datadog).
4. **Cloud Layer**: Hyperscalers and hosting infrastructure (AWS, GCP, Azure, Cloudflare).
5. **AI Model Layer**: Foundation models, embedding providers, and vector databases (OpenAI, Anthropic, Hugging Face).
6. **Identity Layer**: Centralized authentication and IAM services (Auth0, Okta, Firebase Auth, Cognito).
7. **Infrastructure Layer**: Container base images and deployment orchestration (Docker, Kubernetes, Terraform).
8. **Data Layer**: Managed storage, cloud databases, and data warehouse platforms.
9. **Human / Maintainer Layer**: Critical open-source maintainers, committers, and bus-factor exposure.

---

## Directory Architecture

```
nexus-digital-monoculture/
│
├── backend/                  # FastAPI Application & Domain Services
│   ├── app/                  # Configuration, server setup, dependency injection
│   │   ├── config.py
│   │   ├── dependencies.py
│   │   └── main.py
│   ├── api/                  # API routers and versioned endpoints
│   │   ├── routes/           # Domain-specific route controllers
│   │   │   ├── repositories.py
│   │   │   ├── dependencies.py
│   │   │   ├── risk.py
│   │   │   └── simulation.py
│   │   └── router.py
│   ├── models/               # Pydantic domain models across 9 layers
│   │   ├── repository.py
│   │   ├── dependency.py
│   │   ├── provider.py
│   │   ├── maintainer.py
│   │   └── risk.py
│   ├── services/             # Core business logic orchestrators
│   │   ├── repository_service.py
│   │   ├── dependency_service.py
│   │   ├── graph_service.py
│   │   └── risk_service.py
│   └── tests/                # Backend API smoke tests
│
├── discovery_engine/         # Discovery & Ingestion Engine
│   ├── github/               # GitHub API client & manifest fetcher
│   │   ├── client.py
│   │   └── repository_fetcher.py
│   ├── parsers/              # Multi-ecosystem manifest & lockfile parsers
│   │   ├── npm_parser.py
│   │   ├── python_parser.py
│   │   ├── java_parser.py
│   │   ├── go_parser.py
│   │   ├── docker_parser.py
│   │   └── terraform_parser.py
│   ├── transformers/         # Canonical entity normalizers
│   │   ├── dependency_transformer.py
│   │   ├── provider_transformer.py
│   │   └── maintainer_transformer.py
│   ├── detectors/            # Hidden external dependency detectors
│   │   ├── api_detector.py
│   │   ├── cloud_detector.py
│   │   ├── ai_model_detector.py
│   │   └── identity_detector.py
│   └── pipeline.py           # Discovery orchestration pipeline
│
├── risk_engine/              # Systemic Risk & Resilience Analytics
│   ├── concentration/        # Market & dependency concentration (HHI)
│   │   ├── hhi.py
│   │   └── monoculture_index.py
│   ├── maintainer/           # Human bus-factor & sustainment risk
│   │   └── maintainer_risk.py
│   ├── blast_radius/         # Reverse reachability & impact calculation
│   │   └── calculator.py
│   ├── simulation/           # Cascading failure simulator & diversification
│   │   ├── failure_simulator.py
│   │   └── diversification.py
│   ├── temporal/             # Rate of monoculture convergence over time
│   │   └── monoculture_velocity.py
│   └── risk_pipeline.py      # Risk assessment orchestration pipeline
│
├── graph/                    # Graph Persistence Layer (NetworkX default, Neo4j adapter)
│   └── neo4j/
│       ├── schema/           # Cypher constraints and performance indexes
│       │   ├── constraints.cypher
│       │   └── indexes.cypher
│       ├── queries/          # Reusable analytics Cypher queries
│       │   ├── dependencies.cypher
│       │   ├── common_roots.cypher
│       │   └── blast_radius.cypher
│       └── client.py         # Neo4j driver connection pool & query runner
│
├── frontend/                 # Observability Dashboard (React / Next.js)
│   ├── src/
│   │   ├── components/       # Graph visualizers, scorecards, metric cards
│   │   ├── pages/            # Views (Ecosystem, Repo Detail, Simulation)
│   │   ├── services/         # API client bindings to backend
│   │   ├── hooks/            # Custom state and query hooks
│   │   ├── types/            # TypeScript schemas mirroring backend models
│   │   └── utils/            # Graph rendering and math utilities
│   ├── public/               # Static assets and icons
│   └── README.md
│
├── datasets/                 # Repository dumps, processed graphs & sample manifests
│   ├── raw/
│   ├── processed/
│   └── samples/
│
├── docs/                     # Documentation
│   ├── architecture/         # Layer architecture & design specifications
│   ├── research/             # Mathematical formulations (HHI, Entropy, Velocity)
│   └── api/                  # REST API endpoint reference
│
├── tests/                    # Global Test Suites
│   ├── unit/                 # Unit tests for parsers & risk algorithms
│   ├── integration/          # Multi-module pipeline tests
│   └── fixtures/             # Reusable manifest fixtures
│
├── scripts/                  # Operations & Maintenance Scripts
│   ├── setup/                # Database initialization (Neo4j schema)
│   └── data/                 # Sample graph data seeder
│
├── .env.example              # Environment variables template
├── docker-compose.yml        # Orchestration for Backend, Neo4j, and Frontend
├── requirements.txt          # Python runtime dependencies
└── pyproject.toml            # Python packaging and tool configuration
```

---

## Module Ownership & Developer Division of Labor

The project is structured into clear, independently assignable ownership areas:

| Module Area | Directory Path | Core Focus & Responsibilities | Key Files Ready to Own |
| :--- | :--- | :--- | :--- |
| **Backend & API** | `backend/` | REST API routes, Pydantic schemas, dependency injection, and service orchestrators. | `backend/app/main.py`, `backend/api/routes/*.py`, `backend/services/*.py` |
| **Discovery Engine** | `discovery_engine/` | GitHub manifest retrieval, multi-language package parsing, provider & identity detection. | `discovery_engine/parsers/*.py`, `discovery_engine/detectors/*.py`, `discovery_engine/pipeline.py` |
| **Risk Engine** | `risk_engine/` | Quantitative models: HHI, monoculture index, blast radius, maintainer bus factor, and failure simulation. | `risk_engine/concentration/*.py`, `risk_engine/blast_radius/calculator.py`, `risk_engine/simulation/*.py` |
| **Graph Database** | `graph/` | In-memory NetworkX store (default) + optional Neo4j adapter, Cypher schemas & queries. | `graph/base.py`, `graph/memory/networkx_store.py`, `graph/neo4j/adapter.py` |
| **Frontend Dashboard** | `frontend/` | Next.js / React dashboard, interactive dependency graphs, risk scorecards, and simulation controls. | `frontend/src/services/api.ts`, `frontend/src/types/index.ts`, `frontend/src/pages/` |
| **Data & Operations** | `datasets/`, `scripts/` | Benchmark manifests, test fixtures, database initialization scripts, and data seeders. | `scripts/setup/init_neo4j.py`, `scripts/data/seed_sample_data.py` |

---

## Quickstart & Local Setup

### 1. Environment configuration

The local synthetic demo requires no environment file. Keep server credentials outside the frontend.

### 2. Python Virtual Environment

```bash
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows PowerShell
.venv\Scripts\Activate.ps1

python -m pip install -r requirements-phase4a.lock
```

### 3. Run the Docker-Free Demo (Recommended)

Install the frontend dependencies once:

```bash
cd frontend
npm ci
cd ..
```

Then start both the FastAPI backend and Next.js frontend with the in-memory
NetworkX graph store:

```bash
make demo
```

If GNU Make is not installed (for example, on a default Windows PowerShell
installation), use the equivalent cross-platform launcher:

```bash
python scripts/demo.py
```

For a non-interactive startup verification, run `python scripts/demo.py --check`.
Neither command requires Docker or Neo4j.

### 4. Running Backend Locally

```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```
Interactive API documentation will be accessible at `http://localhost:8000/docs`.

### 5. Optional: Running via Docker Compose

```bash
docker compose up -d neo4j
python scripts/setup/init_neo4j.py
docker compose up --build
```

## Phase 3 synthetic HTTP demo

Follow [installation and startup](docs/DEPLOYMENT.md) using requirements-phase4a.lock on this branch. Run `python -m scripts.gateway_smoke` to exercise both synthetic fixtures over loopback without AI credentials or Docker. See the [API workflow](docs/API_ARCHITECTURE.md), [security boundaries](docs/API_SECURITY.md) and [verification record](docs/PHASE_3_VERIFICATION.md). Keep local mode on loopback and use fictional inputs only.

## Phase 4A offline investigation

Install `python -m pip install -r requirements-phase4a.lock` in a clean Python 3.14 environment. Run `python -m scripts.gateway_smoke` for actual HTTP investigations and `python -m ai_engine.evaluation.cortex_cases` for the controlled evaluation. No Docker or API key is required. See [Cortex](docs/CORTEX_ARCHITECTURE.md), [Aegis](docs/AEGIS_VERIFICATION.md) and [verification](docs/PHASE_4A_VERIFICATION.md). Earlier phase lockfiles reproduce historical revisions only.

## Phase 4B Mirror

Use the Phase 4A lockfile. Run `python -m scripts.gateway_smoke` for real loopback HTTP verification of the three controlled SYNTHETIC scenarios, then `python -m ai_engine.evaluation.mirror_cases` for nine fault cases and a local benchmark. Read the [architecture](docs/MIRROR_ARCHITECTURE.md), [experiment guide](docs/RESILIENCE_EXPERIMENTS.md) and [verification](docs/PHASE_4B_VERIFICATION.md). No live provider or database is required.

## Phase 4C · Oracle research

The ordinary demo still uses requirements-phase4a.lock and runs without PyTorch. In a register-v1 session, POST {} to /api/v1/oracle/investigate. The server ranks failure pairs deterministically and verifies up to four with the exact engine. Run `python -m scripts.gateway_smoke` to exercise the flow without Docker.

The experimental transformer failed the [deployment gate](docs/ORACLE_EVALUATION.md). Training, replay and local neural inference are separate research commands. See [model card](docs/ORACLE_MODEL_CARD.md), [dataset](docs/ORACLE_DATASET_CARD.md), [architecture](docs/ORACLE_ARCHITECTURE.md) and [verification](docs/PHASE_4C_VERIFICATION.md).
