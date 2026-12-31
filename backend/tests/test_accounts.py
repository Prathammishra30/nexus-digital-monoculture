"""No messages are sent. Tests use a local inbox or a stubbed Supabase response."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import time
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from backend.api import accounts, gateway
from backend.security.accounts import configure, normalize, Supabase
from backend.security.secrets import EnvSecretProvider

P = "/api/v1"
A = P + "/account"
ORIGIN = "http://localhost:3000"
MAIL = {"channel": "email", "destination": "nexus@example.test"}
PHONE = {"channel": "sms", "destination": "+12025550118"}


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXUS_ACCOUNT_MODE", "optional")
    monkeypatch.setenv("NEXUS_OTP_PROVIDER", "local")
    monkeypatch.setenv("NEXUS_STATE_DIR", str(tmp_path))
    settings = SimpleNamespace(app_env="test", execution_mode="LOCAL_DEMO", cors_origins=[ORIGIN])
    app = FastAPI()
    gateway.install(app, "LOCAL_DEMO")
    app.state.accounts = configure(settings)
    app.state.account_prefix = P
    app.include_router(accounts.router, prefix=P)
    app.include_router(gateway.router, prefix=P)
    return SimpleNamespace(client=lambda: TestClient(app, headers={"origin": ORIGIN}),
                           store=app.state.accounts, settings=settings,
                           inbox=tmp_path / "local-accounts" / "local-inbox.txt")


def request_code(site, client, data=MAIL):
    result = client.post(A + "/send", json=data).raise_for_status().json()
    assert result["expires_in"] == 600 and result["resend_in"] == 60
    assert set(result) == {"challenge", "expires_in", "resend_in"}
    return dict(data, challenge=result["challenge"], code=site.inbox.read_text())


def login(site, client, data=MAIL):
    check = request_code(site, client, data)
    result = client.post(A + "/verify", json=check).raise_for_status()
    assert result.json() == {"verified": True}
    assert "HttpOnly" in result.headers["set-cookie"] and "SameSite=strict" in result.headers["set-cookie"]
    assert client.post(A + "/verify", json=check).status_code == 401
    return client.get(A + "/status").json()["account"]


def bearer(client):
    data = client.post(P + "/sessions").raise_for_status().json()
    return {"Authorization": "Bearer " + data["access_token"]}


@pytest.mark.parametrize("second", [PHONE, dict(MAIL, destination="friend@example.test")])
def test_guest_and_personal_isolation(site, second):
    a, b, guest = site.client(), site.client(), site.client()
    assert login(site, a) != login(site, b, second)
    owner = bearer(a)
    assert a.get(P + "/graph", headers=owner).status_code == 200
    for other in (b, guest):
        assert other.get(P + "/graph", headers=owner).status_code == 401
    demo = bearer(guest)
    assert guest.get(P + "/graph", headers=demo).status_code == 200
    assert not guest.get(P + "/system/capabilities").json()["uploads"]
    assert guest.post(P + "/register/upload", headers=demo, json=[]).status_code == 403
    assert a.get(P + "/graph", headers=demo).status_code == 401
    token = a.cookies[site.store.cookie]
    assert a.post(A + "/logout").status_code == 204
    assert site.store.identify(token) is None
    assert a.get(P + "/graph", headers=owner).status_code == 401


def test_wrong_contact_cooldown_and_attempts(site):
    c = site.client()
    check = request_code(site, c)
    assert c.post(A + "/send", json=MAIL).status_code == 429
    assert c.post(A + "/verify", json={**check, **PHONE}).status_code == 401
    wrong = dict(check, code=str((int(check["code"])+1) % 1000000).zfill(6))
    for _ in range(5):
        assert c.post(A + "/verify", json=wrong).status_code == 401
    assert c.post(A + "/verify", json=check).status_code == 429
    assert c.get(A + "/status").json()["account"] is None


def test_expiry_and_account_continuity(site, monkeypatch):
    now = time.time()
    c = site.client()
    check = request_code(site, c)
    monkeypatch.setattr(time, "time", lambda: now + 601)
    assert c.post(A + "/verify", json=check).status_code == 401
    account = login(site, c)
    monkeypatch.setattr(time, "time", lambda: now + 4203)
    assert not c.get(A + "/status").json()["account"]
    assert login(site, c) == account


def test_server_gate_and_local_restrictions(site):
    c = site.client()
    site.store.mode = "required"
    assert c.post(P + "/sessions").status_code == 401
    assert c.post(A + "/send", json=MAIL, headers={"origin": "https://example.invalid"}).status_code == 403
    assert c.post(A + "/send", json=dict(MAIL, role="admin")).status_code == 422
    assert c.post(A + "/send", json=dict(MAIL, destination="test@example.org")).status_code == 422
    site.settings.app_env = "production"
    with pytest.raises(RuntimeError):
        configure(site.settings)


def test_simultaneous_sends(site):
    def attempt(_):
        try:
            site.store.send("email", MAIL["destination"], "test")
            return 200
        except HTTPException as err:
            return err.status_code
    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(attempt, range(4))) == [200, 429, 429, 429]


@pytest.mark.parametrize("data", [MAIL, PHONE])
def test_supabase_contract(monkeypatch, data):
    monkeypatch.setenv("SUPABASE_URL", "https://unit.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    provider = Supabase()
    field = "phone" if data["channel"] == "sms" else "email"
    destination = data["destination"]
    identity = str(uuid4())
    payload = {"access_token": "test", "user": {"id": identity, field: destination.lstrip("+"),
                                               field + "_confirmed_at": "confirmed"}}
    def mock(url, json, **kwargs):
        assert not kwargs["follow_redirects"] and not kwargs["trust_env"]
        assert json[field] == destination
        if url.endswith("/otp"):
            assert json["create_user"]
            body = {}
        else:
            assert url.endswith("/verify") and json["type"] == data["channel"]
            body = payload
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx, "post", mock)
    ref = provider.send(data["channel"], destination)
    assert provider.approve(ref, "123456", destination).endswith(identity)
    payload["user"].pop(field + "_confirmed_at")
    with pytest.raises(HTTPException):
        provider.approve(ref, "123456", destination)


def test_international_input():
    assert normalize("Test@例え.テスト", "email") == "test@xn--r8jz45g.xn--zckzah"
    assert normalize("+919000000000", "sms").startswith("+91")
    for value in ("bad@", "a@.invalid", "a@@example.test", "a\nb@example.test"):
        with pytest.raises(HTTPException):
            normalize(value, "email")


@pytest.mark.parametrize("digits", [6, 8])
def test_https_cookie_and_provider_failure(site, monkeypatch, digits):
    monkeypatch.setenv("NEXUS_EMAIL_OTP_DIGITS", str(digits))
    origin = "https://app.example.test"
    settings = SimpleNamespace(secret_provider=EnvSecretProvider.provider_name, secrets_dir="", vault_addr="",
                               vault_mount="secret", cors_origins=[origin])
    monkeypatch.setenv("NEXUS_OTP_PROVIDER", "supabase")
    monkeypatch.setenv("NEXUS_ACCOUNT_SECRET", uuid4().hex + uuid4().hex)
    monkeypatch.setenv("SUPABASE_URL", "https://unit.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    app = site.client().app
    app.state.accounts = configure(settings)
    assert site.client().get(A + "/status").status_code == 403
    gateway_key = uuid4().hex + uuid4().hex
    monkeypatch.setenv("NEXUS_GATEWAY_SECRET", gateway_key)
    proxied = site.client()
    assert proxied.get(A + "/status", headers={"x-forwarded-proto": "https"}).status_code == 403
    assert proxied.get(A + "/status", headers={"x-nexus-gateway": "invalid"}).status_code == 403
    proof = {"x-nexus-gateway": gateway_key}
    assert proxied.get(A + "/status", headers=proof).status_code == 200
    assert proxied.post(A + "/send", headers=proof, json=MAIL).status_code == 403
    client = TestClient(app, base_url="https://api.example.test", headers={"origin": origin})
    uid = str(uuid4())

    def response(operation, data):
        if operation == "otp":
            return {}
        return {"access_token": "test", "user": {
            "id": uid, "email_confirmed_at": "confirmed", "email": MAIL["destination"]}}

    monkeypatch.setattr(app.state.accounts.delivery, "call", response)
    monkeypatch.delenv("NEXUS_SMS_ENABLED", raising=False)
    monkeypatch.delenv("NEXUS_TEST_INBOX", raising=False)
    assert not client.get(A + "/status").json()["sms_enabled"]
    assert client.post(A + "/send", json=PHONE).status_code == 403
    monkeypatch.setenv("NEXUS_SMS_ENABLED", "true")
    assert client.get(A + "/status").json()["sms_enabled"]
    monkeypatch.setenv("NEXUS_TEST_INBOX", MAIL["destination"])
    assert not client.get(A + "/status").json()["sms_enabled"]
    assert client.get(A + "/status").json()["test_sender"]
    assert client.post(A + "/send", json=PHONE).status_code == 403
    assert client.post(A + "/send", json=dict(MAIL, destination="other@example.test")).status_code == 403
    ticket = client.post(A + "/send", json=MAIL).json()
    assert ticket.get("digits", 6) == digits
    challenge = ticket["challenge"]
    wrong_length = "012345" if digits == 8 else "01234567"
    assert client.post(A + "/verify", json=dict(MAIL, challenge=challenge, code=wrong_length)).status_code == 422
    result = client.post(A + "/verify", json=dict(MAIL, challenge=challenge, code="01234567"[:digits]))
    cookie = result.headers["set-cookie"]
    assert cookie.startswith("__Host-nexus=") and "Secure" in cookie and "Domain=" not in cookie
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie and "Path=/" in cookie
    owner = client.get(A + "/status").json()["account"]
    assert owner

    # Simulate an independent Supabase identity after sender verification.
    monkeypatch.delenv("NEXUS_TEST_INBOX")
    monkeypatch.delenv("NEXUS_SMS_ENABLED")
    friend = TestClient(app, base_url="https://api.example.test", headers={"origin": origin})
    address = dict(MAIL, destination="friend@another.test")
    friend_id = str(uuid4())

    def other_provider(operation, payload):
        assert payload["email"] == address["destination"]
        if operation == "otp":
            return {}
        return {"access_token": "test", "user": {
            "id": friend_id, "email_confirmed_at": "confirmed", "email": address["destination"]}}

    monkeypatch.setattr(app.state.accounts.delivery, "call", other_provider)
    assert friend.post(A + "/send", json=PHONE).status_code == 403
    ticket = friend.post(A + "/send", json=address).raise_for_status().json()
    friend.post(A + "/verify", json=dict(
        address, challenge=ticket["challenge"], code="12345678"[:digits])).raise_for_status()
    other = friend.get(A + "/status").json()["account"]
    assert other and other != owner
    assert friend.get(P + "/graph", headers=bearer(client)).status_code == 401
    friend.post(A + "/logout").raise_for_status()
    assert client.get(A + "/status").json()["account"] == owner


def test_provider_unavailable(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://unit.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    provider = Supabase()

    def unavailable(*args, **kwargs):
        raise httpx.TimeoutException("unreachable")

    monkeypatch.setattr(httpx, "post", unavailable)
    with pytest.raises(HTTPException) as error:
        provider.send("email", MAIL["destination"])
    assert error.value.status_code == 503


def test_per_client_and_global_limits(site):
    for i in range(100):
        if i == 15:
            with pytest.raises(HTTPException) as per_client:
                site.store.send("email", "new@example.test", "one")
            assert per_client.value.status_code == 429
        site.store.send("email", f"test{i}@example.test", "one" if i < 15 else str(i))
    with pytest.raises(HTTPException) as global_limit:
        site.store.send("email", "new@example.test", "another")
    assert global_limit.value.status_code == 429


def test_google_login_and_email_share_verified_identity(site, monkeypatch):
    from urllib.parse import parse_qs, urlsplit
    import base64
    import hashlib

    origin = "https://app.example.test"
    settings = SimpleNamespace(secret_provider=EnvSecretProvider.provider_name, secrets_dir="", vault_addr="",
                               vault_mount="secret", cors_origins=[origin])
    monkeypatch.setenv("NEXUS_OTP_PROVIDER", "supabase")
    monkeypatch.setenv("NEXUS_ACCOUNT_MODE", "required")
    monkeypatch.setenv("NEXUS_ACCOUNT_SECRET", uuid4().hex + uuid4().hex)
    monkeypatch.setenv("SUPABASE_URL", "https://unit.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    app = site.client().app
    store = app.state.accounts = configure(settings)
    client = TestClient(app, base_url=origin, headers={"origin": origin})
    other = TestClient(app, base_url=origin, headers={"origin": origin})
    uid = str(uuid4())
    monkeypatch.setattr(httpx, "get", lambda *a, **kw: httpx.Response(
        200, request=httpx.Request("GET", a[0]), json={"external": {"google": True}}))
    assert client.get(A + "/providers").json() == {"google": True}
    assert client.post(A + "/google", headers={"origin": "https://other.test"}).status_code == 403
    start = client.post(A + "/google", json={}).raise_for_status()
    url = urlsplit(start.json()["url"])
    assert url.netloc == "unit.supabase.co" and url.path == "/auth/v1/authorize"
    args = parse_qs(url.query)
    verifier = client.cookies[accounts.PKCE]
    assert verifier not in start.text
    assert "HttpOnly" in start.headers["set-cookie"] and "Secure" in start.headers["set-cookie"]
    assert args["redirect_to"] == [origin + "/login"]
    assert args["provider"] == ["google"] and args["code_challenge_method"] == ["s256"]
    assert args["code_challenge"] == [
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")]
    payload = {"code": str(uuid4())}
    assert other.post(A + "/exchange", json=payload).status_code == 401
    user = {"id": uid, "email": MAIL["destination"], "email_confirmed_at": "confirmed",
            "identities": [{"provider": "email"}]}

    def fake_exchange(operation, data):
        if operation == "token?grant_type=pkce":
            assert data == {"auth_code": payload["code"], "code_verifier": verifier}
        return {"access_token": "never exposed", "user": user}

    monkeypatch.setattr(store.delivery, "call", fake_exchange)
    assert client.post(A + "/exchange", json=payload).status_code == 401
    user["identities"].append({"provider": "google"})
    result = client.post(A + "/exchange", json=payload)
    assert result.json() == {"verified": True}
    assert accounts.PKCE not in client.cookies
    assert client.post(A + "/exchange", json=payload).status_code == 401
    monkeypatch.delenv("NEXUS_TEST_INBOX", raising=False)
    ticket = other.post(A + "/send", json=MAIL).raise_for_status().json()
    other.post(A + "/verify", json=dict(MAIL, challenge=ticket["challenge"],
               code="0" * ticket.get("digits", 6))).raise_for_status()
    assert other.cookies[store.cookie] != client.cookies[store.cookie]
    assert other.get(A + "/status").json()["account"] == client.get(A + "/status").json()["account"]
    assert client.get(P + "/graph", headers=bearer(client)).status_code == 200
    assert client.post(A + "/logout").status_code == 204
    assert client.get(A + "/status").json()["account"] is None


def test_no_google_when_local(site):
    c = site.client()
    assert c.get(A + "/providers").json() == {"google": False}
    assert c.post(A + "/google").status_code == 403
    assert c.post(A + "/exchange", json={"code": str(uuid4())}).status_code == 401
