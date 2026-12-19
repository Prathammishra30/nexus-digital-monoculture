# Phase 5D — AI System Capability & Verification Matrix

**Verification Date:** 2026-12-19  
**Evidence:** `artifacts/phase-5d/oracle-verification.json`, `artifacts/phase-5d/cortex-cases.json`, `artifacts/phase-5d/mirror-cases.json`, `artifacts/phase-5d/gateway-smoke.txt`.

---

## 1. Subsystem Classification Matrix

| Component | Source | Execution Type | Status in Runtime | Deterministic / Model-Driven / Simulated | External Credential Dependency | Misleading Claim Risk / Guard |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Counterfactual Engine** | `risk_engine/counterfactual/engine.py` | Graph propagation & exact AND/OR outage simulation | **Enabled (Default)** | **Deterministic** (exact reachability + criticality weights; bounded to 4 simultaneous failures, 400 nodes, 600 edges, 1.5s budget) | None | UI labels outputs as conditional on declared dependencies; no outage probabilities or loss figures. |
| **Ripple Propagation** | `frontend/src/components/ripple.ts` | Client-side animation driven by server `dependency_paths` | **Enabled (Default)** | **Deterministic visualization** (consumes exact backend edge paths; stops at `UNKNOWN`; respects `prefers-reduced-motion`) | None | Pure rendering of backend paths; never computes impact client-side. |
| **Cortex (Supervisor)** | `ai_engine/cortex.py` | Bounded LangGraph state machine (`recursion_limit=26`, step/tool/time budgets) | **Enabled (Default offline)** | **Rule-based / Orchestrated** (`Offline` regex intent parser by default; optional `Gemini` question-only classifier when `LOCAL_DEMO` + `NEXUS_PLANNER=gemini` + `GEMINI_API_KEY`) | Optional `GEMINI_API_KEY` (only for non-upload synthetic `LOCAL_DEMO`) | Uploaded registers force `OFFLINE_DETERMINISTIC` server-side. No raw prompt stored in durable reports. |
| **Aegis (Verifier & Gate)** | `ai_engine/aegis.py` | Per-run tool scope gate + independent metric reconciliation | **Enabled (Default)** | **Deterministic rule-based** (validates exact ID sets, weights, sums, evidence IDs, snapshot hashes, child-scope attenuation) | None | Refuses unauthorized tools, forged claims, and stale snapshots (`403`/`409`/`422`). |
| **Mirror (Self-Observability)** | `ai_engine/mirror.py`, `ai_engine/experiments.py` | Architecture dependency projection + controlled synthetic adapter faults | **Enabled (Default)** | **Simulated / Controlled** (9 synthetic fault cases: timeout, auth, rate limit, temporary, malformed, tool, claim, verification, telemetry; plus `mirror_oracle_unavailable`) | None | Explicitly labeled `CONTROLLED_EXPERIMENT` / `CONFIGURATION_ANALYSIS`; does not disrupt live providers. |
| **Oracle — Heuristic Pruning** | `ai_engine/oracle/features.py`, `ranking.py` | Backup-aware structural pair scoring (`K=4` exact simulations) | **Enabled (Default)** | **Deterministic heuristic** (scores distinct reachable criticality discounted by structurally untouched alternative paths) | None | Returns verified exact outcomes for the `K=4` selected pairs only; marks unexplored pairs explicitly. |
| **Oracle — GFSRT Neural Ranker** | `ai_engine/oracle/model.py`, `research/oracle/results/gfsrt-*.safetensors` | 2-layer PyTorch TransformerEncoder (22,449 params, 3 seeds: 17/41/73) | **DISABLED (Experimental NO-GO)** | **Model-driven (trained on synthetic simulator labels)** | None (local `.safetensors`, `torch` only in `.venv-oracle`) | Strictly gated off (`neural_enabled: false`). UI shows `EXPERIMENTAL · NO-GO`. |
| **Oracle — MLP Baseline** | `ai_engine/oracle/model.py`, `research/oracle/results/mlp-*.safetensors` | Matched non-attention MLP (5,361 params, 3 seeds: 17/41/73) | **DISABLED (Research baseline)** | **Model-driven (synthetic labels)** | None | Research comparison only; never activated on default path. |
| **AI Agents & Tools** | `ai_engine/aegis.py`, `backend/services/gateway.py` | Typed Pydantic-validated read/simulation tools (`TOOLS` allowlist) | **Enabled (Bounded)** | **Deterministic tool execution** | None | No external purchases, real vendor changes, or code execution. |
| **Gemini External Provider** | `ai_engine/providers/investigation.py` | `google-genai` HTTP call (`timeout=2500 ms`, `attempts=1`, `Intent` JSON schema) | **UNVERIFIED / Fallback Active** | **External LLM (question intent only)** | `GEMINI_API_KEY` + `NEXUS_GEMINI_MODEL` (absent in lab) | Safe deterministic fallback verified via fault injection; **live API unverified**. |
| **Legacy Model Router / Stubs** | `ai_engine/providers/{openai,anthropic,local}_provider.py` | Interface placeholders (`OpenAIProvider`, `AnthropicProvider` subclass `LocalProvider`) | **Unused / Stub** | **Placeholder only** (zero outbound SDK calls) | None | Not wired into Cortex, API, or UI. |

---

## 2. Oracle Experimental Gate Re-Evaluation (Why NO-GO Remains Enforced)

Fixed pre-evaluation promotion criteria (`docs/ORACLE_EVALUATION.md`):
1. Mean `GFSRT` Recall@4 across 3 seeds must exceed strongest non-transformer baseline by **>= +0.05** on **both** `test` and `regional` partitions.
2. Mean end-to-end `GFSRT` time must be **<= 1.25x** the strongest deterministic recall baseline (`pruning`) on each partition.

Recomputed independently from `research/oracle/results/benchmark.json` (136 graphs, 5,129 exact pairs, `artifacts/phase-5d/oracle-verification.json`):

| Split | GFSRT Recall@4 | MLP Recall@4 | Pruning Recall@4 | Delta (GFSRT − Best Other) | Recall Gate (>= +0.05) | GFSRT ms | Pruning ms | Ratio | Latency Gate (<= 1.25x) |
| :--- | ---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: | :---: |
| **test** (16 graphs) | 0.7188 | 0.6823 | **1.0000** | **−0.2812** | **FAIL** | 5.969 | 4.924 | 1.212x | PASS |
| **regional** (12 graphs) | 0.7083 | 0.6042 | **1.0000** | **−0.2917** | **FAIL** | 6.580 | 4.856 | 1.355x | **FAIL** |
| **incomplete** (12 graphs, stress) | 0.2500 | 0.3264 | **0.3958** | **−0.1458** | **FAIL** | 5.654 | 4.367 | 1.295x | **FAIL** |

**Decision:** Retain **NO-GO**. Evidence strictly supports keeping deterministic backup-aware pruning as the sole default ranking path.

---

## 3. Checkpoint Integrity, Determinism, and Warning Closure

- **6/6 checkpoints verified** in `.venv-oracle` (`mlp-17/41/73`, `gfsrt-17/41/73`): exact SHA-256 digest match, clean `safetensors` strict load, `105` predictions on `register-v1`, **100% deterministic** across repeated inference calls.
- **Cold-start vs warm-load latency:** first PyTorch import/load `mlp-17`: `5363.74 ms`; subsequent warm loads: `2.06–14.0 ms`; single-graph inference: `30.24–181.36 ms`.
- **Tamper / failure handling verified:** corrupted checkpoint rejected (`ValueError`), missing artifact / schema mismatch / NaN prediction / timeout / missing `torch` all safely fall back to `ORACLE_FALLBACK` (and `scripts/backup_manager.py` verified `ai_checkpoint_rollback_drill()`).
- **NetworkX directed hash warning resolved at source:** `tests/unit/test_oracle.py` replaced `nx.weisfeiler_lehman_graph_hash(dag, ...)` (which unconditionally emits `UserWarning` on directed graphs in NetworkX 3.5+) with `_directed_wl_hash()` using `hashlib.blake2b` tracking sorted in-edge and out-edge labels separately. Zero warnings emitted, zero warning filters added.

---

## 4. UI Honesty Review

Inspected `frontend/src/components/Intelligence.tsx`, `Governance.tsx`, and `pages/index.tsx`:
- Cortex explicitly badges active mode (`Offline engine` vs `Gemini configured`) and renders claim status (`VERIFIED` / `CONDITIONAL`) with evidence IDs.
- Oracle explicitly states `EXPERIMENTAL · NO-GO`, `Not approved for default neural ranking`, `Recorded checkpoint present, not loaded`, and explains why deterministic pruning is used.
- Mirror labels every experiment `Synthetic adapter faults only. No real provider is disrupted.` and distinguishes `CONFIGURATION_ANALYSIS`, `LIVE_OBSERVATION`, and `CONTROLLED_EXPERIMENT`.
- No UI copy claims failure probabilities, financial loss estimates, autonomous remediation, regulatory compliance, or live Gemini accuracy.

---

## 5. Gemini Integration Blocker

Live Gemini API verification was **NOT RUN** because no authorized `GEMINI_API_KEY`, `NEXUS_GEMINI_MODEL`, or approved external-data testing environment was provided. Deterministic offline planning and fault-injected fallback (`FALLBACK_DETERMINISTIC` with identical verified numeric outputs) are fully verified.
