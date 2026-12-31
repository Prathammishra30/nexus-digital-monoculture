import { useEffect, useState, type ReactNode } from "react";
import { LogIn, LogOut } from "lucide-react";
import { guestDemo } from "../services/api";
import { status, signOut, type AccountStatus } from "../services/account";

export function AccountGate({
  children,
}: {
  children: (account: string | null) => ReactNode;
}) {
  const [session, setSession] = useState<AccountStatus>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let closed = false,
      generation = 0;
    let timer: ReturnType<typeof setTimeout>;
    async function check() {
      // The optional guest path never sends a login cookie. Access to each
      // sample and session is still enforced by the API.
      if (guestDemo()) {
        setSession({
          account: null,
          expires: null,
          required: false,
          local: false,
        });
        return;
      }
      const current = ++generation;
      try {
        const next = await status();
        if (closed || current !== generation) return;
        if (!next.account) {
          const assistant =
            new URLSearchParams(location.search).get("assistant") === "open";
          location.replace(
            "/login" + (assistant ? "?assistant=open" : "") + location.hash,
          );
          return;
        }
        clearTimeout(timer);
        if (next.expires)
          timer = setTimeout(
            () => location.replace("/login"),
            Math.max(0, next.expires * 1000 - Date.now()),
          );
        setFailed(false);
        setSession(next);
      } catch {
        if (!closed && current === generation) setFailed(true);
      }
    }
    function hide() {
      generation++;
      setSession(undefined);
    }
    function restore(e: PageTransitionEvent) {
      if (e.persisted) void check();
    }
    void check();
    window.addEventListener("focus", check);
    window.addEventListener("pagehide", hide);
    window.addEventListener("pageshow", restore);
    return () => {
      closed = true;
      clearTimeout(timer);
      window.removeEventListener("focus", check);
      window.removeEventListener("pagehide", hide);
      window.removeEventListener("pageshow", restore);
    };
  }, []);
  if (failed)
    return (
      <main role="alert">
        Sign-in unavailable.{" "}
        <button onClick={() => location.reload()}>Retry</button>
      </main>
    );
  return session ? (
    children(session.account)
  ) : (
    <main role="status">Checking workspace access…</main>
  );
}

export function AccountAction({ account }: { account: string | null }) {
  const [failed, setFailed] = useState(false);
  if (!account)
    return (
      <a href="/login?workspace=1" className="backToHome" aria-label="Sign in">
        <LogIn />
        <span>Guest · Sign in</span>
      </a>
    );
  return (
    <button
      className="backToHome"
      title={"Sign out of account " + account}
      aria-label={failed ? "Retry sign out" : "Sign out"}
      onClick={async () => {
        try {
          await signOut();
          location.replace("/");
        } catch {
          setFailed(true);
        }
      }}
    >
      <LogOut />
      <span>
        {failed ? "Retry sign out" : "Sign out · " + account.slice(0, 6)}
      </span>
    </button>
  );
}
