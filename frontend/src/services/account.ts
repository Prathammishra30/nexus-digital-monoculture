import { BASE, hostedAccounts } from "./api";

export type AccountStatus = {
  account: string | null;
  expires: number | null;
  required: boolean;
  local: boolean;
  test_sender?: boolean;
};
export type Ticket = {
  challenge: string;
  digits?: 6 | 7 | 8;
  expires_in: number;
  resend_in: number;
};

async function call<T>(operation: string, body?: object): Promise<T> {
  const response = await fetch(BASE + "/account/" + operation, {
    credentials: "include",
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(
      hostedAccounts && operation === "status" ? 90_000 : 14_000,
    ),
    ...(body && {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  }).catch(() => null);
  if (!response?.ok) {
    const status = response?.status;
    if (status === 403 && operation === "send")
      throw new Error(
        "Email delivery is restricted. Use the guest demo or the authorized test inbox.",
      );
    if (status === 429)
      throw new Error("Too many attempts. Please wait before trying again.");
    if (status === 422)
      throw new Error("Check your email address or phone number.");
    if (status === 401)
      throw new Error("Invalid or expired code. Check the latest code.");
    throw new Error("Could not reach sign-in. Please try again.");
  }
  if (response.status === 204) return undefined as T;
  try {
    return await response.json();
  } catch {
    throw new Error("Invalid sign-in response. Please retry.");
  }
}
export const status = () => call<AccountStatus>("status");
export const sendCode = (channel: "email" | "sms", destination: string) =>
  call<Ticket>("send", { channel, destination });
export const verifyCode = (
  challenge: string,
  code: string,
  channel: "email" | "sms",
  destination: string,
) =>
  call<{ verified: boolean }>("verify", {
    challenge,
    code,
    channel,
    destination,
  });
export const signOut = () => call<void>("logout", {});
