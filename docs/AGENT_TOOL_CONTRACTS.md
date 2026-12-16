# Scoped internal tools

backend.services.gateway.tool_contracts() publishes input and result JSON schemas, required permission, snapshot scope, limits, effects and evidence policy. Gateway.execute is the shared enforcement point. Keep the gateway and parent credential in trusted server code.

```python
from backend.services.gateway import Gateway

gateway = Gateway("PUBLIC_DEMO")
parent = gateway.issue("complete-v2")
child = gateway.issue(parent=parent, scopes=["dataset:read"])
node = gateway.execute(child, "inspect_dependency", {"id": "vendor:tsp"})
assert node.findings["label"] == "vendor:tsp"
```

Each child receives its own run store and a snapshot fixed at delegation. It expires with the parent. Never delegate upload or expose issue to a model. Upload is an HTTP adapter operation with separate raw bytes. Graph, dependency inspection and concentration require dataset:read. Summary includes SPOF search and requires simulation:execute, as do failure, common-mode and minimal-set queries. Comparison requires mitigation:execute. Evidence, regulatory, investigation and report reads have distinct scopes. Tool errors raise HTTPException or validation errors. Reject unknown names and extra fields. Treat findings as operation-specific data inside the common Result envelope. Independent claim validation and orchestration remain Phase 4A work.

## Phase 4A allowlist

Aegis binds StructuredTool instances per authorized call. The gateway tool_contracts() registry supplies input and output schemas, effect, budget, permission, evidence policy and scope. Workers receive no credential arguments.

| Role | Allowed names |
| --- | --- |
| discovery | graph, inspect_dependency |
| risk | get_graph_summary, calculate_concentration, find_single_points_of_failure, simulate_dependency_failure, minimal |
| challenger | detect_common_mode_failure, simulate_dependency_failure, inspect_dependency, calculate_concentration |
| mitigation | compare_mitigation |
| regulatory | retrieve_regulatory_reference |
| validator | retrieve_evidence, simulation |

The gateway name minimal corresponds to minimal failure sets. Registration alone does not schedule a tool. Supervisor and proposer do not execute tools. The model never receives the registry or credentials.
