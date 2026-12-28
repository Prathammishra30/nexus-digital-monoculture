import { test, expect } from "@playwright/test";
import { tour, btn, waitForPaint, audit } from "./rehearse";

const pages = [
  "Overview",
  "Synapse",
  "Kill Switch",
  "Mitigation",
  "Cortex",
  "Aegis",
  "Mirror",
  "Oracle",
  "Risk Analysis",
  "Reports",
  "Data Sources",
];
const widths = [
  320, 360, 375, 390, 412, 430, 768, 820, 1024, 1280, 1366, 1440, 1536, 1920, 2560,
  1093, 911, 683,
];
test("navigation, routes, custom 404 and history", async ({ page: p }) => {
  await p.goto("/#Synapse");
  await expect(p.locator(".canvas")).toBeVisible();
  await btn(p, "NEXUS workspace overview").click();
  await expect(p).toHaveTitle(/Overview/);
  await p.goBack();
  await expect(p).toHaveTitle(/Synapse/);
  await p.goForward();
  await expect(p).toHaveTitle(/Overview/);
  await p.locator("footer a").first().click();
  await expect(p).toHaveTitle(/Data Sources/);
  await p.goto("/#bad");
  await expect(p.getByText("Unknown view")).toBeVisible();
  await btn(p, "Return to Overview").click();
  expect((await p.goto("/missing"))?.status()).toBe(404);
  if (process.env.NEXUS_CAPTURE)
    await p.screenshot({ path: "../.nexus/after/404.png" });
  await p.getByRole("link", { name: "Return to Overview" }).click();
  await expect(p).toHaveTitle(/Overview/);
  expect((await p.request.get("/nexus.svg")).ok()).toBeTruthy();
});
test("width matrix, keyboard and accessibility", async ({ page: p }) => {
  test.setTimeout(150000);
  await p.goto("/dashboard");
  await expect(p.locator(".canvas")).toBeVisible();
  for (const name of pages) {
    await p.setViewportSize({ width: 1440, height: 900 });
    await p.locator("nav").getByRole("link", { name, exact: true }).click();
    await expect(p).toHaveTitle(new RegExp(name));
    if (name === "Oracle")
      await expect(p.locator("main")).toContainText("NO-GO");
    if (name === "Mirror") await expect(p.locator(".canvas")).toBeVisible();
    if (process.env.AXE) await audit(p, name);
    for (const width of widths) {
      await p.setViewportSize({
        width,
        height:
          width === 1366
            ? 768
            : width === 1920
              ? 1080
              : width === 683
                ? 384
                : 844,
      });
      await waitForPaint(p);
      expect
        .soft(
          await p.evaluate(
            () => document.documentElement.scrollWidth - innerWidth,
          ),
          name + " " + width,
        )
        .toBeLessThanOrEqual(0);
      if (width === 390 && process.env.AXE) await audit(p, name + " small");
      if (width === 390 && process.env.NEXUS_CAPTURE)
        await p.screenshot({ path: "../.nexus/mobile/" + name + ".png" });
    }
  }
  const open = btn(p, "Open navigation");
  await open.click();
  await expect(p.getByRole("dialog")).toBeVisible();
  await p.keyboard.press("Escape");
  await expect(open).toBeFocused();
  await p.keyboard.press("Enter");
  await p.mouse.click(660, 220);
  await expect(p.getByRole("dialog")).toHaveCount(0);
});
if (process.env.REHEARSE) {
  const mode = process.env.REHEARSE;
  if (mode === "video")
    test.use({ video: { mode: "on", size: { width: 1600, height: 900 } } });
  test.describe("rehearsals", () => {
    test.use(
      mode === "mobile"
        ? { viewport: { width: 390, height: 844 }, hasTouch: true }
        : {},
    );
    for (let i = 1; i <= Number(process.env.TOURS || 1); i++) {
      test("guided verification " + i, async ({ page }) => {
        test.setTimeout(190000);
        await tour(page, {
          paced: mode === "paced",
          video: mode === "video",
          mobile: mode === "mobile",
          axe: !!process.env.AXE,
        });
      });
    }
  });
}
