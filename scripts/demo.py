#!/usr/bin/env python3
"""Cross-platform one-command launcher for NEXUS (no Docker required).

Starts the FastAPI backend (using the default in-memory NetworkX graph store)
and the Next.js frontend concurrently. Supports ``--check`` to verify startup
and health endpoints then exit cleanly.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"


def _npm_executable() -> str:
    return "npm.cmd" if os.name == "nt" else "npm"


def _wait_for_http(url: str, timeout_seconds: float = 30.0) -> int:
    deadline = time.monotonic() + timeout_seconds
    last_error: str = "timeout"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                return int(resp.status)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = str(exc)
            time.sleep(0.5)
    raise TimeoutError(f"Timed out waiting for {url}: {last_error}")


def _terminate_process(proc: subprocess.Popen[bytes] | subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run NEXUS backend and frontend without Docker.")
    parser.add_argument("--backend-port", type=int, default=8000)
    parser.add_argument("--frontend-port", type=int, default=3000)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify both services start and respond 200, then shut down cleanly.",
    )
    parser.add_argument("--recording", action="store_true", help="Build and start an offline production frontend.")
    parser.add_argument("--accounts", action="store_true", help="Preview account access with a local, fictional inbox.")
    args = parser.parse_args()

    if not (FRONTEND_DIR / "node_modules").exists():
        print("[ERROR] frontend/node_modules missing. Run 'cd frontend && npm install' first.")
        return 1

    env = os.environ.copy()
    env.setdefault("GRAPH_BACKEND", "memory")
    env.setdefault("CORS_ORIGINS", json.dumps([f"http://{host}:{args.frontend_port}" for host in ("localhost", "127.0.0.1")]))
    env.setdefault("NEXT_PUBLIC_API_URL", f"http://127.0.0.1:{args.backend_port}/api/v1")

    if args.accounts:
        env.update(NEXUS_ACCOUNT_MODE="optional", NEXT_PUBLIC_ACCOUNT_MODE="optional", NEXUS_OTP_PROVIDER="local",
                   NEXT_PUBLIC_API_URL=f"http://127.0.0.1:{args.backend_port}/api/v1")
        print("[NEXUS] Local test codes only. See local-accounts/local-inbox.txt in the state directory.")
    frontend_env = {k: v for k, v in env.items() if k not in {
        "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "GITHUB_TOKEN", "NEO4J_PASSWORD",
        "NEXUS_ACCOUNT_SECRET", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_URL", "API_KEY_21ST", "VAULT_TOKEN"}}
    if args.recording:
        env["ANTHROPIC_API_KEY"] = ""
        env["NEXUS_PLANNER"] = "offline"
        env["GRAPH_BACKEND"] = "memory"
        env["DEBUG"] = "false"
        env["GEMINI_API_KEY"] = ""
        env["NEXT_TELEMETRY_DISABLED"] = "1"
        env["NEXT_PUBLIC_API_URL"] = f"http://127.0.0.1:{args.backend_port}/api/v1"
        frontend_env.update(NEXT_PUBLIC_API_URL=env["NEXT_PUBLIC_API_URL"], NEXT_TELEMETRY_DISABLED="1")
        subprocess.run([_npm_executable(), "run", "build"], cwd=FRONTEND_DIR, env=frontend_env, check=True)

    popen_kwargs: dict = {}
    if os.name != "nt":
        popen_kwargs["start_new_session"] = True

    backend_cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.app.main:app",
        "--no-access-log",
        "--no-proxy-headers",
        "--host",
        "127.0.0.1",
        "--port",
        str(args.backend_port),
    ]
    frontend_cmd = [
        _npm_executable(),
        "run",
        "start" if args.recording else "dev",
        "--",
        "-H",
        "127.0.0.1",
        "-p",
        str(args.frontend_port),
    ]

    print(f"[NEXUS] Starting backend on http://127.0.0.1:{args.backend_port} (GRAPH_BACKEND={env['GRAPH_BACKEND']})")
    backend_proc = subprocess.Popen(backend_cmd, cwd=str(ROOT), env=env, **popen_kwargs)

    print(f"[NEXUS] Starting frontend on http://127.0.0.1:{args.frontend_port}")
    frontend_proc = subprocess.Popen(frontend_cmd, cwd=str(FRONTEND_DIR), env=frontend_env, **popen_kwargs)

    try:
        be_status = _wait_for_http(f"http://127.0.0.1:{args.backend_port}/health", timeout_seconds=30.0)
        fe_status = _wait_for_http(f"http://127.0.0.1:{args.frontend_port}/", timeout_seconds=45.0)
        print(f"[NEXUS] Backend /health -> HTTP {be_status}")
        print(f"[NEXUS] Frontend /      -> HTTP {fe_status}")

        if args.check:
            print("[NEXUS] Demo startup check PASSED (no Docker required).")
            return 0

        print("[NEXUS] Press Ctrl+C to stop both services.")
        while True:
            if backend_proc.poll() is not None:
                print(f"[ERROR] Backend exited unexpectedly with code {backend_proc.returncode}")
                return backend_proc.returncode or 1
            if frontend_proc.poll() is not None:
                print(f"[ERROR] Frontend exited unexpectedly with code {frontend_proc.returncode}")
                return frontend_proc.returncode or 1
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n[NEXUS] Shutting down...")
        return 0
    finally:
        _terminate_process(frontend_proc)
        _terminate_process(backend_proc)


if __name__ == "__main__":
    raise SystemExit(main())
