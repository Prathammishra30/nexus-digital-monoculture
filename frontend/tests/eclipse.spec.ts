import { expect, test, type Page } from "@playwright/test";
import { waitForPaint } from "./rehearse";

const toggle = (p: Page) => p.getByRole("switch", { name: "Dark mode" });
async function settled(p: Page, theme: "dark" | "light") {
  await expect(p.locator("html")).toHaveAttribute("data-theme", theme);
  await expect(toggle(p)).toHaveAttribute(
    "aria-checked",
    String(theme === "dark"),
  );
  await expect(toggle(p)).not.toHaveAttribute("data-moving", "true");
}

test("follows system until saved, persists and syncs keyboard selections across tabs", async ({
  page,
  context,
}) => {
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await page.goto("/welcome");
  await settled(page, "light");
  await waitForPaint(page);
  await page.emulateMedia({ colorScheme: "dark" });
  await settled(page, "dark");
  const other = await context.newPage();
  await other.goto("/login");
  await page.bringToFront();
  await toggle(page).press("Space");
  await settled(page, "light");
  await settled(other, "light");
  expect(await page.evaluate(() => localStorage.getItem("nexus.theme"))).toBe(
    "light",
  );
  await page.reload();
  await settled(page, "light");
  await toggle(page).press("Enter");
  await settled(page, "dark");
  await settled(other, "dark");
  expect(await page.locator("html").getAttribute("data-eclipse")).toBeNull();
});

test("a suspended animation frame cannot strand the requested theme", async ({
  page,
}) => {
  await page.emulateMedia({
    colorScheme: "light",
    reducedMotion: "no-preference",
  });
  await page.goto("/login");
  await settled(page, "light");
  await toggle(page).evaluate((button: HTMLButtonElement) => {
    const original = window.requestAnimationFrame;
    try {
      window.requestAnimationFrame = () => 0;
      button.click();
    } finally {
      window.requestAnimationFrame = original;
    }
  });
  await settled(page, "dark");
});

test("compact switch stays at least 44px even while pressed", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 760 });
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.goto("/welcome");
  const control = toggle(page);
  await control.hover();
  await page.mouse.down();
  const box = (await control.boundingBox())!;
  expect(box.width).toBeGreaterThanOrEqual(44);
  expect(box.height).toBeGreaterThanOrEqual(44);
  await page.mouse.up();
});

test("cinematic eclipse holds at totality and reverses from the current position", async ({
  page,
}) => {
  // Exercise the no-snapshot path with virtual time. Only advance the browser clock,
  // never set the switch's internal progress or the application's theme.
  await page.addInitScript(() =>
    Object.defineProperty(document, "startViewTransition", {
      value: undefined,
    }),
  );
  await page.emulateMedia({
    colorScheme: "light",
    reducedMotion: "no-preference",
  });
  await page.clock.install({ time: new Date("2026-01-01T10:00:00Z") });
  await page.goto("/welcome?eclipse=cinematic");
  await page.clock.pauseAt(new Date("2026-01-01T10:01:00Z"));
  const activate = () =>
    toggle(page).evaluate((el: HTMLButtonElement) => el.click());
  const travel = () =>
    toggle(page).evaluate((el) =>
      Number(el.style.getPropertyValue("--travel")),
    );
  await activate();
  await page.clock.runFor(1600);
  expect(await travel()).toBe(0.5);
  await expect(page.locator(".umbra")).toHaveCSS("opacity", "1");
  await expect(page.locator(".corona")).toHaveCount(2);
  await expect(page.locator(".corona").first()).toHaveCSS("opacity", "1");
  await expect(page.locator(".corona").last()).toHaveCSS("opacity", "1");
  await page.clock.runFor(640);
  const previous = await travel();
  expect(previous).toBeGreaterThan(0.5);
  await activate();
  expect(await travel()).toBe(previous);
  await page.clock.runFor(160);
  expect(await travel()).toBeLessThan(previous);
  expect(await travel()).toBeGreaterThan(0.5);
  await page.clock.runFor(2200);
  await settled(page, "light");
});

test("rapid toggles leave selected bank, service, graph and scroll intact without refetching", async ({
  page,
}) => {
  await page.emulateMedia({
    colorScheme: "light",
    reducedMotion: "no-preference",
  });
  await page.goto("/dashboard");
  const bank = page.getByLabel("Choose bank");
  const service = page.getByLabel("Service → vendor");
  await bank.selectOption({ label: "Bank 02" });
  await service.selectOption({ label: "UPI → Shared TSP C" });
  await expect(page.locator(".exposure strong")).toHaveText("12");
  const canvas = await page.locator(".canvas canvas").first().elementHandle();
  const state = async () => [
    await bank.inputValue(),
    await service.inputValue(),
    await page.evaluate(() => scrollY),
  ];
  await page.evaluate(() => window.scrollTo({ top: 170, behavior: "instant" }));
  await waitForPaint(page);
  const before = await state();
  const requests: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/api/v1/")) requests.push(r.method());
  });
  // Locator.click scrolls a sticky header back to its document position
  // before dispatching pointerdown. Use the actual visible client coordinates.
  const clickVisibleSwitch = async () => {
    // A finished transition can still have a compositor snapshot for one
    // frame. Check the hit target after paint, before sending a real press.
    await waitForPaint(page);
    await expect
      .poll(() =>
        toggle(page).evaluate((button) => {
          const box = button.getBoundingClientRect();
          return (
            document.elementFromPoint(
              box.x + box.width / 2,
              box.y + box.height / 2,
            ) === button
          );
        }),
      )
      .toBe(true);
    const box = (await toggle(page).boundingBox())!;
    await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2, {
      delay: 65,
    });
  };
  await clickVisibleSwitch();
  expect(await page.evaluate(() => localStorage.getItem("nexus.theme"))).toBe(
    "dark",
  );
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await toggle(page).evaluate((el: HTMLButtonElement) => {
    el.click();
    el.click();
    el.click();
    el.click();
  });
  await settled(page, "dark");
  await clickVisibleSwitch();
  expect(await page.evaluate(() => localStorage.getItem("nexus.theme"))).toBe(
    "light",
  );
  await settled(page, "light");
  expect(await state()).toEqual(before);
  expect(await canvas!.evaluate((el) => el.isConnected)).toBe(true);
  expect(requests).toEqual([]);
});
