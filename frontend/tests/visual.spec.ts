import { test, expect } from "@playwright/test";
import { waitForPaint, btn } from "./rehearse";
const folder = process.env.VISUAL;
if (folder)
  test("synthetic route gallery and reflow audit", async ({ page: p }) => {
    test.setTimeout(240000);
    await p.emulateMedia({ reducedMotion: "reduce" });
    const views = [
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
    const capture = async (name: string, width: number) => {
      await waitForPaint(p);
      await p.screenshot({
        path: "../.nexus/" + folder + "/" + width + "/" + name + ".jpg",
        quality: 82,
        animations: "disabled",
        fullPage: true,
      });
    };
    let release!: () => void;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    await p.route(
      "**/sessions?*",
      async (route) => {
        await gate;
        await route.continue();
      },
      { times: 1 },
    );
    await p.goto("/dashboard");
    await expect(p.locator(".progress")).toBeVisible();
    await capture("loading", 1920);
    release();
    await expect(p.locator(".canvas")).toBeVisible();
    for (const view of [
      ...views,
      "privacy-policy",
      "terms-and-conditions",
      "cookie-policy",
      "refund-policy",
      "missing",
    ]) {
      await p.setViewportSize({ width: 1920, height: 1080 });
      if (views.includes(view)) {
        await p
          .locator("nav")
          .getByRole("link", { name: view, exact: true })
          .click();
        await expect(p).toHaveTitle(new RegExp(view));
        if (["Synapse", "Mirror", "Overview", "Kill Switch"].includes(view))
          await expect(p.locator(".canvas").first()).toBeVisible();
      } else await p.goto("/" + view);
      await p.evaluate(() => document.fonts.ready);
      for (const width of [
        1920, 1366, 820, 390, 320, 360, 375, 412, 430, 768, 1024, 1280, 1440,
        1536, 2560,
      ]) {
        await p.setViewportSize({
          width,
          height: width === 1366 ? 768 : width === 390 ? 844 : 1080,
        });
        if ([1920, 1366, 820, 390].includes(width)) await capture(view, width);
        else await waitForPaint(p);
        expect
          .soft(
            await p.evaluate(
              () => document.documentElement.scrollWidth - innerWidth,
            ),
            view + " " + width,
          )
          .toBeLessThanOrEqual(0);
        expect
          .soft(await p.locator("button.primary:visible").count())
          .toBeLessThanOrEqual(1);
        const sizes = await p.evaluate(() => [
          ...new Set(
            Array.from(document.querySelectorAll("body *"))
              .filter(
                (el) =>
                  el.getClientRects().length &&
                  Array.from(el.childNodes).some(
                    (c) => c.nodeType === 3 && c.textContent?.trim(),
                  ),
              )
              .map((el) => getComputedStyle(el).fontSize),
          ),
        ]);
        expect.soft(sizes.length, view + " " + width).toBeLessThanOrEqual(3);
        expect
          .soft(
            sizes.map(parseFloat).every((v) => v >= 16),
            view + " " + width,
          )
          .toBe(true);
        const issues = await p.evaluate(() => {
          const failures: string[] = [];
          const token = getComputedStyle(document.documentElement);
          for (const step of [
            4, 8, 12, 16, 20, 24, 28, 32, 40, 48, 56, 64, 80, 96,
          ])
            if (token.getPropertyValue("--s" + step).trim() !== step + "px")
              failures.push("spacing");
          for (const el of document.querySelectorAll(
            "h1,h2,h3,button,title,section",
          )) {
            if (!el.getClientRects().length) continue;
            const style = getComputedStyle(el);
            if (
              el.matches("h1,h2,h3,button") &&
              /\p{Extended_Pictographic}/u.test(el.textContent || "")
            )
              failures.push("emoji");
            if (el.matches("h1,h2,h3") && style.backgroundImage !== "none")
              failures.push("heading gradient");
            if (el.matches("section") && style.boxShadow !== "none")
              failures.push("card glow");
            if (
              el.matches("section,button") &&
              style.borderTopLeftRadius !== "0px" &&
              style.borderTopLeftRadius !== "10px"
            )
              failures.push("radius " + style.borderTopLeftRadius);
          }
          return failures;
        });
        expect.soft(issues, view + " " + width).toEqual([]);
        expect
          .soft(await p.locator(".context>.tag:visible").count())
          .toBeLessThanOrEqual(1);
        console.log(view, width, sizes.join(","));
      }
      if (view === "Overview") {
        await p.setViewportSize({ width: 390, height: 844 });
        await btn(p, "Open navigation").click({ timeout: 5000 });
        await capture("navigation", 390);
        await p.keyboard.press("Escape");
      }
    }
    await p.route("**/sessions?*", (r) => r.abort());
    await p.goto("/dashboard");
    await expect(p.locator("main [role=alert]")).toBeVisible();
    await capture("failure", 390);
  });
