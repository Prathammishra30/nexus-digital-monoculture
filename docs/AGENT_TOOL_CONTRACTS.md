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
