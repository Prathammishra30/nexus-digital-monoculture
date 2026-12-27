import { useState } from "react";
import {
  ScanSearch,
  FileJson,
  Sparkles,
  Database,
  Network,
  ChartNoAxesColumn,
  Unplug,
  PanelsTopLeft,
} from "lucide-react";
import s from "../welcome.module.css";

const steps = [
  [
    ScanSearch,
    "Discovery Engine",
    "Start with a source you can inspect. The demo uses a synthetic bank register. A local package.json review counts declared packages separately.",
  ],
  [
    FileJson,
    "Parser",
    "Read the register fields and check that each row identifies a bank, a service and a provider.",
  ],
  [
    Sparkles,
    "AI Transformer",
    "An optional step in the design for suggesting consistent names. The bank demo uses its supplied records and works without a model.",
  ],
  [
    Database,
    "Canonical Data",
    "Give each institution, service and vendor a stable identity so that the same provider can be traced across rows.",
  ],
  [
    Network,
    "Graph",
    "Connect banks to services, then follow their vendors, sub-vendors and hosting regions.",
  ],
  [
    ChartNoAxesColumn,
    "Risk Analysis",
    "Compare primary vendor shares within a service and identify which providers support critical services at multiple banks.",
  ],
  [
    Unplug,
    "Failure Simulation",
    "Remove a dependency in a hypothetical scenario. Check which services lose a required connection and which outcomes remain uncertain.",
  ],
  [
    PanelsTopLeft,
    "Visualization",
    "Inspect the affected paths, compare a backup scenario and export a report with the evidence behind the result.",
  ],
] as const;

export function Pipeline() {
  const [selected, choose] = useState(0);
  const [hover, preview] = useState<number>();
  return (
    <div className={s.pipeline}>
      <div className={s.flow} onMouseLeave={() => preview(undefined)}>
        {steps.map(([Icon, name], i) => (
          <button
            key={name}
            type="button"
            aria-pressed={selected === i}
            aria-controls="description"
            onClick={() => choose(i)}
            onMouseEnter={() => preview(i)}
            onMouseLeave={() => preview(undefined)}
            onFocus={() => preview(i)}
            onBlur={() => preview(undefined)}
            data-lit={i <= (hover ?? selected)}
            data-path={i < (hover ?? selected)}
          >
            <Icon /> {name}
            {i < 7 && <i aria-hidden="true" />}
          </button>
        ))}
      </div>
      <div className={s.description} aria-live="polite" id="description">
        <strong>
          {String(selected + 1).padStart(2, "0")} &nbsp; / &nbsp;{" "}
          {steps[selected][1]}
        </strong>
        <p>{steps[selected][2]}</p>
      </div>
    </div>
  );
}
