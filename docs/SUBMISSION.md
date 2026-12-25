# NEXUS for Co-operative Banks

## Before recording

Use the locked Python environment and installed Node dependencies from README.md. From the repository root in PowerShell run `.\.venv-phase4\Scripts\python.exe scripts/demo.py --recording` if using this workstation's environment. With an activated environment use `python scripts/demo.py --recording`. Allow the production build to finish. Open http://127.0.0.1:3000 in a fresh window. Keep the terminal running. Use 1920 × 1080 and choose the theme that reads best on the projector. Keep the SYNTHETIC label visible. The two-minute route below is manual. The separate Demo Mode tour follows its own nine steps.

## Two-minute recording

|Time|Action|Say|
|---|---|---|
|0:00–0:15|Show Overview and point to the question.|Which single vendor can switch off your bank? A register tells you who supplies a service. It takes a network view to see how many other banks would lose that service at the same time. These 25 banks are fictional.|
|0:15–0:31|Choose Bank 02, then CBS and UPI in turn. Leave UPI selected. Click Trace dependency.|For this bank, the CBS provider is shared across 13 banks losing critical service in the model. Switch to UPI. Shared TSP C puts 12 banks in scope. Here are the links behind that count.|
|0:31–0:50|Click Simulate selection. Keep 12 hours and click Run simulation. Let the graph settle.|We simulate a provider failure without contacting the provider. Twelve institutions lose 12 critical services. Another 38 services are indeterminate. Missing hosting evidence cannot establish safety. The duration is an input, not a recovery forecast.|
|0:50–1:05|Open Failure paths and Source evidence. Expand one record. Click Open report.|You can follow an affected service back to its dependency and inspect the evidence. A board can review the modeled outcomes, assumptions and unknowns together.|
|1:05–1:23|Open Mitigation from navigation. Click Test independent backup. Point at the shared region and comparison.|Two vendors can still fail together if they share a region. In this separate UPI example, an independent backup reduces the modeled criticality-weighted impact from five to zero. This is a hypothetical comparison.|
|1:23–1:42|Press Ctrl+K, type “fail the biggest vendor” and press Enter. Point at the receipt and counters.|Nexus AI selects the vendor affecting the most banks with critical outages, then runs the simulator. CBS Provider A affects 13 banks. The calculation comes from the graph, and the command works offline.|
|1:42–2:00|Open Mirror and run the provider failure experiment. Show the fallback result.|What if our own AI provider goes down? This controlled experiment records a fallback. The investigation can still use local rules and exact calculations. Our next step is to validate dependency completeness and real failover readiness with bank teams.|

## Five judge questions

1. **Did you use real bank data?** No. The sample contains 25 fictional institutions. No bank or vendor was scanned. A real pilot would require authorized registers, data protection controls and validation by the service owners.
2. **What does the biggest vendor mean?** We rank qualifying providers by distinct institutions losing at least one critical service. The default threshold is two institutions and criticality four or higher. This is modeled exposure, not market share or failure probability.
3. **Why use AI when the calculations are deterministic?** The assistant locates evidence and runs bounded actions. Cortex supports intent planning and verification. The model never calculates impact. The experimental neural ranker remains disabled.
4. **Why would a second vendor fail to help?** Independent contracts can still depend on the same upstream service or hosting region. We compare declared ready alternatives under a specific scenario. Operational recovery needs a real drill.
5. **Can you certify compliance or deploy this today?** No. Source references and dependency paths support review. They do not establish complete data flows or compliance. This release is a local synthetic demo. A pilot needs validated input, security review and operational testing.

## Operator fallback

If a session expires, start a new session and reload the sample. If language assistance is unavailable, use the bank selector and simulation controls directly. Never pass off a saved screenshot as a live result. Keep the test-only developer review launcher closed while recording.
