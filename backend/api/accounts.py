"""Browser OTP endpoints. The workspace bearer remains separate from the login cookie."""
import base64
import hashlib
import hmac
import re
import secrets
from urllib.parse import urlencode
import os
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from backend.security.accounts import RESEND, SESSION, TTL

router = APIRouter(prefix="/account", tags=["Account"])


class Send(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    channel: Literal["email", "sms"]
    destination: str = Field(min_length=3, max_length=320)


class Check(Send):
    model_config = ConfigDict(extra="forbid", strict=True)
    challenge: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    code: str = Field(pattern=r"^[0-9]{6,8}$")


def code_digits(store, channel):
    if store.local or channel != "email":
        return 6
    digits = os.getenv("NEXUS_EMAIL_OTP_DIGITS") or "6"
    if digits not in {"6", "7", "8"}:
        raise HTTPException(503)
    return int(digits)


def peer(request):
    return request.client.host if request.client else "unknown"


def trusted_gateway(request):
    # The Vercel server connects only to our fixed HTTPS Render address.
    # No forwarding header or browser-provided origin can assert TLS.
    key = os.getenv("NEXUS_GATEWAY_SECRET", "")
    proofs = request.headers.getlist("x-nexus-gateway")
    return (len(key) >= 32 and len(proofs) == 1 and
            hmac.compare_digest(key.encode(), proofs[0].encode()))


def authorize(request, accounts, prefix):
    from urllib.parse import urlsplit
    path = request.url.path.rstrip("/")
    origin = request.headers.get("origin")
    if accounts.local:
        if peer(request) not in ("127.0.0.1", "::1", "testclient") or (
                origin and urlsplit(origin).hostname not in ("localhost", "127.0.0.1")):
            raise HTTPException(403)
    elif request.url.scheme != "https" and not trusted_gateway(request):
        raise HTTPException(403)
    if request.method not in ("GET", "HEAD") and origin not in accounts.origins:
        raise HTTPException(403)
    if len(request.headers.getlist("origin")) > 1:
        raise HTTPException(403)
    account = accounts.identify(request.cookies.get(accounts.cookie))
    request.state.login = account
    if path in {prefix + "/account/" + op for op in ("send", "verify", "status", "logout", "providers", "google", "exchange")}:
        return
    if not account and accounts.mode == "required":
        raise HTTPException(401)
    # Synthetic read-only guest access never becomes an account's workspace.
    if not account and path.endswith("/register/upload"):
        raise HTTPException(403)
    owner = account[0] if account else "guest"
    request.state.workspace_owner = owner
    if path.startswith(prefix + "/institutional/"):
        return  # Institutional endpoints still require their own OIDC claims.
    header = request.headers.get("authorization")
    if header:
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not accounts.owns(token, owner):
            raise HTTPException(401)


async def guard(request, accounts, prefix):
    try:
        await run_in_threadpool(authorize, request, accounts, prefix)
    except HTTPException as exc:
        return exc.status_code
    except Exception:
        return 503
    return None


def sms_enabled(store):
    return not os.getenv("NEXUS_TEST_INBOX") and (
        store.local or os.getenv("NEXUS_SMS_ENABLED") == "true"
    )


def check_recipient(store, data):
    inbox = os.getenv("NEXUS_TEST_INBOX", "").strip().lower()
    if data.channel == "sms" and not sms_enabled(store):
        raise HTTPException(403)
    if inbox and data.destination.strip().lower() != inbox:
        raise HTTPException(403)


@router.get("/status")
def status(request: Request):
    store = request.app.state.accounts
    login = request.state.login
    return {"required": store.mode == "required", "local": store.local,
            "sms_enabled": sms_enabled(store),
            **({"test_sender": True} if os.getenv("NEXUS_TEST_INBOX") else {}),
            "account": login[1] if login else None, "expires": login[2] if login else None}


@router.post("/send")
def send(data: Send, request: Request):
    store = request.app.state.accounts
    check_recipient(store, data)
    digits = code_digits(store, data.channel)
    nonce = store.send(data.channel, data.destination, peer(request))
    ticket = {"challenge": nonce, "expires_in": TTL, "resend_in": RESEND}
    if digits != 6:
        ticket["digits"] = digits
    return ticket


@router.post("/verify")
def verify(data: Check, request: Request, response: Response):
    store = request.app.state.accounts
    check_recipient(store, data)
    if len(data.code) != code_digits(store, data.channel):
        raise HTTPException(422)
    token = store.verify(data.challenge, data.code, peer(request), data.channel, data.destination)
    return complete_login(store, request, response, token)


def complete_login(store, request, response, token):
    old = request.cookies.get(store.cookie)
    if old:
        store.logout(old)
    response.set_cookie(store.cookie, token, max_age=SESSION, httponly=True,
                        secure=not store.local, samesite="strict", path="/")
    return {"verified": True}


PKCE = "__Host-nexus-pkce"


class GoogleCode(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    code: str = Field(pattern=r"^[a-zA-Z0-9_-]{20,256}$")


@router.get("/providers")
def providers(request: Request):
    store = request.app.state.accounts
    return {"google": not store.local and store.delivery.google_enabled()}


@router.post("/google")
def google(request: Request, response: Response):
    store = request.app.state.accounts
    if store.local or not store.delivery.google_enabled():
        raise HTTPException(403)
    store.reserve([(store.digest("google", peer(request)), 600, 30)])
    # Only the original browser gets the verifier. Supabase sees its challenge
    # until the code exchange. Origin was checked against the exact allowlist.
    verifier = secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    response.set_cookie(PKCE, verifier, max_age=600, httponly=True, secure=True, samesite="strict", path="/")
    return {"url": store.delivery.url + "authorize?" + urlencode({
        "provider": "google", "redirect_to": request.headers["origin"] + "/login",
        "code_challenge": challenge, "code_challenge_method": "s256",
    })}


@router.post("/exchange")
def exchange(data: GoogleCode, request: Request, response: Response):
    store = request.app.state.accounts
    verifier = request.cookies.get(PKCE, "")
    if store.local or not re.fullmatch(r"[A-Za-z0-9_-]{43}", verifier):
        raise HTTPException(401)
    store.reserve([(store.digest("exchange", peer(request)), 600, 30)])
    identity = store.delivery.exchange_google(data.code, verifier)
    token = store.issue(store.digest("identity", identity))
    response.delete_cookie(PKCE, httponly=True, secure=True, samesite="strict", path="/")
    return complete_login(store, request, response, token)


@router.post("/logout", status_code=204)
def logout(request: Request):
    store = request.app.state.accounts
    store.logout(request.cookies.get(store.cookie, ""))
    response = Response(status_code=204)
    response.delete_cookie(store.cookie, path="/", httponly=True, secure=not store.local, samesite="strict")
    return response
