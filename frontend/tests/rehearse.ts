import { test, expect, type Page } from "@playwright/test";
import { AxeBuilder } from "@axe-core/playwright";

export const btn = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
export const waitForPaint = (p: Page) =>
  p.evaluate(
    () =>
      new Promise<void>((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
      ),
  );
const heap = (p: Page) =>
  p.evaluate(
    () =>
      (performance as Performance & { memory?: { usedJSHeapSize: number } })
        .memory?.usedJSHeapSize,
  );
export async function audit(p: Page, view: string) {
  const result = await new AxeBuilder({ page: p })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  for (const issue of result.violations)
    console.log(
      "AXE",
      view,
      issue.impact,
      issue.id,
      issue.nodes[0].target,
      issue.nodes[0].failureSummary?.slice(-220),
    );
  expect
    .soft(
      result.violations.map((x) => x.id),
      view,
    )
    .toEqual([]);
}
export async function tour(
  p: Page,
  { paced = false, video = false, mobile = false, axe = false } = {},
) {
  const errors: string[] = [];
  const elapsed = () => Date.now() - start;
  const start = Date.now();
  let calls = 0;
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  p.on("response", (r) => {
    if (r.status() >= 400)
      errors.push(new URL(r.url()).pathname + " " + r.status());
    if (r.url().endsWith("simulate/kill")) calls++;
  });
  p.on("requestfailed", (r) => errors.push(new URL(r.url()).pathname));
  await p.goto("/dashboard");
  await expect(p.locator(".canvas")).toBeVisible();
  const initial = await heap(p);
  if (video) {
    await p.waitForTimeout(900);
    await p.locator(".rank").first().click();
    await p.waitForTimeout(1650);
  }
  await btn(p, "Demo Mode").click();
  const ends = [15, 35, 40, 65, 90, 102, 110, 135, 150];
  const stages = [
    "Overview",
    "Synapse",
    "Kill Switch",
    "Kill Switch",
    "Mitigation",
    "Cortex",
    "Aegis",
    "Mirror",
    "Reports",
  ];
  for (let i = 0; i < stages.length; i++) {
    if (i) await btn(p, "Next").click();
    await expect(p.locator(".guide")).toContainText(i + 1 + " / 9");
    await expect(p.locator(".shell")).toHaveAttribute("data-view", stages[i]);
    await expect(p.locator("main").getByRole("alert")).toHaveCount(0);
    if (i === 0) await expect(p.locator("h1")).toContainText("13 of 25");
    if (i === 1) {
      await expect(p.locator(".canvas")).toHaveAttribute(
        "data-selected",
        "vendor:shared-tsp-c",
      );
    }
    if (i === 3) {
      await expect(p.locator(".impact strong")).toHaveText([
        "12",
        "12",
        "12",
        "60",
        "38",
      ]);
      if (mobile) await p.locator(".canvas").scrollIntoViewIfNeeded();
      await expect(p.locator(".canvas")).toHaveAttribute("data-unknown", "38");
      await expect
        .poll(
          async () =>
            (await p.locator(".canvas").getAttribute("data-affected"))?.split(
              ",",
            ).length,
        )
        .toBe(12);
    }
    if (i === 4) {
      await expect(p.locator(".impact strong").nth(8)).toHaveText("0");
      await expect(p.locator('[data-intent="recover"]')).toHaveAttribute(
        "data-edges",
        "proposal:independent",
      );
      if (video) {
        await btn(p, "Replay recovery").click();
      }
    }
    if (i === 5)
      await expect(p.locator("main")).toContainText("OFFLINE DETERMINISTIC");
    if (i === 6)
      await expect(p.locator("main")).toContainText("Evidence registry");
    if (i === 7) {
      await expect(p.locator("main")).toContainText("FALLBACK_DETERMINISTIC");
      await expect(p.locator(".canvas")).toBeVisible();
    }
    if (i === 8) await expect(btn(p, "Export HTML")).toBeVisible();
    if (axe) await audit(p, stages[i]);
    if (mobile)
      await p.screenshot({
        path: "../.nexus/mobile/" + i + ".png",
        fullPage: true,
      });
    if (video) await p.waitForTimeout(i === 3 ? 900 : 1800);
    if (paced) await p.waitForTimeout(Math.max(0, ends[i] * 1000 - elapsed()));
  }
  await btn(p, "Finish").click();
  if (video) {
    await p.setViewportSize({ width: 390, height: 844 });
    await btn(p, "Open navigation").click();
    await p.waitForTimeout(1000);
    await p.locator("nav").getByRole("link", { name: "Overview" }).click();
    await p.waitForTimeout(1250);
  }
  console.log(
    "Tour",
    test.info().title,
    elapsed(),
    initial,
    await heap(p),
    calls,
    errors,
  );
  expect(calls).toBe(1);
  expect(errors).toEqual([]);
}
