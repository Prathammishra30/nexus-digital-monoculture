// Run against scripts/demo.py --accounts --frontend-port 3001 --backend-port 8001.
// Refuse to use a real provider, trace a code, or contact a remote service.
import { chromium } from "playwright";
import { URL } from "node:url";
import console from "node:console";
/* global document, innerWidth */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import process from "node:process";

const baseURL = "http://127.0.0.1:3001";
const api = "http://127.0.0.1:8001";
const inbox = resolve(
  process.env.NEXUS_STATE_DIR || "../.nexus",
  "local-accounts",
  "local-inbox.txt",
);
const browser = await chromium.launch({
  channel: process.env.PW_CHANNEL || undefined,
});
const button = (p, name) => p.getByRole("button", { name, exact: true });
const loaded = (p) => p.locator("[data-loaded=true]").first().waitFor();
async function exercise(mobile) {
  const p = await browser.newPage({
    baseURL,
    isMobile: mobile,
    hasTouch: mobile,
    viewport: mobile
      ? { width: 375, height: 812 }
      : { width: 1440, height: 960 },
    colorScheme: mobile ? "dark" : "light",
    reducedMotion: mobile ? "reduce" : "no-preference",
  });
  await p.route("**/*", (route) =>
    [baseURL, api].includes(new URL(route.request().url()).origin)
      ? route.continue()
      : route.abort(),
  );
  await p.goto("/dashboard");
  await p.waitForURL("**/login");
  await p.getByText(/Local test only/).waitFor();
  if (mobile) {
    await button(p, "Phone").click();
    assert((await p.locator("select option").count()) > 230);
    await p.getByLabel("Country or region").selectOption("US");
    await p.getByLabel("Phone number").fill("2025550195");
  } else {
    await p.getByLabel("Email address").fill("browser@example.test");
  }
  const entry = p.getByLabel("Enter your code", { exact: true });
  await button(p, "Send code").click();
  await entry.waitFor();
  assert(await p.getByRole("button", { name: /Resend in/ }).isDisabled());
  assert(await p.evaluate(() => document.body.scrollWidth <= innerWidth));
  if (!mobile) {
    const wrong = String(
      (Number(readFileSync(inbox, "utf8")) + 1) % 1000000,
    ).padStart(6, "0");
    await entry.fill(wrong);
    await p
      .getByRole("alert")
      .filter({ hasText: "Invalid or expired code" })
      .waitFor();
    await p.waitForFunction(
      () => document.querySelector("input")?.value === "",
    );
    const resend = button(p, "Resend code");
    await resend.click({ timeout: 70000 });
    await p.getByRole("button", { name: /Resend in/ }).waitFor();
  }
  await entry.fill(readFileSync(inbox, "utf8").trim());
  await p.waitForURL("**/dashboard");
  await loaded(p);
  assert(
    (await p.context().cookies()).some(
      (c) => c.name === "nexus_local" && c.httpOnly && c.sameSite === "Strict",
    ),
  );
  if (!mobile) {
    await button(p, "Sign out").click();
    await p.waitForURL(baseURL + "/");
    assert.equal((await p.context().cookies()).length, 0);
    await p.getByRole("link", { name: "Try the bank demo" }).click();
    await loaded(p);
    assert(new URL(p.url()).searchParams.get("demo") === "1");
    assert.equal((await p.context().cookies()).length, 0);
  }
  await p.close();
}
try {
  await exercise(false);
  await exercise(true);
  console.log(
    "Email, wrong code, timed resend, sign out, guest demo and mobile phone sign-in passed.",
  );
} catch {
  // Keep browser logs, form fields and OTPs out of failure output.
  process.exitCode = 1;
  console.error(
    "Account flow failed. Check local preview, inbox path and cooldown.",
  );
} finally {
  await browser.close();
}
