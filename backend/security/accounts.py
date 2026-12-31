"""Passwordless workspace access. A verified channel is one account, never a bank role."""
from uuid import UUID
import hmac
from threading import Lock
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager

import httpx
from fastapi import HTTPException
from backend.security.secrets import build_secret_provider

TTL = 600
RESEND = 60
SESSION = 3600
MAX_TRIES = 5


def normalize(value: str, channel: str) -> str:
    value = value.strip()
    if channel == "sms":
        if re.fullmatch(r"\+[1-9][0-9]{6,14}", value):
            return value
        raise HTTPException(422)
    local, _, host = value.rpartition("@")
    try:
        host = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise HTTPException(422) from None
    # Match Supabase case folding. Never apply Gmail-style alias rules globally.
    if (not re.fullmatch(r"[a-zA-Z0-9.!#$%&'*+/=?^_\x60{|}~-]{1,64}", local)
            or local.startswith(".") or local.endswith(".") or ".." in local
            or len(local + "@" + host) > 254 or "." not in host
            or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                   for label in host.split("."))):
        raise HTTPException(422)
    return local.lower() + "@" + host


class Supabase:
    """Exchange verified OTPs for NEXUS sessions. Never expose provider tokens."""
    def __init__(self):
        origin = os.getenv("SUPABASE_URL", "").rstrip("/")
        self.key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
        if not re.fullmatch(r"https://[a-z0-9-]+[.]supabase[.]co", origin) or not self.key.startswith("sb_publishable_"):
            raise RuntimeError("Configure the Supabase project URL and publishable key")
        self.url = origin + "/auth/v1/"

        self._settings_lock = Lock()
        self._google = False
        self._refresh = 0.0

    def google_enabled(self):
        # Provider discovery is separate from account status and never blocks OTP.
        with self._settings_lock:
            if time.monotonic() < self._refresh:
                return self._google
            self._google = False
            self._refresh = time.monotonic() + 60
            try:
                r = httpx.get(self.url + "settings", headers={"apikey": self.key},
                              timeout=3, follow_redirects=False, trust_env=False)
                r.raise_for_status()
                external = r.json().get("external")
                self._google = isinstance(external, dict) and external.get("google") is True
            except (httpx.HTTPError, ValueError, AttributeError):
                pass
            return self._google

    def exchange_google(self, code, verifier):
        result = self.call("token?grant_type=pkce", {"auth_code": code, "code_verifier": verifier})
        user = result.get("user")
        if (not result.get("access_token") or not isinstance(user, dict)
                or not user.get("email_confirmed_at") or not user.get("email")
                or user.get("is_anonymous") or not isinstance(user.get("identities"), list)
                or not any(isinstance(i, dict) and i.get("provider") == "google"
                           for i in user["identities"])):
            raise HTTPException(401)
        return self.identity(user)

    def call(self, operation, data):
        try:
            response = httpx.post(self.url + operation, json=data, headers={"apikey": self.key},
                                  timeout=5, follow_redirects=False, trust_env=False)
            if response.status_code == 429:
                raise HTTPException(429)
            if operation in {"verify", "token?grant_type=pkce"} and response.status_code in {400, 401, 403, 422}:
                raise HTTPException(401)
            response.raise_for_status()
            obj = response.json()
            if isinstance(obj, dict) and "error" not in obj:
                return obj
        except (httpx.HTTPError, ValueError):
            pass
        raise HTTPException(503)

    def send(self, channel, destination):
        payload = {"email": destination} if channel == "email" else {"phone": destination, "channel": "sms"}
        self.call("otp", {**payload, "create_user": True})
        return channel

    def approve(self, ref, code, destination):
        field = "phone" if ref == "sms" else "email"
        result = self.call("verify", {field: destination, "token": code, "type": ref})
        user = result.get("user")
        if (not result.get("access_token") or not isinstance(user, dict)
                or not user.get(field + "_confirmed_at") or user.get("is_anonymous")):
            raise HTTPException(401)
        actual = str(user.get(field, ""))
        if field == "phone":
            actual = "+" + actual.lstrip("+")
        if actual.lower() != destination.lower():
            raise HTTPException(401)
        return self.identity(user)

    def identity(self, user):
        try:
            return self.url + str(UUID(str(user.get("id"))))
        except ValueError:
            raise HTTPException(401) from None


class LocalInbox:
    """Opt-in loopback development only. No delivery to real addresses."""
    def __init__(self, directory, key):
        self.directory, self.key = directory, key

    def digest(self, nonce, code):
        return hmac.digest(self.key, (nonce + code).encode(), "sha256").hex()

    def send(self, channel, destination):
        if not (channel == "email" and destination.endswith("@example.test")
                or channel == "sms" and re.fullmatch(r"\+120255501[0-9]{2}", destination)):
            raise HTTPException(422)
        code = f"{secrets.randbelow(1000000):06d}"
        nonce = secrets.token_hex(16)
        path = self.directory / "local-inbox.txt"
        fd = os.open(path, os.O_WRONLY | os.O_TRUNC | os.O_CREAT, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(code)
        return nonce + self.digest(nonce, code)

    def approve(self, ref, code, destination):
        if not hmac.compare_digest(ref[32:], self.digest(ref[:32], code)):
            raise HTTPException(401)
        return "test:" + destination


class Accounts:
    def __init__(self, directory, secret, delivery, mode, origins, local=False):
        self.mode, self.origins, self.local = mode, origins, local
        self.cookie = "nexus_local" if local else "__Host-nexus"
        self.delivery = delivery
        self.key = secret
        self.db = Path(directory) / "accounts.sqlite3"
        with self.transaction() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS account (subject TEXT PRIMARY KEY, public_id TEXT UNIQUE);
            CREATE TABLE IF NOT EXISTS challenge (id TEXT PRIMARY KEY, subject TEXT UNIQUE,
                ref TEXT, expires INTEGER, tries INTEGER);
            CREATE TABLE IF NOT EXISTS login (id TEXT PRIMARY KEY, subject TEXT, expires INTEGER);
            CREATE TABLE IF NOT EXISTS workspace (id TEXT PRIMARY KEY, owner TEXT, expires INTEGER);
            CREATE TABLE IF NOT EXISTS limits (key TEXT, ts INTEGER);
            CREATE INDEX IF NOT EXISTS rate_keys ON limits(key,ts);
            """)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.db, timeout=2)
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def digest(self, kind, text):
        return hmac.digest(self.key, (kind + ":" + text).encode(), "sha256").hex()

    def reserve(self, rules):
        now = int(time.time())
        with self.transaction() as db:
            for table in ("login", "challenge", "workspace"):
                db.execute(f"DELETE FROM {table} WHERE expires <= ?", (now,))
            db.execute("DELETE FROM limits WHERE ts <= ?", (now - 3600,))
            for key, window, maximum in rules:
                count = db.execute("SELECT COUNT(*) FROM limits WHERE key=? AND ts>?",
                                   (key, now - window)).fetchone()[0]
                if count >= maximum:
                    raise HTTPException(429)
                db.execute("INSERT INTO limits VALUES (?,?)", (key, now))

    def send(self, channel, destination, peer):
        destination = normalize(destination, channel)
        subject = self.digest(channel, destination)
        self.reserve([("send", 3600, 100), (self.digest("send", peer), 3600, 15),
                      ("cool:" + subject, RESEND, 1), ("hour:" + subject, 3600, 5)])
        ref = self.delivery.send(channel, destination)
        nonce = secrets.token_urlsafe(32)
        with self.transaction() as db:
            db.execute("INSERT OR REPLACE INTO challenge VALUES (?,?,?,?,0)",
                       (self.digest("challenge", nonce), subject, ref, int(time.time()) + TTL))
        return nonce

    def verify(self, challenge, code, peer, channel, destination):
        destination = normalize(destination, channel)
        challenge = self.digest("challenge", challenge)
        self.reserve([(self.digest("verify", peer), 600, 25)])
        with self.transaction() as db:
            row = db.execute("SELECT subject,ref,expires,tries FROM challenge WHERE id=?", (challenge,)).fetchone()
            if not row or row[2] <= time.time() or row[0] != self.digest(channel, destination):
                raise HTTPException(401)
            if row[3] >= MAX_TRIES:
                raise HTTPException(429)
            db.execute("UPDATE challenge SET tries=tries+1 WHERE id=?", (challenge,))
        subject, ref = row[:2]
        self.reserve([("verify:" + subject, 600, 10)])
        subject = self.digest("identity", self.delivery.approve(ref, code, destination))
        return self.issue(subject, challenge)

    def issue(self, subject, challenge=None):
        token = secrets.token_urlsafe(32)
        with self.transaction() as db:
            if challenge is not None:
                consumed = db.execute("DELETE FROM challenge WHERE id=? AND expires>?", (challenge, time.time()))
                if consumed.rowcount != 1:
                    raise HTTPException(401)
            db.execute("INSERT OR IGNORE INTO account VALUES (?,?)", (subject, secrets.token_hex(8)))
            db.execute("INSERT INTO login VALUES (?,?,?)",
                       (self.digest("session", token), subject, int(time.time()) + SESSION))
        return token

    def identify(self, token):
        if not token:
            return None
        key = self.digest("session", token)
        with self.transaction() as db:
            row = db.execute("SELECT public_id, expires FROM login JOIN account USING(subject) "
                             "WHERE login.id=? AND expires>?", (key, time.time())).fetchone()
        return (key, row[0], row[1]) if row else None

    def logout(self, token):
        with self.transaction() as db:
            db.execute("DELETE FROM login WHERE id=?", (self.digest("session", token),))

    def bind(self, bearer, owner):
        with self.transaction() as db:
            db.execute("DELETE FROM workspace WHERE expires<=?", (time.time(),))
            db.execute("INSERT INTO workspace VALUES (?,?,?)",
                       (self.digest("workspace", bearer), owner, int(time.time()) + 900))

    def owns(self, bearer, owner):
        with self.transaction() as db:
            return bool(db.execute("SELECT 1 FROM workspace WHERE id=? AND owner=? AND expires>?",
                                   (self.digest("workspace", bearer), owner, time.time())).fetchone())


def configure(settings):
    mode = os.getenv("NEXUS_ACCOUNT_MODE", "off")
    if mode == "off":
        return None
    if mode not in {"optional", "required"}:
        raise RuntimeError("Invalid account mode")
    path = Path(os.environ.get("NEXUS_STATE_DIR", ".nexus"))
    path.mkdir(parents=True, exist_ok=True)
    provider = os.getenv("NEXUS_OTP_PROVIDER", "supabase")
    if provider not in ("supabase", "local"):
        raise RuntimeError("Invalid OTP provider")
    local = provider == "local"
    if local:
        if settings.app_env not in {"development", "test"} or settings.execution_mode != "LOCAL_DEMO":
            raise RuntimeError("Local inbox restricted to local development")
        path = path / "local-accounts"
        path.mkdir(exist_ok=True, mode=0o700)
        key_path = path / "test-only.key"
        if not key_path.exists():
            with os.fdopen(os.open(key_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
                f.write(secrets.token_bytes(32))
        key = key_path.read_bytes()
        if len(key) != 32:
            raise RuntimeError("Local test secret unavailable")
        delivery = LocalInbox(path, key)
    else:
        vault = build_secret_provider(
            settings.secret_provider, secrets_dir=settings.secrets_dir,
            vault_addr=settings.vault_addr, vault_mount=settings.vault_mount,
            vault_token=os.getenv("VAULT_TOKEN", ""), strict=True,
        )
        key = vault.get("NEXUS_ACCOUNT_SECRET").encode()
        if len(key) < 32 or not settings.cors_origins or any(not x.startswith("https://") for x in settings.cors_origins):
            raise RuntimeError("Set an account secret and exact HTTPS origins")
        delivery = Supabase()
    return Accounts(path, key, delivery, mode, settings.cors_origins, local)
