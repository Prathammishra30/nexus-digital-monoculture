import { test, expect } from "@playwright/test";
import { btn } from "./rehearse";

// Timings follow the speaker's script. Only the test waits, never the app.
if (process.env.SCREENING === "1") {
  test.use({
    colorScheme: "dark",
    video: { mode: "on", size: { width: 1920, height: 1080 } },
  });
  test("two-minute synthetic screening route", async ({ page: p }) => {
    test.setTimeout(175000);
    const errors: string[] = [];
    p.on("pageerror", (e) => errors.push(e.name));
    p.on("response", (r) => {
      if (r.status() >= 400) errors.push(String(r.status()));
    });
    const start = Date.now();
    const at = async (seconds: number) =>
      p.waitForTimeout(Math.max(0, start + seconds * 1000 - Date.now()));
    const nav = (name: string) =>
      p.locator("nav").getByRole("link", { name, exact: true }).click();
    await p.goto("/dashboard");
    await expect(p.locator(".canvas")).toHaveAttribute("data-count", "90");
    await at(6);
    await p.locator(".rank").first().click();
    await at(15);
    await p.getByLabel("Choose bank").selectOption({ label: "Bank 02" });
    const service = p.getByLabel("Service → vendor");
    await service.selectOption({ label: "CBS → CBS Provider A" });
    await expect(p.locator(".exposure strong")).toHaveText("13");
    await at(20);
    await service.selectOption({ label: "UPI → Shared TSP C" });
    await expect(p.locator(".exposure strong")).toHaveText("12");
    await at(24);
    await btn(p, "Trace dependency").click();
    await expect(p.locator(".inspector")).toContainText("Shared TSP C");
    await at(28);
    await btn(p, "Focus neighborhood").click();
    await at(31);
    await btn(p, "Simulate selection").click();
    await at(34);
    await btn(p, "Run simulation").click();
    await expect(p.locator(".impact strong")).toHaveText([
      "12",
      "12",
      "12",
      "60",
      "38",
    ]);
    await at(42);
    await btn(p, "Replay").click();
    await at(50);
    const paths = p.getByText("Failure paths", { exact: true });
    await paths.click();
    await at(54);
    await paths.click();
    await p.getByText("Source evidence", { exact: true }).click();
    await p.locator("details[open] details summary").first().click();
    await at(59);
    await btn(p, "Open report").click();
    await expect(btn(p, "Export HTML")).toBeVisible();
    await at(65);
    await nav("Mitigation");
    await at(68);
    await btn(p, "Test independent backup").click();
    await expect(p.getByText("Both providers share a region")).toBeVisible();
    await expect(p.locator(".impact strong").nth(3)).toHaveText("5");
    await expect(p.locator(".impact strong").nth(8)).toHaveText("0");
    await at(75);
    await btn(p, "Replay recovery").click();
    await at(83);
    await p.keyboard.press("Control+k");
    await p
      .getByLabel("Nexus command")
      .pressSequentially("fail the biggest vendor", { delay: 125 });
    await at(90);
    await p.keyboard.press("Enter");
    await expect(p.locator(".aiReceipt")).toContainText("CBS Provider A");
    await expect(p.locator(".impact strong").first()).toHaveText("13");
    await at(102);
    await nav("Mirror");
    await at(106);
    await btn(p, "Run experiment").click();
    await expect(p.locator("main")).toContainText("FALLBACK_DETERMINISTIC");
    await at(115);
    await btn(p, "NEXUS workspace overview").click();
    await expect(p.locator(".mission h1")).toBeVisible();
    await at(120);
    expect(errors).toEqual([]);
    console.log("Screening ms", Date.now() - start);
  });
}
