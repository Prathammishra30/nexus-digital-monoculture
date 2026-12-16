# Cortex · Phase 4A

Run `python -m scripts.gateway_smoke` for a loopback demonstration. With the API running, issue a bearer session as described in [the gateway guide](API_ARCHITECTURE.md). POST /api/v1/intelligence/investigate with {"question":"What happens if Shared TSP C becomes unavailable for 12 hours?"} on register-v1. On complete-v2 ask "Does our backup provider actually protect us?" Use investigation_id at GET /api/v1/intelligence/runs/{run_id} and append /events for ordered spans. GET /api/v1/intelligence/models/status reports configuration only. There is no /ai/ask route.

## Execution

ai_engine/cortex.py compiles a LangGraph StateGraph for each investigation. A Pydantic State carries the question, snapshot, intent, tasks, evidence, findings, comparisons and outcome. A private per-run Gate holds authorization, timers, step counts and trace state outside serializable graph channels. No checkpoints, callbacks to external systems or shared conversation memory are required.

The supervisor classifies the request and sends work to discovery. Every nonterminal worker returns to the supervisor with a revised queue. Discovery resolves exact case-insensitive dependency labels or IDs. Multiple or absent matches require clarification. Risk selects the largest qualifying SPOF by institutions losing critical services with deterministic ID tie-breaking, or simulates a named failure. Region outages use the same tool. Multi-institution results trigger a common-mode check. HHI requests use direct verified primary allocations. Regulatory requests retrieve local clauses with applicability and limitations. Generic conversation, multi-target natural language and open-ended report rewriting are outside the supported grammar.

A backup question first searches the current graph for a documented common-mode pair. Zero or multiple pairs require clarification. Risk simulates the shared upstream failure. The proposer selects the declared backup. Challenger checks both paths and replays the scenario. If the service fails, it rejects the original backup and queues remaining vendors in stable identifier order, excluding existing providers. Mitigation ranks the bounded hypothetical comparisons by exact impact reduction. Node selection is adaptive, while the roles are deterministic functions. They share the same mathematical engine.

The validator produces structured claims and a template report. Unknowns stay visible. An invalid tool response cannot become a completed finding. A single provider error can switch to offline classification. A budget failure terminates the run. The session retains four reports and Phase 3 retains six simulations independently. Re-run when evidence has expired.

## Framework references

Implementation uses [LangGraph conditional edges](https://docs.langchain.com/oss/python/langgraph/graph-api), the [LangGraph project](https://github.com/langchain-ai/langgraph), [LangChain tools](https://docs.langchain.com/oss/python/langchain/tools) and the [Google Gen AI Python SDK](https://googleapis.github.io/python-genai/). See [evaluation](AI_EVALUATION.md) for what was exercised. The hypothesis is that checking proposed alternatives against shared dependencies improves decisions. The test cases cannot establish research novelty or superiority.
