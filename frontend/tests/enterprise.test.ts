import { test, expect, type Page } from "@playwright/test";
import { audit, btn, waitForPaint } from "./rehearse";

const nav = (p: Page, name: string) =>
  p.locator("nav").getByRole("link", { name, exact: true }).click();
test.use({
  viewport: { width: 1440, height: 940 },
  video: process.env.CLIP
    ? { mode: "on", size: { width: 1080, height: 705 } }
    : "off",
});
test("rankings, review order, undo, vendor details and session alerts", async ({
  page: p,
}) => {
  test.setTimeout(80000);
  const errors: string[] = [];
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  await p.addInitScript(() => {
    const perf = { long: [] as number[], events: [] as number[] };
    Object.assign(window, { perf });
    if (PerformanceObserver.supportedEntryTypes.includes("longtask"))
      new PerformanceObserver((l) =>
        l.getEntries().forEach((e) => perf.long.push(e.duration)),
      ).observe({ type: "longtask" });
    if (PerformanceObserver.supportedEntryTypes.includes("event"))
      new PerformanceObserver((l) =>
        l.getEntries().forEach((e) => {
          if (
            (e as PerformanceEntry & { interactionId?: number }).interactionId
          )
            perf.events.push(e.duration);
        }),
      ).observe({
        type: "event",
        durationThreshold: 16,
      } as PerformanceObserverInit);
  });
  await p.goto("/dashboard");
  await expect(p.locator(".canvas")).toBeVisible();
  const alert = p.locator(".alerts summary");
  await alert.focus();
  await p.keyboard.press("Enter");
  await expect(
    p.getByRole("heading", { name: "Session notifications" }),
  ).toBeVisible();
  await p.keyboard.press("Escape");
  await expect(alert).toBeFocused();
  const action = p.locator(".lead .primary");
  await action.hover({ position: { x: 8, y: 12 } });
  await p.mouse.down();
  await expect
    .poll(() => action.evaluate((el) => Number(getComputedStyle(el).scale)))
    .toBeLessThan(1);
  await p.mouse.move(1, 1);
  await p.mouse.up();
  await expect(p).toHaveTitle(/Overview/);
  const ranks = await p.locator(".rank b").allTextContents();
  const tab = p.getByRole("tab", { name: "Review list" });
  await p.getByRole("tab", { name: "By impact" }).focus();
  await p.keyboard.press("ArrowRight");
  await expect(tab).toBeFocused();
  await expect(tab).toHaveAttribute("aria-selected", "true");
  await expect
    .poll(() =>
      tab.evaluate((el) => {
        if (!(el instanceof HTMLElement)) return false;
        const bar = el.parentElement!;
        const ink = getComputedStyle(bar, "::after");
        return (
          Math.abs(parseFloat(ink.width) - el.offsetWidth) < 1 &&
          Math.abs(parseFloat(ink.translate) - el.offsetLeft) < 1
        );
      }),
    )
    .toBe(true);
  const queue = p.locator(".queueName");
  await expect(queue).toHaveText(ranks);
  const handle = p.locator(".handle").first();
  await handle.focus();
  await p.keyboard.press("ArrowDown");
  await expect(queue.nth(1)).toHaveText(ranks[0]);
  await p.keyboard.press("ArrowUp");
  await expect(queue).toHaveText(ranks);
  await p.locator(".queueRow").last().scrollIntoViewIfNeeded();
  await p.waitForTimeout(260);
  const a = await handle.boundingBox(),
    b = await p.locator(".handle").nth(2).boundingBox();
  for (const cancel of [true, false]) {
    await p.mouse.move(a!.x + 16, a!.y + 16);
    await p.mouse.down();
    await p.mouse.move(b!.x + 16, b!.y + 24, { steps: 6 });
    await expect(p.locator("[data-dragging]")).toHaveCount(1);
    if (cancel) await p.keyboard.press("Escape");
    await p.mouse.up();
    if (cancel) await expect(queue).toHaveText(ranks);
    else await expect(queue.nth(2)).toHaveText(ranks[0]);
    await p.waitForTimeout(260);
  }
  const prior = await queue.allTextContents();
  await p
    .locator(".queueRow")
    .first()
    .getByRole("button", { name: /Remove/ })
    .click();
  await expect(queue).toHaveCount(prior.length - 1);
  await expect(btn(p, "Undo")).toBeFocused();
  await p.keyboard.press("Enter");
  await expect(queue).toHaveText(prior);
  await audit(p, "review list");
  await expect(p.locator("#reviewPanel .numeric [aria-hidden]")).toHaveText(
    String(prior.length),
  );
  await p.getByRole("tab", { name: "By impact" }).click();
  await expect(p.locator(".rank b")).toHaveText(ranks);
  await nav(p, "Data Sources");
  const input = p.getByLabel("Find vendor");
  await input.fill("no-such-vendor");
  await expect(p.getByText(/No providers match/)).toBeVisible();
  await btn(p, "Clear filters").click();
  const provider = p.locator(".inventory th button").first();
  const names = p.locator(".fold button.plain");
  const before = await names.allTextContents();
  expect(before).toHaveLength(12);
  await provider.click();
  await expect(names).toHaveText([...before].reverse());
  await provider.click();
  await provider.click();
  await expect(provider).toBeFocused();
  await input.fill("Shared TSP C");
  await expect(names).toHaveCount(1);
  await names.first().click();
  await names.first().click();
  await names.first().click();
  await expect(names.first()).toHaveAttribute("aria-expanded", "true");
  await audit(p, "provider expanded");
  await names.first().focus();
  await p.keyboard.press("Escape");
  await expect(names.first()).toBeFocused();
  await p.emulateMedia({ reducedMotion: "reduce" });
  await input.fill("");
  await waitForPaint(p);
  await expect(p.locator(".inventory .numeric [aria-hidden]")).toHaveText("12");
  await p.locator(".inventory th button").nth(1).click();
  expect(
    await p
      .locator(".inventory")
      .evaluate((el) => el.getAnimations({ subtree: true }).length),
  ).toBe(0);
  await input.fill("Shared TSP C");
  await names.first().click();
  await btn(p, "Trace in Synapse").click();
  await expect(p).toHaveTitle(/Synapse/);
  await expect(p.locator(".inspector")).toContainText("Shared TSP C");
  await p.goBack();
  await expect(p).toHaveTitle(/Data Sources/);
  await nav(p, "Overview");
  await tab.click();
  await expect(queue).toHaveText(prior);
  await p
    .locator(".queueRow")
    .first()
    .getByRole("button", { name: /Remove/ })
    .click();
  await btn(p, "Undo").click();
  await expect(queue).toHaveText(prior);
  console.log(
    "Lab",
    await p.evaluate(() =>
      JSON.stringify((window as unknown as { perf: object }).perf),
    ),
  );
  expect(errors).toEqual([]);
});
test("double root size, mobile reflow and no hidden actions", async ({
  page: p,
}) => {
  test.setTimeout(100000);
  await p.goto("/dashboard");
  await expect(p.locator(".canvas")).toBeVisible();
  const screens = await p.locator("nav a").allTextContents();
  await p.evaluate(() => (document.documentElement.style.fontSize = "200%"));
  for (const name of screens) {
    await nav(p, name);
    await waitForPaint(p);
    expect
      .soft(
        await p.evaluate(
          () => document.documentElement.scrollWidth - innerWidth,
        ),
        name,
      )
      .toBeLessThanOrEqual(0);
  }
  await p.evaluate(() => (document.documentElement.style.fontSize = ""));
  await p.setViewportSize({ width: 320, height: 700 });
  await btn(p, "Open navigation").click();
  await nav(p, "Data Sources");
  await p.getByLabel("Find vendor").fill("CBS");
  await p.locator(".fold button.plain").first().click();
  await expect(p.locator(".foldBody:not([inert])")).toHaveCount(1);
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth - innerWidth),
  ).toBeLessThanOrEqual(0);
});

test.describe("touch controls", () => {
  test.use({ hasTouch: true, viewport: { width: 844, height: 390 } });
  test("landscape review without precision dragging", async ({ page: p }) => {
    await p.goto("/dashboard");
    await p.getByRole("tab", { name: "Review list" }).tap();
    const queue = p.locator(".queueName");
    const names = await queue.allTextContents();
    expect(names.length).toBeGreaterThan(1);
    await p.getByRole("button", { name: /^Move down / }).first().tap();
    await expect(queue.nth(1)).toHaveText(names[0]);
    await p.setViewportSize({ width: 390, height: 844 });
    await p.getByRole("button", { name: /^Move up / }).nth(1).tap();
    await expect(queue).toHaveText(names);
    expect(await p.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  });
});
