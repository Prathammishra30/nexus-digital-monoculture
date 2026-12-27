#!/usr/bin/env python3
"""Generate CycloneDX SBOMs, license compliance inventories, and check container tooling.

Uses already-installed Python metadata / stdlib and npm's built-in CycloneDX exporter.
Never fabricates vulnerability or container scan results when tools are absent.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "artifacts" / "phase-5d"

COPYLEFT_MARKERS = ("gpl", "agpl", "lgpl", "sspl", "eupl", "cpl", "mpl")


def _parse_python_inventory(python_exe: Path) -> list[dict]:
    probe = r"""
import importlib.metadata as md, json
rows = []
for dist in sorted(md.distributions(), key=lambda d: (d.metadata.get("Name") or "").lower()):
    name = dist.metadata.get("Name") or ""
    if not name or name.lower() in {"pip", "wheel"}:
        continue
    lic = dist.metadata.get("License-Expression") or dist.metadata.get("License") or ""
    if not lic:
        classifiers = [c.split("::")[-1].strip() for c in (dist.metadata.get_all("Classifier") or []) if c.startswith("License ::")]
        lic = "; ".join(classifiers) if classifiers else "UNKNOWN"
    lic_oneline = " ".join(lic.split())[:120]
    rows.append({
        "name": name,
        "version": dist.version,
        "purl": f"pkg:pypi/{name.lower()}@{dist.version}",
        "license": lic_oneline,
    })
print(json.dumps(rows))
"""
    raw = subprocess.check_output([str(python_exe), "-c", probe], text=True)
    return json.loads(raw)


def _cyclonedx_bom(components: list[dict], source_label: str) -> dict:
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "component": {
                "type": "application",
                "name": f"nexus-{source_label}",
                "version": "0.1.0",
            },
        },
        "components": [
            {
                "type": "library",
                "name": c["name"],
                "version": c["version"],
                "purl": c["purl"],
                "licenses": [{"expression": c["license"]}] if c.get("license") and c["license"] != "UNKNOWN" else [],
            }
            for c in components
        ],
    }


def _classify_licenses(components: list[dict]) -> dict:
    review_flags = []
    counts: dict[str, int] = {}
    for comp in components:
        lic = (comp.get("license") or "UNKNOWN").strip()
        counts[lic] = counts.get(lic, 0) + 1
        lower = lic.lower()
        if lic == "UNKNOWN" or any(m in lower for m in COPYLEFT_MARKERS):
            review_flags.append({"name": comp["name"], "version": comp["version"], "license": lic})
    return {"total": len(components), "counts": counts, "flagged_for_legal_review": review_flags}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    py_light = ROOT / ".venv-phase4" / "Scripts" / "python.exe"
    py_neural = ROOT / ".venv-oracle" / "Scripts" / "python.exe"
    if not py_light.exists():
        py_light = Path(sys.executable)

    light_comps = _parse_python_inventory(py_light)
    (OUT / "sbom-python-light.cdx.json").write_text(
        json.dumps(_cyclonedx_bom(light_comps, "backend-light"), indent=2), encoding="utf-8"
    )
    summary: dict = {"python_light": _classify_licenses(light_comps)}

    if py_neural.exists():
        neural_comps = _parse_python_inventory(py_neural)
        (OUT / "sbom-python-neural.cdx.json").write_text(
            json.dumps(_cyclonedx_bom(neural_comps, "oracle-neural"), indent=2), encoding="utf-8"
        )
        summary["python_neural"] = _classify_licenses(neural_comps)

    npm_exe = "npm.cmd" if os.name == "nt" else "npm"
    npm_sbom_raw = subprocess.check_output(
        [npm_exe, "--prefix", str(ROOT / "frontend"), "sbom", "--sbom-format=cyclonedx"],
        encoding="utf-8",
    )
    (OUT / "sbom-npm.cdx.json").write_text(npm_sbom_raw, encoding="utf-8")
    npm_bom = json.loads(npm_sbom_raw)
    npm_comps = []
    for comp in npm_bom.get("components", []):
        lics = []
        for entry in comp.get("licenses", []):
            lic_obj = entry.get("license") or {}
            lics.append(entry.get("expression") or lic_obj.get("id") or lic_obj.get("name") or "")
        npm_comps.append(
            {
                "name": comp.get("name", ""),
                "version": comp.get("version", ""),
                "purl": comp.get("purl", ""),
                "license": "; ".join(filter(None, lics)) or "UNKNOWN",
            }
        )
    summary["npm"] = _classify_licenses(npm_comps)

    # Check container tooling honestly
    summary["container_scan"] = {
        "docker_available": shutil.which("docker") is not None,
        "trivy_available": shutil.which("trivy") is not None,
        "syft_available": shutil.which("syft") is not None,
        "grype_available": shutil.which("grype") is not None,
        "status": "AVAILABLE"
        if (shutil.which("docker") and shutil.which("trivy"))
        else "UNAVAILABLE_LOCAL_TOOLING",
    }

    (OUT / "license-compliance.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(
        {
            "python_light_total": summary["python_light"]["total"],
            "python_light_flagged": len(summary["python_light"]["flagged_for_legal_review"]),
            "python_neural_total": summary.get("python_neural", {}).get("total", 0),
            "python_neural_flagged": len(summary.get("python_neural", {}).get("flagged_for_legal_review", [])),
            "npm_total": summary["npm"]["total"],
            "npm_flagged": len(summary["npm"]["flagged_for_legal_review"]),
            "container_scan": summary["container_scan"]["status"],
        },
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
