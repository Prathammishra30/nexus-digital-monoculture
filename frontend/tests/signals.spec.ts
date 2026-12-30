import { test, expect } from "@playwright/test";
import { btn, waitForPaint } from "./rehearse";

test.use({ hasTouch: true });
test("measure real pointer and touch contact, viewport alignment and cleanup", async ({
  page: p,
}) => {
  const errors: string[] = [];
  p.on("pageerror", (e) => errors.push(e.message));
  await p.addInitScript(() => {
    const samples = { lcp: 0, cls: 0 };
    Object.assign(window, { samples });
    if (
      PerformanceObserver.supportedEntryTypes.includes(
        "largest-contentful-paint",
      )
    ) {
      new PerformanceObserver((list) => {
        for (const e of list.getEntries()) samples.lcp = e.startTime;
      }).observe({ type: "largest-contentful-paint", buffered: true });
      new PerformanceObserver((list) => {
        for (const e of list.getEntries() as (PerformanceEntry & {
          hadRecentInput: boolean;
          value: number;
        })[])
          if (!e.hadRecentInput) samples.cls += e.value;
      }).observe({ type: "layout-shift", buffered: true });
    }
  });
  const graph = p.waitForResponse("**/graph");
  await p.goto("/dashboard");
  const data = (await (await graph).json()).findings;
  const canvas = p.locator(".canvas"),
    ripple = p.locator(".ripple");
  await expect(canvas).toHaveAttribute("data-count", "90");
  await waitForPaint(p);
  console.log(
    "Load",
    await p.evaluate(() => ({
      ...(window as unknown as { samples: object }).samples,
      fcp: performance.getEntriesByName("first-contentful-paint")[0]?.startTime,
      graph: performance.now(),
      js: (
        performance.getEntriesByType("resource") as PerformanceResourceTiming[]
      )
        .filter((e) => e.name.split("?")[0].endsWith(".js"))
        .reduce((n, r) => n + r.encodedBodySize, 0),
    })),
  );
  const top = p.locator(".rank").first();
  await btn(p, "Enable graph gestures").click();
  const t = Date.now();
  await top.click();
  await expect(ripple).toHaveAttribute("data-active", "true");
  console.log("Contact ms", Date.now() - t);
  const origin = async () =>
    (await ripple.getAttribute("data-origin"))!.split(",").map(Number);
  const pos = await origin();
  const current = await canvas.getAttribute("data-selected");
  const ids = await ripple.getAttribute("data-edges");
  expect(ids).toBeTruthy();
  for (const id of ids!.split(","))
    expect(
      data.edges.some((e: { edge_id: string }) => e.edge_id === id),
    ).toBeTruthy();
  await btn(p, "Zoom in").click();
  await waitForPaint(p);
  const z = await origin();
  const bounds = (await canvas.boundingBox())!;
  for (const [i, half] of [bounds.width / 2, bounds.height / 2].entries())
    expect(Math.abs(z[i] - half - (pos[i] - half) * 1.25)).toBeLessThan(2);
  await canvas.tap({ position: { x: z[0], y: z[1] } });
  await expect(canvas).toHaveAttribute("data-selected", current!);
  console.log(
    "Frames",
    await p.evaluate(async () => {
      const arr: number[] = [];
      let last = performance.now();
      for (let i = 0; i < 36; i++) {
        const now = await new Promise<number>((ok) =>
          requestAnimationFrame(ok),
        );
        arr.push(now - last);
        last = now;
      }
      return arr.sort((a, b) => a - b).filter((_, i) => [18, 34].includes(i));
    }),
  );
  await top.click();
  // Firefox may scroll the graph's top edge above the viewport to show
  // the selected row. Start the real drag on visible graph background.
  await canvas.evaluate((el) =>
    el.scrollIntoView({ block: "center", behavior: "instant" }),
  );
  await waitForPaint(p);
  const panStart = await origin();
  const b = (await canvas.boundingBox())!;
  expect(
    await canvas.evaluate((el) => {
      const { x, y } = el.getBoundingClientRect();
      return el.contains(document.elementFromPoint(x + 20, y + 20));
    }),
  ).toBe(true);
  await p.mouse.move(b.x + 20, b.y + 20);
  await p.mouse.down();
  await p.mouse.move(b.x + 60, b.y + 50, { steps: 6 });
  await p.mouse.up();
  await waitForPaint(p);
  const moved = await origin();
  expect(Math.abs(moved[0] - panStart[0] - 40)).toBeLessThan(3);
  await btn(p, "Fit graph").click();
  await btn(p, "Resume page scrolling").click();
  await btn(p, "Toggle navigation").click();
  await top.click();
  await p.setViewportSize({ width: 1366, height: 768 });
  await waitForPaint(p);
  const resize = await origin();
  await canvas.click({ position: { x: resize[0], y: resize[1] } });
  await expect(canvas).toHaveAttribute("data-selected", current!);
  await p.locator(".rank").nth(1).click();
  await expect(canvas).not.toHaveAttribute("data-selected", current!);
  await expect(ripple).toHaveAttribute("data-active", "false");
  await p.emulateMedia({ reducedMotion: "reduce" });
  await top.click();
  await waitForPaint(p);
  await expect(ripple).toHaveAttribute("data-active", "false");
  await p.locator("nav").getByRole("link", { name: "Data Sources" }).click();
  await expect(ripple).toHaveCount(0);
  expect(errors).toEqual([]);
});
test("expired session rejected and fresh sample recovers", async ({
  page: p,
  request,
}) => {
  const req = p.waitForRequest("**/graph");
  await p.goto("/#Kill%20Switch");
  const authorization = (await req).headers().authorization;
  await expect(btn(p, "Run simulation")).toBeEnabled();
  expect(
    (
      await request.delete("http://127.0.0.1:8185/api/v1/sessions/current", {
        headers: { authorization },
      })
    ).status(),
  ).toBe(204);
  await btn(p, "Run simulation").click();
  await expect(p.locator("main").getByRole("alert")).toContainText(
    "Session expired",
  );
  await btn(p, "New session").click();
  await expect(btn(p, "Run simulation")).toBeEnabled();
  await btn(p, "Run simulation").click();
  await expect(p.locator(".impact strong").first()).toHaveText("12");
});
