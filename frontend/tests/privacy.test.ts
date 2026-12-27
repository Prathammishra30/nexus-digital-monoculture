import { test, expect } from "@playwright/test";
import { audit, btn } from "./rehearse";
test("production policy links, storage, network and revocation", async ({
  page: p,
  context,
}) => {
  test.setTimeout(120000);
  const unexpected: string[] = [];
  context.on("request", (r) => {
    const u = new URL(r.url());
    if (
      /^https?:/.test(u.protocol) &&
      !["http://127.0.0.1:3185", "http://127.0.0.1:8185"].includes(u.origin)
    )
      unexpected.push(u.hostname);
  });
  p.on("console", (m) => {
    if (m.type() === "error" && /content security policy/i.test(m.text()))
      unexpected.push("CSP");
  });
  async function check() {
    expect(await context.cookies()).toEqual([]);
    expect(
      await p.evaluate(async () => [
        localStorage.length,
        sessionStorage.length,
        (await indexedDB.databases()).length,
        (await caches.keys()).length,
      ]),
    ).toEqual([0, 0, 0, 0]);
    expect(unexpected).toEqual([]);
  }
  const r = await p.goto("/#Synapse");
  expect(r?.headers()["content-security-policy"]).toContain(
    "script-src 'self'",
  );
  expect(r?.headers()["strict-transport-security"]).toContain("max-age=31536000");
  await expect(p.locator(".canvas")).toBeVisible();
  await check();
  await p.getByText(/Network relationships/).click();
  await expect(p.locator("tbody tr")).toHaveCount(112);
  for (const name of [
    "Overview",
    "Kill Switch",
    "Mitigation",
    "Cortex",
    "Aegis",
    "Mirror",
    "Oracle",
    "Risk Analysis",
    "Reports",
    "Data Sources",
  ]) {
    await p.locator("nav").getByRole("link", { name, exact: true }).click();
    await expect(p).toHaveTitle(new RegExp(name));
    await check();
  }
  const download = p.waitForEvent("download");
  await btn(p, "Export graph JSON").click();
  expect((await download).suggestedFilename()).toBe("nexus-graph.json");
  const revoked = p.waitForResponse((r) => r.request().method() === "DELETE");
  p.once("dialog", (dialog) => dialog.accept());
  await btn(p, "End session").click();
  expect((await revoked).status()).toBe(204);
  await expect(btn(p, "Start new session")).toBeVisible();
  await check();
  for (const slug of [
    "privacy-policy",
    "terms-and-conditions",
    "cookie-policy",
    "refund-policy",
  ]) {
    await p.locator('footer a[href="/' + slug + '"]').click();
    await expect(p.locator("h1")).toBeVisible();
    await expect(p.locator("footer a")).toHaveCount(4);
    for (const width of [
      320, 360, 375, 390, 412, 430, 768, 820, 1024, 1280, 1440, 1920,
    ]) {
      await p.setViewportSize({ width, height: 830 });
      if (width === 320 || width === 1440) await audit(p, slug);
      if (process.env.PRIVACY_CAPTURE && width === 390)
        await p.screenshot({
          path: "../.nexus/policy/" + slug + ".png",
          fullPage: true,
        });
      expect(
        await p.evaluate(() => document.documentElement.scrollWidth),
      ).toBeLessThanOrEqual(width);
    }
    await check();
  }
  console.log(
    "4 policies, zero cookies, storage entries, databases, cache names and unexpected origins at checkpoints",
  );
});
