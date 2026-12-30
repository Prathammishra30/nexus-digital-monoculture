"""Run with python -m scripts.check_email_otp. Explicit, owner-operated email check.

The FastAPI client runs in-process. Only the Supabase HTTPS calls leave the
machine. No web listener, test OTP, browser cookies, or production config changes.
"""
import json
import os
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit

import httpx
from dotenv import dotenv_values
from fastapi.testclient import TestClient

from backend.security.secrets import EnvSecretProvider

PRIVATE = Path(__file__).resolve().parents[1] / ".nexus"
ORIGIN = "https://nexus.test"
API = "/api/v1"


def settings():
    return dotenv_values(PRIVATE / "supabase.env", interpolate=False, encoding="utf-8-sig")


def credentials(config):
    origin = (config.get("SUPABASE_URL") or "").strip().rstrip("/")
    key = (config.get("SUPABASE_PUBLISHABLE_KEY") or "").strip()
    if not re.fullmatch(r"https://[a-z0-9]{20}\.supabase\.co", origin):
        raise ValueError("Use your project's https://…supabase.co URL from Connect.")
    if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]{16,}", key):
        raise ValueError("Use the publishable key starting with sb_publishable_ from Connect.")
    return origin, key


def probe(config):
    origin, key = credentials(config)
    try:
        response = httpx.get(origin + "/auth/v1/settings", headers={"apikey": key},
                             timeout=10, follow_redirects=False, trust_env=False)
        if response.status_code in (401, 403):
            return "Supabase rejected this key. Check that both values are from the same project."
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("external"), dict):
            return "Unexpected Auth settings response. Check your project URL."
        if data["external"].get("email") is not True:
            return "Email sign-in is off. Enable Email in Supabase Auth → Sign In / Providers."
        if data.get("disable_signup"):
            print("Signups are disabled. Use an existing test account.", flush=True)
    except (httpx.HTTPError, ValueError):
        return "Cannot reach Auth settings. Check the project URL, network and project status."
    return None


def save_if_empty(config):
    origin, key = credentials(config)
    path = PRIVATE / "supabase.env"
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink():
        return False
    if path.exists():
        text = path.read_text(encoding="utf-8-sig")
        if any(line.strip() and not line.strip().startswith("#") and line.strip() not in
               {"SUPABASE_URL=", "SUPABASE_PUBLISHABLE_KEY="} for line in text.splitlines()):
            return False
        mode = "w"
    else:
        mode = "x"
    with path.open(mode, encoding="utf-8") as f:
        f.write(f"SUPABASE_URL={origin}\nSUPABASE_PUBLISHABLE_KEY={key}\n")
    return True


def configure(config):
    origin, key = credentials(config)
    state = PRIVATE / "email-test" / urlsplit(origin).hostname
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    secret = state / "account.key"
    if not secret.exists():
        with os.fdopen(os.open(secret, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
            f.write(secrets.token_urlsafe(48))
    os.environ.update(
        APP_ENV="test", EXECUTION_MODE="LOCAL_DEMO", GRAPH_BACKEND="memory",
        NEXUS_STATE_DIR=str(state), NEXUS_LOG_DIR=str(state / "logs"),
        AUTH_MODE="demo", NEXUS_PLANNER="offline", DEBUG="false", LOG_LEVEL="WARNING",
        TLS_ENABLED="true", CORS_ORIGINS=json.dumps([ORIGIN]), RATE_LIMIT_BACKEND="memory",
        SECRET_PROVIDER=EnvSecretProvider.provider_name,
        NEXUS_ACCOUNT_MODE="required", NEXUS_OTP_PROVIDER="supabase",
        NEXUS_EMAIL_OTP_DIGITS=config.get("NEXUS_EMAIL_OTP_DIGITS") or os.getenv("NEXUS_EMAIL_OTP_DIGITS") or "6",
        NEXUS_ACCOUNT_SECRET=secret.read_text().strip(), SUPABASE_URL=origin,
        SUPABASE_PUBLISHABLE_KEY=key, GEMINI_API_KEY="", ANTHROPIC_API_KEY="",
    )
    return origin


def check(client, address, prompt):
    prefix = API + "/account"
    status = client.get(prefix + "/status").raise_for_status().json()
    if status["local"] or not status["required"] or status["account"]:
        return "Unexpected authentication mode. Nothing was sent."
    data = {"channel": "email", "destination": address.strip()}
    send = client.post(prefix + "/send", json=data)
    if send.status_code == 422:
        return "Check the format of the email address."
    if send.status_code == 429:
        return "Send limit reached. Wait before retrying."
    if send.status_code != 200:
        return "Send unavailable. Check Supabase Auth logs, project key and SMTP settings."
    data["challenge"] = send.json()["challenge"]
    for _ in range(3):
        code = prompt()
        if not code:
            return "Cancelled. Delivery and verification are unconfirmed."
        if len(code) != send.json().get("digits", 6) or not re.fullmatch(r"[0-9]{6,8}", code):
            continue
        result = client.post(prefix + "/verify", json={**data, "code": code})
        if result.status_code == 401:
            continue
        if result.status_code != 200 or not result.json().get("verified"):
            return "Verification unavailable. Check your Auth logs and rate limits."
        break
    else:
        return "No valid code entered. Check OTP length, recipient and expiry."
    try:
        if not client.get(prefix + "/status").json().get("account"):
            return "Verification succeeded but the account cookie was not accepted."
        session = client.post(API + "/sessions").raise_for_status().json()
        headers = {"Authorization": "Bearer " + session["access_token"]}
        graph = client.get(API + "/graph", headers=headers).raise_for_status().json()
        if not graph["findings"]["nodes"]:
            return "No graph was loaded."
    finally:
        client.post(prefix + "/logout").raise_for_status()
    if client.get(prefix + "/status").json()["account"] or client.get(
            API + "/graph", headers=headers).status_code != 401:
        return "Sign-out check failed."
    return "PASS: Real email code verified, workspace graph loaded and sign-out confirmed."


def main():
    import tkinter as tk
    from tkinter import messagebox, simpledialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    title = "NEXUS · Supabase email test"
    try:
        config = settings()
        entered = False
        while True:
            try:
                credentials(config)
            except ValueError:
                print("Waiting for project settings in the private form.", flush=True)
                url = simpledialog.askstring(title, "1 of 2 · Open your NEXUS project in Supabase → Connect.\n"
                    "Paste the Project URL (https://…supabase.co).\n"
                    "The test saves validated settings locally if the file is empty.", parent=root)
                if not url:
                    return 1
                key = simpledialog.askstring(title, "2 of 2 · Paste ONLY the publishable key (sb_publishable_…).\n"
                    "Do not use a secret key, Resend key or database password.\n"
                    "OK checks the connection without sending an email.", parent=root, show="*")
                if not key:
                    return 1
                config = {"SUPABASE_URL": url, "SUPABASE_PUBLISHABLE_KEY": key}
                entered = True
            try:
                issue = probe(config)
            except ValueError as exc:
                issue = str(exc)
            if not issue:
                break
            print(issue, flush=True)
            if not messagebox.askretrycancel(title, issue, parent=root):
                return 1
            config = {}
        print("Supabase Auth reachable. Publishable key accepted and email enabled.", flush=True)
        if entered and not save_if_empty(config):
            print("Existing settings preserved. Using the entered values for this test only.", flush=True)
        origin = configure(config)
        from backend.app.main import app
        address = simpledialog.askstring(title, f"Project: {origin}\n\n"
            "Enter only a test email you own. If using onboarding@resend.dev,\n"
            "use the address on your Resend account.\n\n"
            "OK requests one real email and may create a Supabase user.\n"
            "Cancel sends nothing.", parent=root)
        if not address:
            print("Cancelled before sending.")
            return 1
        first = True

        def prompt():
            nonlocal first
            if first:
                print("Supabase accepted the request. Waiting for sign-in.", flush=True)
                first = False
            return simpledialog.askstring(title,
                "Enter the code from the new NEXUS email.\n"
                "If asked again, the prior code was not accepted.\n"
                "Check spam or cancel if no email arrived.", parent=root, show="*")
        with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as client:
            message = check(client, address, prompt)
        print(message, flush=True)
        messagebox.showinfo(title, message, parent=root)
        return int(not message.startswith("PASS:"))
    finally:
        root.destroy()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        raise SystemExit("Email check stopped. Check local configuration and Supabase Auth logs.") from None
