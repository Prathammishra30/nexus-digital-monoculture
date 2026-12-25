import { test, expect } from "@playwright/test";
import { btn, audit } from "./rehearse";

test.use({hasTouch:true});
test("bank to dependency to evidence and mitigation", async ({ page: p }) => {
  await p.goto("/");
  const bank = p.getByLabel("Choose bank");
  await expect(bank.locator("option")).toHaveCount(25);
  await bank.selectOption({ label: "Bank 02" });
  const service = p.getByLabel("Service → vendor");
  await service.selectOption({ label: "UPI → Shared TSP C" });
  await btn(p, "Trace dependency").click();
  await expect(p.locator(".inspector")).toContainText("Shared TSP C");
  await btn(p, "Simulate selection").click();
  await btn(p, "Run simulation").click();
  await p.getByText("Source evidence", { exact: true }).click();
  await expect(p.locator(".impact strong").first()).toHaveText("12");
  await btn(p, "Compare mitigation").click();
  await expect(p).toHaveTitle(/Mitigation/);
});
for (const mode of ["dark", "light"] as const) {
  test(
    mode + " controls, graph, empty, errors and persisted preference",
    async ({ page: p }) => {
      test.setTimeout(60000); p.setDefaultTimeout(5000);
      await p.emulateMedia({ colorScheme: mode });
      await p.goto("/");
      await expect(p.locator("html")).toHaveAttribute("data-theme", mode);
      await expect(p.locator(".canvas")).toHaveAttribute("data-count", "90");
      await btn(p, "Toggle navigation").click();
      await btn(p, "Toggle navigation").click();
      await p.locator(".alerts summary").click();
      await audit(p, mode + " popup");
      await p.keyboard.press("Escape");
      await btn(p, "Explore graph").click();
      const filter = p.getByLabel("Node type");
      for (const value of await filter
        .locator("option")
        .evaluateAll((os) => os.map((o) => (o as HTMLOptionElement).value)))
        await filter.selectOption(value);
      await p.getByLabel("Search nodes").fill("impossible-provider-808");
      await expect(
        p.getByLabel("Select graph node").locator("option"),
      ).toHaveCount(1);
      await btn(p, "Reset view").click();
      await p
        .getByLabel("Select graph node")
        .selectOption({ label: "Shared TSP C" });
      await expect(p.locator(".tip")).toContainText("Shared TSP C");
      for (const name of [
        "Enable graph gestures",
        "Resume page scrolling",
        "Focus neighborhood",
        "Zoom in",
        "Zoom out",
        "Fit graph",
        "Focus neighborhood",
      ])
        await btn(p, name).click();
      if (await p.evaluate(() => document.fullscreenEnabled)) {
        await btn(p, "Fullscreen").click();
        await expect
          .poll(() => p.evaluate(() => !!document.fullscreenElement))
          .toBe(true);
        await btn(p, "Fullscreen").click();
      }
      await audit(p, mode + " Synapse");
      const sw = btn(p, "Switch light or dark theme");
      await sw.click();
      await expect(p.locator("html")).toHaveAttribute(
        "data-theme",
        mode === "dark" ? "light" : "dark",
      );
      await sw.click();
      await p.emulateMedia({ colorScheme: mode === "dark" ? "light" : "dark" });
      await p.reload();
      await expect(p.locator("html")).toHaveAttribute("data-theme", mode);
      await expect(p.locator(".canvas")).toBeVisible();
      expect(await p.evaluate(() => Object.keys(localStorage))).toEqual([
        "nexus.theme",
      ]);
      await p.route("**/sessions?*", (r) => r.abort());
      await p.reload();
      await expect(p.locator("main [role=alert]")).toBeVisible();
      await audit(p, mode + " unavailable");
    },
  );
}

