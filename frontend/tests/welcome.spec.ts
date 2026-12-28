import { expect, test } from "@playwright/test";
import { audit, waitForPaint } from "./rehearse";

// Refresh the two illustrative crops only on an explicit local capture.
if (process.env.CAPTURE_WELCOME === "1") {
  for (const scheme of ["light", "dark"] as const) {
    test("capture synthetic workspace " + scheme, async ({ page }) => {
      await page.emulateMedia({ colorScheme: scheme, reducedMotion: "reduce" });
      await page.setViewportSize({ width: 1536, height: 1080 });
      await page.goto("/dashboard");
      await expect(page.locator(".canvas")).toHaveAttribute("data-count", "90");
      await expect(page.locator(".nodeLabels span").first()).toBeVisible();
      await page.evaluate(() => document.fonts.ready.then(() => true));
      await waitForPaint(page);
      await page
        .locator("#overview-network")
        .screenshot({ path: "public/welcome/network-" + scheme + ".png" });
      await page
        .getByRole("link", { name: "Risk Analysis", exact: true })
        .click();
      const section = page.locator(".split section").first();
      await expect(section.locator(".riskLeader")).toBeVisible();
      const box = await section.boundingBox();
      if (!box) throw Error("No concentration panel");
      const end = await section.locator("h3").first().boundingBox();
      if (!end) throw Error("No allocation table");
      await page.screenshot({
        path: "public/welcome/hhi-" + scheme + ".png",
        clip: { ...box, height: end.y - box.y - 4 },
      });
    });
  }
}

for (const mode of ["light", "dark"] as const) {
  test("welcome page layout and accessibility in " + mode, async ({ page }) => {
    test.setTimeout(90000);
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.emulateMedia({ colorScheme: mode, reducedMotion: "reduce" });
    await page.goto("/");
    await page.evaluate(() => document.fonts.ready.then(() => true));
    for (const width of [1440, 375, 320, 768, 821, 1024, 1280]) {
      await page.setViewportSize({ width, height: width === 375 ? 812 : 960 });
      await waitForPaint(page);
      const overflow = await page.evaluate(() =>
        Array.from(
          document.querySelectorAll(
            "main a,summary,button,header a,h1,h2,footer a",
          ),
        )
          .filter((el) => {
            const r = el.getBoundingClientRect();
            return (
              r.left < -1 ||
              r.right > innerWidth + 1 ||
              // Pipeline connectors intentionally bridge adjacent buttons.
              // Measure the label and icon, including any clipped flex content.
              [...el.childNodes].some((child) => {
                if (child instanceof Element && child.matches("i[aria-hidden]"))
                  return false;
                const range = document.createRange();
                range.selectNode(child);
                return [...range.getClientRects()].some(
                  (box) =>
                    box.width > 0 &&
                    (box.left < r.left - 2 || box.right > r.right + 2),
                );
              })
            );
          })
          .map((el) => el.textContent),
      );
      expect.soft(overflow, String(width)).toEqual([]);
      const nav = page.locator("header");
      const bounds = await nav.boundingBox();
      for (const box of await nav.locator(":scope > :visible").all()) {
        const rect = await box.boundingBox();
        expect
          .soft(rect!.y + rect!.height, "nav at " + width)
          .toBeLessThanOrEqual(bounds!.height + 1);
      }
      if (width !== 1440 && width !== 375) continue;
      await page.evaluate(async () => {
        await Promise.all(
          [...document.images].map((img) => {
            img.loading = "eager";
            return img.decode();
          }),
        );
      });
      const dir = process.env.WELCOME_GALLERY;
      if (dir) {
        await page.screenshot({
          path: dir + "/" + mode + "-" + width + ".png",
          animations: "disabled",
        });
        await page.screenshot({
          path: dir + "/" + mode + "-" + width + "-full.png",
          fullPage: true,
          animations: "disabled",
        });
      }
      await audit(page, mode + " welcome " + width);
      if (dir) {
        await page.locator("#pipeline button").nth(5).click();
        await page
          .locator("#pipeline")
          .screenshot({
            path: dir + "/" + mode + "-" + width + "-pipeline.png",
          });
        await page
          .locator("#faq")
          .screenshot({ path: dir + "/" + mode + "-" + width + "-faq.png" });
        await page.locator("#pipeline button").first().click();
        await page.evaluate(() => window.scrollTo(0, 0));
      }
    }
    expect(errors).toEqual([]);
  });
}
test("welcome keyboard navigation, pipeline, FAQ, and local manifest", async ({
  page: p,
}) => {
  await p.setViewportSize({ width: 375, height: 812 });
  await p.goto("/");
  await p.getByRole("button", { name: "Open menu" }).click();
  await p.keyboard.press("Escape");
  await expect(p.getByRole("button", { name: "Open menu" })).toBeFocused();
  await p.getByRole("button", { name: "Open menu" }).click();
  await p.getByRole("navigation").getByText("How it works").click();
  await expect(p).toHaveURL(/#pipeline$/);
  const steps = p.locator("#pipeline button");
  await expect(steps).toHaveCount(8);
  for (const step of await steps.all()) {
    await step.focus();
    await p.keyboard.press("Enter");
    await expect(step).toHaveAttribute("aria-pressed", "true");
    await expect(p.locator("#description")).toContainText(
      (await step.innerText()).trim(),
    );
  }
  for (const question of await p.locator("details summary").all()) {
    await question.click();
    await expect(question.locator("..")).toHaveAttribute("open", "");
    await question.click();
  }
  await p.getByRole("button", { name: "Review package.json" }).click();
  const file = p.getByLabel("Local package.json");
  for (const [text, expected] of [
    ["{}", "Could not read"],
    ['{"dependencies":{"example":"1"}}', "1 direct dependencies"],
  ]) {
    await file.setInputFiles({
      name: "package.json",
      mimeType: "application/json",
      buffer: Buffer.from(text),
    });
    await expect(p.getByRole("status")).toContainText(expected);
  }
  await p.keyboard.press("Escape");
  await expect(p.getByRole("dialog")).toHaveCount(0);
  await p.getByRole("link", { name: "Nexus AI" }).click();
  await expect(p.locator(".aiDesk")).toBeVisible();
});

test("welcome links, theme, and pointer preview", async ({ page }) => {
  await page.goto("/welcome");
  const before = await page.locator("html").getAttribute("data-theme");
  await page
    .getByRole("button", { name: "Switch light or dark theme" })
    .click();
  await expect(page.locator("html")).not.toHaveAttribute("data-theme", before!);
  await page.locator("header nav").getByText("How it works").click();
  await page.locator("#pipeline button").nth(4).hover();
  await expect(page.locator("#pipeline [data-lit=true]")).toHaveCount(5);
  await expect(page.locator("#pipeline button").first()).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  for (const [index, view] of [
    "Synapse",
    "Kill Switch",
    "Mitigation",
    "Reports",
  ].entries()) {
    await page.locator("#uses a").nth(index).click();
    await expect(page.locator("nav a[aria-current=page]")).toHaveText(view);
    await page.goBack();
  }
  await page
    .locator("header")
    .getByRole("link", { name: "Open dashboard" })
    .click();
  await expect(page.locator(".canvas")).toHaveAttribute("data-count", "90");
});

test("home introduces NEXUS before starting a dashboard session", async ({
  page,
}) => {
  const apiRequests: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/v1/")) apiRequests.push(request.url());
  });
  await page.goto("/");
  await expect(page.locator("h1")).toContainText("Find the weak point");
  await expect(page.locator(".canvas")).toHaveCount(0);
  expect(apiRequests).toEqual([]);
  await page
    .locator("header")
    .getByRole("link", { name: "Open dashboard" })
    .click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.locator(".canvas")).toHaveAttribute("data-count", "90");
  await page.goBack();
  await expect(page.locator("h1")).toContainText("Find the weak point");
});

for (const width of [1440, 375]) {
  test("return to the landing page from the workspace at " + width, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 812 });
    await page.goto("/dashboard#Reports");
    await expect(page).toHaveTitle(/Reports/);
    if (width === 375)
      await page.getByRole("button", { name: "Open navigation" }).click();
    const home = page.getByRole("link", { name: "Back to home" });
    await expect(home).toBeVisible();
    await home.focus();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(new URL("/", page.url()).href);
    await expect(page.locator("h1")).toContainText("Find the weak point");
  });
}
