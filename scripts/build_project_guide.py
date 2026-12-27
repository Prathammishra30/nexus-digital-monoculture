"""Build an offline code map. No arbitrary reads through the running app."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "frontend/src/services/project-guide.json"
# Reviewed descriptions only. Never copy source text, environment or data.
GUIDE = {
    "README.md": ("Which single vendor", "NEXUS traces shared providers across synthetic co-operative banks. Pick a bank, trace its service and simulate an outage. The results describe this register only.", "Overview → Synapse → Kill Switch → Reports"),
    "frontend/src/components/NexusAI.tsx": ("function NexusAI", "Nexus AI plans bounded actions and renders measured results. It supports offline execution, Gemini and Claude. Only indexed metadata is searchable.", "planner.ts → agentTools.ts → perform.ts → evidence"),
    "frontend/src/services/planner.ts": ("async function prepare", "Checks a question, uses the chat endpoint or resolves local intent. Only structured tools enter the loop.", "NexusAI → prepare → resolvePiece"),
    "ai_engine/providers/assistant.py": ("async def chat", "Validates a plan from Gemini or Claude. The offline path returns control to the local planner.", "POST /intelligence/chat → chat → Plan"),
    "frontend/src/services/commands.ts": ("function plan(", "The command parser resolves an exact target or ranks providers by institutions losing critical services. Health checks read the current graph.", "plan → NexusAI → simulation or evidence"),
    "risk_engine/concentration/systemic.py": ("class RegisterConcentrationAnalyzer", "Risk analysis measures concentration using service allocations. HHI sums squared percentage shares. This does not measure transaction volumes.", "register → concentration → Risk Analysis"),
    "frontend/src/components/VendorIndex.tsx": ("function VendorIndex", "Data Sources filters registered providers and opens the selected node in Synapse.", "Workspace → VendorIndex → Synapse"),
    "frontend/src/components/Review.tsx": ("function Review(", "The review queue lets you reorder personal priorities without editing calculated rankings.", "Overview → Review → local order"),
    "frontend/src/components/Graph.tsx": ("function GraphView", "Synapse draws the register with Cytoscape. A bank links to services, then vendors and declared upstream dependencies. Select a node to inspect the path.", "api.ts → GraphView → ripple.ts"),
    "frontend/src/components/ripple.ts": ("function signals", "Ripple follows graph edges for selection and animates reported failure paths without changing the simulation.", "Graph.tsx → signals → animate"),
    "frontend/src/components/Visual.tsx": ("function Overview", "Overview lists modeled exposure and lets you trace a bank to a recorded provider.", "Workspace → Synapse → Kill Switch"),
    "frontend/src/pages/dashboard.tsx": ("function Home", "Home owns navigation, active sessions and cancellation of stale operations.", "api.ts → Home → view components"),
    "frontend/src/services/api.ts": ("class Client", "Client scopes requests to a session and checks the graph snapshot on responses.", "workspace → Client → FastAPI"),
    "frontend/src/components/Governance.tsx": ("function Reports", "Reports export a selected simulation or a separate backup comparison.", "Reports → gateway.py → local download"),
    "risk_engine/counterfactual/engine.py": ("def simulate(", "The exact simulator evaluates failed dependencies and separates unavailable services from uncertain ones.", "GraphSnapshot → simulate → dependency paths"),
    "risk_engine/counterfactual/mitigation.py": ("def compare_mitigation", "Mitigation compares a baseline with a modified graph. The demonstration uses a separate backup fixture.", "interventions → simulate → comparison"),
    "backend/services/gateway.py": ("def ingest", "Register upload validates CSV or JSON before creating a graph. Only use fictional data.", "ingest → InstitutionVendorRegister → NetworkX"),
    "backend/api/gateway.py": ("def report(", "The report endpoint checks snapshot consistency and escapes embedded evidence in HTML.", "simulation → concentration → HTML or JSON"),
    "ai_engine/cortex.py": ("def workflow", "Cortex coordinates bounded investigation steps. The model classifies intent while tools calculate the results.", "provider → risk → challenger → Aegis"),
    "ai_engine/providers/investigation.py": ("def configured", "The planner selects local intent rules unless the optional server-side Gemini configuration is enabled.", "configured → Offline or Gemini → Cortex"),
    "ai_engine/aegis.py": ("def verify(", "Aegis checks findings against graph evidence and recalculated metrics.", "Gate → verify → Cortex"),
    "ai_engine/mirror.py": ("def resilience", "Mirror models the application's dependencies and tests controlled provider faults.", "telemetry → graph → resilience"),
    "ai_engine/oracle/ranking.py": ("def rank(", "Oracle suggests candidates for exact investigation. Learned ranking is experimental and disabled in this demo.", "candidate ranking → exact verification"),
    "scripts/demo.py": ("def main(", "The demo launcher starts a loopback API and frontend and checks readiness.", "FastAPI → Next.js"),
}


def build():
    records = []
    for path, (anchor, purpose, links) in GUIDE.items():
        lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
        number = next(i for i, line in enumerate(lines, 1) if anchor in line)
        records.append(dict(path=path, line=number, purpose=purpose, links=links))
    # Derive additional connections from static imports and declarations only.
    for root in ["backend", "ai_engine", "graph", "nexus_domain", "risk_engine", "discovery_engine", "frontend/src"]:
        for file in sorted((ROOT / root).rglob("*")):
            path = file.relative_to(ROOT).as_posix()
            if path in GUIDE or file.suffix not in {".ts", ".tsx", ".py"}:
                continue
            if file.resolve() != file or not re.fullmatch(r"[\w./-]+", path):
                continue
            if re.search(r"(^|/)(tests?|__\w+|\.|credentials|secrets?|private|env|keys?)", path, re.I):
                continue
            text = file.read_text(encoding="utf-8")
            symbols = list(re.finditer(r"^(?:export (?:default )?)?(?:async )?(?:function|class|def) (\w+)", text, re.M))
            if not symbols:
                continue
            imports = re.findall(r"""^(?:from |import |.*? from ["'])([.\w/-]+)""", text, re.M)
            records.append(dict(path=path, line=text.count("\n", 0, symbols[0].start()) + 1,
                                purpose="Defines " + ", ".join(m[1] for m in symbols[:5]) + ".",
                                links="Imports " + ", ".join(imports[:4]) if imports else "No indexed imports."))
    return records


if __name__ == "__main__":
    OUTPUT.write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
