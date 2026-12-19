# Reproduction · PowerShell 7

Use a fresh local checkout with Git history, Python 3.14, Node 24+ and Chrome. Run blocks in order from the repo root. Network access is needed for installation and advisory feeds. Never point tests at a live state directory. The two local servers for Playwright require free ports 3185 and 8185.

## Install and initialize

```powershell
python -m venv .venv-phase4
python -m venv .venv-oracle
$py = "$PWD/.venv-phase4/Scripts/python.exe"
$torch = "$PWD/.venv-oracle/Scripts/python.exe"
& $py -m pip install -r requirements-phase4a.lock
& $torch -m pip install -r requirements-oracle.lock
& $py -m pip check
& $torch -m pip check
npm --prefix frontend ci
$env:APP_ENV="development"
$env:EXECUTION_MODE="LOCAL_DEMO"
$env:DEBUG="false"
$env:NEXT_TELEMETRY_DISABLED="1"
$env:GRAPH_BACKEND="memory"
$env:GEMINI_API_KEY=""
$env:NEXUS_PLANNER="offline"
function New-NexusTestState {
  $env:NEXUS_STATE_DIR=Join-Path $env:TEMP ("nx-"+[guid]::NewGuid().ToString())
}
New-NexusTestState
& $py -c "from backend.app.main import app; g=app.state.gateway; assert g.ledger.ready() and 'register-v1' in g.samples; g.ledger.close()"
& $py scripts/demo.py --check --frontend-port 3286 --backend-port 8286
```

Normal interactive development uses `& $py scripts/demo.py`. Stop with Ctrl+C. Recording uses a production frontend against loopback. Startup automatically creates the v1 ledger and loads fixtures. Keep the credential-free defaults.

## Backend, evidence and recovery

```powershell
New-NexusTestState
& $py -m compileall -q backend nexus_domain discovery_engine ai_engine risk_engine graph tests scripts
& $py scripts/validation/validate_architecture.py
& $py -m coverage run --branch --source=backend,ai_engine,discovery_engine,risk_engine,nexus_domain,graph -m pytest -q -rs
& $py -m coverage report
New-NexusTestState
& $torch -m pytest -q -rs
& $py -m scripts.gateway_smoke
& $py -m ai_engine.evaluation.cortex_cases
& $py -m ai_engine.evaluation.mirror_cases
& $py -m scripts.benchmark_gateway
& $py -c "import runpy; runpy.run_path('artifacts/phase-5c/register_boundary.py')"
& $py -m scripts.recovery_drill
& $py -m scripts.recovery_drill --rollback
```

## Browser, accessibility and rehearsal

```powershell
$env:NEXUS_PYTHON=$py
$env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8185/api/v1"
$env:PW_CHANNEL="chrome"
Set-Location frontend
npm test
npm run typecheck
npm run lint
npm run build
& ./node_modules/.bin/playwright install firefox webkit
$env:AXE="1"
$env:REHEARSE=$null
foreach ($engine in @("","firefox","webkit")) {
  $env:PW_BROWSER=$engine
  $env:PRIVACY=$null
  New-NexusTestState
  npm run e2e
  $env:PRIVACY="1"
  New-NexusTestState
  npm run e2e
}
$env:PW_BROWSER=$null
$env:PRIVACY=$null
foreach ($style in "mobile","quick","paced") {
  New-NexusTestState
  $env:REHEARSE=$style
  $env:AXE=if($style -eq "mobile"){"1"}else{$null}
  $env:TOURS=if($style -eq "quick"){"10"}else{"1"}
  npm run e2e -- observatory.spec.ts -g guided
}
$env:REHEARSE=$null
$env:TOURS=$null
Set-Location ..
```

## Local defensive scans

```powershell
python -m venv .venv-audit
$scan="./.venv-audit/Scripts/python.exe"
& $scan -m pip install pip-audit==2.10.1 detect-secrets==1.5.0
foreach ($lock in "requirements-phase3.lock","requirements-phase4a.lock","requirements-oracle.lock"){
  & $scan -m pip_audit --no-deps --disable-pip -r $lock
}
npm --prefix frontend audit
npm --prefix frontend sbom --sbom-format=cyclonedx > "$env:TEMP/nexus-sbom.json"
$results=(& $scan -m detect_secrets scan | ConvertFrom-Json).results
$results.PSObject.Properties | ForEach-Object { $_.Name }
& $py scripts/check_history.py
git diff --check 1c51b11 HEAD
```

## Recording

```powershell
New-NexusTestState
$env:NEXT_PUBLIC_API_URL=$null
& $py scripts/demo.py --recording --check --frontend-port 3286 --backend-port 8286
& $py scripts/demo.py --recording
```

For a separate, unverified container rehearsal on a Docker-equipped private machine use `docker compose config -q` first. Scan and review built images before execution. No deployment workflow is authorized.

## Supplemental Chrome lab

Use a separate disposable clone with the same locked installs. Set the environment variables in the installation block. The 65-second hold in the probe allows an external accessibility audit while Playwright owns the two local services. The probe file is test-runner input only. Keep it outside the normal TypeScript build.

```powershell
New-NexusTestState
$env:PW_CHANNEL="chrome"
$env:NEXUS_PYTHON=$py
$env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8286/api/v1"
Set-Location frontend
npm run build
(Get-Content playwright.config.ts -Raw).Replace("8185","8286").Replace("3185","3286") | Set-Content probe.config.ts
Copy-Item ../artifacts/phase-5c/interaction-probe.ts.txt tests/localLab.spec.ts
npm run e2e -- --config probe.config.ts localLab.spec.ts
```

From another terminal while the probe is running, after the duration summary appears, run `npx --yes lighthouse@13.0.1 http://127.0.0.1:3286/ --only-categories=accessibility --output=json --output-path=lh.json --chrome-flags="--headless --disable-background-networking" --quiet`. Review only redacted audit metadata for sharing.
