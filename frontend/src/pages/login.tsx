import Head from "next/head";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  LockKeyhole,
  Mail,
  Smartphone,
} from "lucide-react";
import {
  getCountries,
  getCountryCallingCode,
  parsePhoneNumberFromString,
  type CountryCode,
} from "libphonenumber-js";
import { Wordmark, ThemeSwitch } from "../components/Brand";
import { Horizon } from "../components/NetworkArt";
import PadlockOtp from "../components/ui/padlock-otp";
import { accountsEnabled, accountMode, hostedAccounts } from "../services/api";
import {
  providers,
  googleLogin,
  exchangeGoogle,
  sendCode,
  signOut,
  status,
  verifyCode,
  type AccountStatus,
  type Ticket,
} from "../services/account";
import s from "../login.module.css";

const regions = new Intl.DisplayNames("en", { type: "region" });
const countries = getCountries()
  .map((id) => ({
    id,
    name: regions.of(id) || id,
    dial: getCountryCallingCode(id),
  }))
  .sort((a, b) => a.name.localeCompare(b.name, "en"));

function dashboard() {
  const query = new URLSearchParams(location.search);
  location.replace(
    "/dashboard" +
      (query.get("assistant") === "open" ? "?assistant=open" : "") +
      location.hash,
  );
}

export default function Login() {
  const [google, setGoogle] = useState(false);
  const [session, setSession] = useState<AccountStatus>();
  const [error, setError] = useState("");
  const [channel, setChannel] = useState<"email" | "sms">("email");
  const [email, setEmail] = useState("");
  const [country, setCountry] = useState<CountryCode>("IN");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [ticket, setTicket] = useState<Ticket>();
  const digits = ticket?.digits ?? 6;
  const [sending, setSending] = useState(false);
  const [recipient, setRecipient] = useState("");
  const [destination, setDestination] = useState("");
  const sms = channel === "sms";

  useEffect(() => {
    if (!accountsEnabled) return;
    // Remove the short-lived code before other requests or navigation.
    const query = new URLSearchParams(location.search);
    const code = query.get("code");
    const denied =
      query.has("error") ||
      new URLSearchParams(location.hash.slice(1)).has("error");
    if (code || denied) history.replaceState(history.state, "", "/login");
    if (denied) setError("Google sign-in was cancelled or declined.");
    if (hostedAccounts)
      void providers()
        .then((p) => setGoogle(p.google))
        .catch(() => setGoogle(false));
    async function load() {
      if (code && !denied && hostedAccounts) {
        try {
          if (
            (await exchangeGoogle(code)).verified &&
            (await status()).account
          ) {
            dashboard();
            return;
          }
        } catch {
          setError("Google sign-in could not finish. Please start again.");
        }
      }
      setSession(await status());
    }
    void load().catch(() =>
      setError("Sign-in is unavailable. Please try again."),
    );
  }, []);
  async function send() {
    setError("");
    const number = sms
      ? parsePhoneNumberFromString(phone.trim(), {
          defaultCountry: country,
          extract: false,
        })
      : undefined;
    if (
      sms &&
      (!number?.isPossible() ||
        number.ext ||
        number.countryCallingCode !== getCountryCallingCode(country))
    ) {
      setError("Check the selected country and phone number.");
      return;
    }
    const address = number?.number || email.trim();
    setSending(true);
    try {
      const next = await sendCode(channel, address);
      setDestination(address);
      setRecipient(
        sms
          ? "••• " + address.slice(-4)
          : address[0] + "•••@" + address.split("@").pop(),
      );
      setCode("");
      setTicket(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send a code.");
    } finally {
      setSending(false);
    }
  }
  async function verify(value: string) {
    setError("");
    if (!ticket) return false;
    try {
      if (
        (await verifyCode(ticket.challenge, value, channel, destination))
          .verified &&
        (await status()).account
      )
        return true;
      setError(
        "Sign-in cookie unavailable. Check browser settings and try again.",
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not verify your code.",
      );
    }
    return false;
  }

  return (
    <div className={s.page}>
      <Head>
        <title>Sign in · NEXUS</title>
        <meta name="robots" content="noindex" />
      </Head>
      <div className={s.sky}>
        <Horizon className={s.mesh} />
      </div>
      <div className={s.nav}>
        <a href="/" aria-label="NEXUS home">
          <Wordmark />
        </a>
        <ThemeSwitch />
      </div>
      <main className={s.wrap}>
        {!accountsEnabled ? (
          <div className={s.box}>
            <h1>Sign-in is off</h1>
            <p>This installation runs the synthetic demo without accounts.</p>
            <a href="/dashboard">Open dashboard</a>
          </div>
        ) : !session ? (
          <div className={s.box}>
            {error ? (
              <button onClick={() => location.reload()}>Retry sign-in</button>
            ) : (
              <p role="status">
                Checking sign-in…{" "}
                {hostedAccounts &&
                  "After inactivity the server can take about a minute to start."}
              </p>
            )}
            {accountMode === "optional" && (
              <a className={s.change} href="/dashboard?demo=1">
                Try the bank demo
              </a>
            )}
          </div>
        ) : session.account ? (
          <div className={s.box}>
            <h1>You're signed in</h1>
            <p>Account {session.account}</p>
            <button className={s.primary} onClick={dashboard}>
              Open dashboard <ArrowRight />
            </button>
            <button
              className={s.change}
              onClick={() =>
                signOut()
                  .then(() => location.replace("/"))
                  .catch(() => setError("Sign out failed. Please retry."))
              }
            >
              Sign out
            </button>
          </div>
        ) : ticket ? (
          <>
            <h1 className={s.sr}>Verify your sign-in</h1>
            <PadlockOtp
              key={ticket.challenge}
              length={digits}
              value={code}
              onValueChange={setCode}
              disabled={sending}
              onVerify={verify}
              onOpen={() => setTimeout(dashboard, 850)}
              onResend={send}
              expiresIn={ticket.expires_in}
              resendIn={ticket.resend_in}
              copy={{
                description: session.local
                  ? "Read the 6 digits in local-inbox.txt."
                  : digits + " digits sent to " + recipient,
                openDescription: "Opening your workspace…",
                resend: sending ? "Sending…" : "Resend code",
              }}
            />
            <button
              className={s.change}
              disabled={sending || code.length === digits}
              onClick={() => {
                setTicket(undefined);
                setError("");
                setCode("");
              }}
            >
              <ArrowLeft /> Change {sms ? "phone number" : "email"}
            </button>
          </>
        ) : (
          <form
            className={s.box}
            onSubmit={(event) => {
              event.preventDefault();
              void send();
            }}
          >
            <div className={s.mark}>
              <LockKeyhole />
            </div>
            <h1>
              {session.test_sender ? "Welcome to NEXUS" : "Sign in to NEXUS"}
            </h1>
            {google && (
              <button
                type="button"
                className={s.primary}
                disabled={sending}
                onClick={async () => {
                  setSending(true);
                  setError("");
                  try {
                    await googleLogin();
                  } catch {
                    setError(
                      "Unable to start Google sign-in. Please try again.",
                    );
                    setSending(false);
                  }
                }}
              >
                Continue with Google <ArrowRight />
              </button>
            )}
            {session.test_sender &&
              !session.required &&
              accountMode === "optional" && (
                <a
                  className={google ? s.change : s.primary}
                  href="/dashboard?demo=1"
                >
                  Try the bank demo <ArrowRight />
                </a>
              )}
            <p>
              {session.test_sender
                ? "Email sign-in is currently limited to the project owner."
                : "New here? Your first verified code creates your account. Use the same email to sign in again."}
            </p>
            {session.sms_enabled && !session.test_sender && (
              <div
                className={s.options}
                role="group"
                aria-label="Delivery method"
              >
                {(["email", "sms"] as const).map((item) => (
                  <button
                    type="button"
                    key={item}
                    aria-pressed={channel === item}
                    disabled={sending}
                    onClick={() => {
                      setChannel(item);
                      setError("");
                    }}
                  >
                    {item === "email" ? (
                      <>
                        <Mail /> Email
                      </>
                    ) : (
                      <>
                        <Smartphone /> Phone
                      </>
                    )}
                  </button>
                ))}
              </div>
            )}
            {sms ? (
              <>
                <label>
                  Country or region
                  <select
                    disabled={sending}
                    value={country}
                    onChange={(e) => setCountry(e.target.value as CountryCode)}
                  >
                    {countries.map(({ id, name, dial }) => (
                      <option key={id} value={id}>
                        {name} (+{dial})
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Phone number
                  <input
                    type="tel"
                    disabled={sending}
                    autoComplete="tel-national"
                    value={phone}
                    required
                    maxLength={30}
                    placeholder="National number"
                    onChange={(e) => setPhone(e.target.value)}
                  />
                </label>
              </>
            ) : (
              <label>
                Email address
                <input
                  type="text"
                  inputMode="email"
                  autoComplete="email"
                  autoCapitalize="none"
                  spellCheck={false}
                  required
                  maxLength={254}
                  disabled={sending}
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </label>
            )}
            {session.local && (
              <p className={s.note}>
                Local test only.{" "}
                {sms
                  ? "Choose United States (+1) and use 202 555 0112."
                  : "Use an address like judge@example.test."}{" "}
                No message leaves this device.
              </p>
            )}
            <button type="submit" className={s.primary} disabled={sending}>
              {sending ? "Requesting code…" : "Send code"} <ArrowRight />
            </button>
            {!session.test_sender &&
              !session.required &&
              accountMode !== "required" && (
                <a className={s.change} href="/dashboard?demo=1">
                  Explore the synthetic demo as a guest
                </a>
              )}
          </form>
        )}
        {error && (
          <div className={s.error} role="alert">
            {error}
          </div>
        )}
        <a className={s.home} href="/">
          <ArrowLeft /> Back to home
        </a>
      </main>
    </div>
  );
}
