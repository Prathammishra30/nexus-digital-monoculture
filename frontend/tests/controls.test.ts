import { test, expect, type Page } from "@playwright/test";
import { btn, audit } from "./rehearse";

test.beforeEach(async ({ page: p }) => {
  test.setTimeout(95000);
  p.setDefaultTimeout(7000);
  await p.goto("/dashboard");
  await expect(p.locator(".canvas")).toHaveAttribute("data-count", "90");
});
const go = async (p: Page, name: string) => {
  await p.locator("nav").getByRole("link", { name, exact: true }).click();
  await expect(p).toHaveTitle(new RegExp(name));
};
async function details(p: Page) {
  const controls = await p.locator("main summary:visible").all();
  for (const el of controls) {
    await el.click();
    await expect(el.locator("..")).toHaveAttribute("open", "");
    await el.click();
  }
  console.log("Disclosures", await p.title(), controls.length);
}
test("overview, concentration, vendor and network paths", async ({
  page: p,
}) => {
  await p.getByText("Skip navigation", { exact: true }).focus();
  await p.keyboard.press("Enter");
  await expect(p.locator("main")).toBeFocused();
  await btn(p, "View all").click();
  await expect(p).toHaveTitle(/Risk Analysis/);
  await details(p);
  await p.locator("main details summary").first().click();
  await p.locator("details[open] button.item").first().click();
  await expect(p.locator(".inspector")).toBeVisible();
  await details(p);
  await p.locator(".inspector .item").first().click();
  await expect(
    p.locator("button[aria-label='Focus neighborhood']"),
  ).toBeVisible();
  await go(p, "Risk Analysis");
  await p.locator("main button.item.row").first().click();
  await expect(p).toHaveTitle(/Synapse/);
  await go(p, "Risk Analysis");
  await p.locator("main details summary").last().click();
  await btn(p, "View in Synapse").click();
  await btn(p, "NEXUS workspace overview").click();
  await p.locator(".strip").click();
  await expect(p).toHaveTitle(/Cortex/);
  await p.locator("footer a").first().click();
  await p.getByLabel("Provider type").selectOption("sub_vendor");
  await p.getByLabel("Provider type").selectOption("vendor");
  await p.getByLabel("Provider type").selectOption("all");
  for (const sort of await p.locator(".inventory th button").all()) {
    await sort.click();
    await sort.click();
  }
  await btn(p, "Load synthetic sample").click();
  await expect(
    p.locator("main").getByText(/Synthetic sample loaded/),
  ).toBeVisible();
  await go(p, "Risk Analysis");
  await btn(p, "Explore failure pairs").click();
  await expect(p).toHaveTitle(/Oracle/);
});
test("lab duration, evidence, recovery, print and playback", async ({
  page: p,
}) => {
  await p.locator("footer a").nth(1).click();
  await btn(p, "Open Kill Switch").click();
  await p
    .locator("main select")
    .first()
    .selectOption({ label: "Shared TSP C" });
  const hours = p.getByLabel("Duration (hours)");
  await hours.fill("0");
  await expect(btn(p, "Run simulation")).toBeDisabled();
  await hours.fill("24");
  await btn(p, "Run simulation").click();
  await expect(p.locator(".impact strong").first()).toHaveText("12");
  await details(p);
  await btn(p, "Open report").click();
  await expect(btn(p, "Export HTML")).toBeVisible();
  await details(p);
  await btn(p, "Print").click();
  await p.emulateMedia({ media: "print" });
  await expect(p.locator(".top")).toBeHidden();
  await expect(p.locator("body")).toHaveCSS(
    "background-color",
    "rgb(255, 255, 255)",
  );
  await p.emulateMedia({ media: "screen" });
  await go(p, "Mitigation");
  await btn(p, "Test independent backup").click();
  await btn(p, "Replay recovery").click();
  await p.getByLabel("Fixture node").selectOption({ index: 1 });
  await details(p);
  await btn(p, "Report options").click();
  await btn(p, "Backup fixture").click();
  await expect(p.getByText("After hypothetical backup")).toBeVisible();
  await btn(p, "Register outage").click();
  await expect(p.getByText(/Failure of Shared TSP C/)).toBeVisible();
  await btn(p, "Demo Mode").click();
  for (const value of ["0.5", "1.5", "1"])
    await p.getByLabel("Playback speed").selectOption(value);
  await btn(p, "Exit").click();
  await expect(p.locator(".guide")).toHaveCount(0);
});
test("investigation presets, Mirror graph and Oracle research controls", async ({
  page: p,
}) => {
  await go(p, "Aegis");
  await btn(p, "Start in Cortex").click();
  for (const name of [
    "Largest exposure",
    "Provider resilience",
    "Failure pairs",
    "RBI references",
    "Shared TSP outage",
  ]) {
    const b = btn(p, name);
    await b.click();
    await expect(b).toHaveAttribute("aria-pressed", "true");
  }
  await btn(p, "Investigate").click();
  await btn(p, "Inspect evidence").click();
  await details(p);
  await btn(p, "View investigation").click();
  await expect(p).toHaveTitle(/Cortex/);
  await go(p, "Mirror");
  await btn(p, "Run experiment").click();
  await p.getByLabel("AI component").selectOption({ index: 1 });
  await details(p);
  await go(p, "Oracle");
  await expect(p.locator(".bench").first()).toBeVisible();
  for (const b of await p.locator(".bench").all()) {
    await b.click();
    await expect(b).toHaveAttribute("aria-pressed", "true");
  }
  await p.locator(".epoch").focus();
  await p.keyboard.press("Home");
  await btn(p, "Best epoch").click();
  await details(p);
  await audit(p, "expanded research controls");
});
test("drop fictional CSV, policy links and reject a formula without replacing the graph", async ({
  page: p,
}) => {
  await go(p, "Data Sources");
  for (const link of ["Privacy (new tab)", "Terms (new tab)"]) {
    const opening = p.waitForEvent("popup");
    await p.getByText(link, { exact: true }).click();
    const tab = await opening;
    await expect(tab.locator("h1")).toBeVisible();
    await tab.close();
  }
  async function drop(vendor: string) {
    const transfer = await p.evaluateHandle((v) => {
      const dt = new DataTransfer();
      dt.items.add(
        new File(
          [
            "institution,service,vendor,vendor_category,criticality\nSYNTHETIC Demo,UPI," +
              v +
              ",switch,5",
          ],
          "synthetic.csv",
          { type: "text/csv" },
        ),
      );
      return dt;
    }, vendor);
    await p.locator(".drop").dispatchEvent("drop", { dataTransfer: transfer });
    const response = p.waitForResponse("**/register/upload");
    await btn(p, "Validate and load").click();
    return (await response).status();
  }
  expect(await drop("=1+1")).toBe(422);
  await expect(p.locator("main").getByRole("alert")).toContainText(
    "Invalid input",
  );
  await expect(p.locator(".inventory .fold")).toHaveCount(12);
  expect(await drop("SYNTHETIC Switch")).toBe(200);
  await expect(p.locator(".inventory .fold")).toHaveCount(1);
  p.once("dialog", (d) => d.dismiss());
  await btn(p, "Load synthetic sample").click();
  await expect(p.locator(".inventory .fold")).toHaveCount(1);
  p.once("dialog", (d) => d.accept());
  await btn(p, "Load synthetic sample").click();
  await expect(p.locator(".inventory .fold")).toHaveCount(12);
  p.once("dialog", (d) => d.dismiss());
  await btn(p, "End session").click();
  await expect(btn(p, "End session")).toBeVisible();
});

test("overview traces exact register links, copies version and simulates the selected service", async ({
  page: p,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const click = (name: string) => btn(p, name).click();
  for (const [button, title] of [
    ["Co-operative banks", "Active register"],
    ["SYNTHETIC", "Data origin"],
    ["5b99e390", "Dataset version"],
  ]) {
    await click(button);
    await expect(p.getByRole("dialog", { name: title })).toBeVisible();
    if (title === "Dataset version") {
      await click("Copy ID");
      await expect(p.getByRole("dialog")).toContainText("Snapshot ID copied.");
      expect(await p.evaluate(() => navigator.clipboard.readText())).toEqual(
        await p.locator(".registerInfo code").last().textContent(),
      );
    }
    await click("Close dataset details");
  }
  await click("Co-operative banks");
  await p
    .getByRole("dialog")
    .getByRole("button", { name: "Data Sources" })
    .click();
  await expect(p).toHaveTitle(/Data Sources/);
  await click("SYNTHETIC");
  await click("Backup example · complete-v2");
  await expect(p).toHaveTitle(/Mitigation/);
  await go(p, "Overview");
  await p.getByLabel("Choose bank").selectOption({ label: "Bank 02" });
  await p
    .getByLabel("Service → vendor")
    .selectOption({ label: "CBS → CBS Provider A" });
  await click("Trace dependency");
  await expect(p.locator(".pathReadout")).toHaveText(
    "Bank 02 → CBS → CBS Provider A",
  );
  await expect(p.locator(".canvas")).toHaveAttribute(
    "data-trace",
    /^edge:[^,]+,edge:[^,]+$/,
  );
  await expect(p.locator(".affectedList li")).toHaveCount(13);
  await expect(p.locator(".canvas")).toBeInViewport();
  await p.locator(".nodeCard summary").click();
  await p.locator(".nodeCard details button").first().click();
  await click("Clear selection");
  await click("Trace dependency");
  await click("Simulate failure");
  await expect(p.locator(".impact strong").first()).toHaveText("13");
});
test("overview network keyboard, search, table, reset, labels and fullscreen", async ({
  page: p,
}) => {
  const click = (name: string) => btn(p, name).click();
  const search = p.getByLabel("Search network");
  await search.fill("no such vendor");
  await expect(p.locator(".graphPanel")).toContainText("No matching");
  await click("Reset");
  const filter = p.getByLabel("Filter node type");
  for (const option of await filter.locator("option").all())
    await filter.selectOption((await option.getAttribute("value")) || "");
  await filter.selectOption("institution");
  await expect(
    p.getByLabel("Inspect network node").locator("option"),
  ).toHaveCount(26);
  await click("Reset");
  await click("View as table");
  await expect(p.locator(".netTable tbody tr")).toHaveCount(90);
  await p.locator(".netTable th button").first().click();
  await expect(p.locator(".nodeCard")).toBeVisible();
  await click("View as graph");
  await click("Reset");
  const graph = p.locator(".canvas");
  await expect(graph).toHaveAttribute("data-count", "90");
  await graph.focus();
  await graph.press("ArrowRight");
  await graph.press("+");
  await graph.press("-");
  await graph.press("Home");
  await search.fill("shared tsp");
  await p
    .getByLabel("Inspect network node")
    .selectOption({ label: "Shared TSP C" });
  await graph.press("Shift+ArrowDown");
  await click("Reset");
  await click("Fullscreen");
  await expect
    .poll(() => p.evaluate(() => !!document.fullscreenElement))
    .toBe(true);
  await click("Zoom in");
  await click("Zoom out");
  await click("Fit graph");
  await click("Fullscreen");
  await expect
    .poll(() => p.evaluate(() => !!document.fullscreenElement))
    .toBe(false);
  await expect(p.locator(".nodeLabels span").first()).toBeVisible();
  expect(
    await p
      .locator(".nodeLabels span")
      .evaluateAll((nodes) =>
        nodes
          .map((n) => n.getBoundingClientRect())
          .every((r, i, all) =>
            all.every(
              (b, j) =>
                i === j ||
                b.left >= r.right ||
                b.top >= r.bottom ||
                b.bottom <= r.top ||
                b.right <= r.left,
            ),
          ),
      ),
  ).toBe(true);
  await audit(p, "overview controls");
});

test("workspace theme follows the system until a keyboard choice is saved", async ({
  page: p,
}) => {
  const root = p.locator("html");
  const toggle = p.getByRole("switch", { name: "Dark mode" });
  await p.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await expect(root).toHaveAttribute("data-theme", "dark");
  await p.emulateMedia({ colorScheme: "light" });
  await expect(root).toHaveAttribute("data-theme", "light");
  for (const scheme of ["light", "dark"] as const) {
    await expect(root).toHaveCSS("color-scheme", scheme);
    for (const [width, height] of [
      [1440, 1000],
      [375, 812],
    ]) {
      await p.setViewportSize({ width, height });
      await expect(toggle).toBeInViewport();
      await expect(btn(p, "Open navigation")).toHaveCount(
        width === 375 ? 1 : 0,
      );
      await p.evaluate(() => document.fonts.ready.then(() => true));
      await expect
        .poll(() => p.evaluate(() => document.documentElement.scrollWidth))
        .toBe(width);
      await audit(p, scheme + " workspace at " + width);
      if (process.env.THEME_GALLERY) {
        await p.screenshot({
          path: process.env.THEME_GALLERY + "/" + scheme + "-" + width + ".png",
          animations: "disabled",
        });
      }
    }
    if (scheme === "light") {
      await toggle.focus();
      await p.keyboard.press("Shift+Tab");
      await p.keyboard.press("Tab");
      await expect(toggle).toBeFocused();
      await expect(toggle).toHaveCSS("outline-style", "solid");
      await p.keyboard.press("Enter");
      await expect(root).toHaveAttribute("data-theme", "dark");
      await p.reload();
      await expect(p.locator(".canvas")).toHaveAttribute("data-count", "90");
    }
  }
});

test("observatory design across desktop and mobile follows the same scenario", async ({
  page: p,
}) => {
  await p.emulateMedia({ reducedMotion: "reduce" });
  const dir = process.env.OBSERVATORY_GALLERY;
  const capture = async (view: string) => {
    for (const scheme of ["light", "dark"] as const) {
      await p.emulateMedia({ colorScheme: scheme });
      await expect(p.locator("html")).toHaveAttribute("data-theme", scheme);
      for (const width of [1440, 375]) {
        await p.setViewportSize({ width, height: width === 375 ? 812 : 1000 });
        await p.evaluate(async () => {
          await document.fonts.ready;
          window.scrollTo(0, 0);
        });
        await expect(p.locator(".obsLabel").first()).toBeInViewport();
        await expect
          .poll(() => p.evaluate(() => document.documentElement.scrollWidth))
          .toBe(width);
        if (dir) {
          const path = dir + "/" + view + "-" + scheme + "-" + width;
          await p.waitForTimeout(350);
          await p.screenshot({ path: path + ".png", animations: "disabled" });
          await p.screenshot({
            path: path + "-full.png",
            fullPage: true,
            animations: "disabled",
          });
        }
        if (process.env.AXE) await audit(p, view + " " + scheme + " " + width);
      }
    }
    await p.setViewportSize({ width: 1440, height: 1000 });
  };
  await capture("overview");
  await btn(p, "Explore graph").click();
  await p
    .getByLabel("Select graph node")
    .selectOption({ label: "Shared TSP C" });
  await expect(p.locator(".nodeLabels span").first()).toBeVisible();
  await capture("synapse");
  await btn(p, "Simulate selection").click();
  await btn(p, "Run simulation").click();
  await expect(p.locator(".impact strong")).toHaveText([
    "12",
    "12",
    "12",
    "60",
    "38",
  ]);
  await capture("kill-switch");
  await btn(p, "Compare mitigation").click();
  await capture("mitigation-setup");
  await btn(p, "Test independent backup").click();
  await expect(p.locator(".compare .canvas")).toHaveCount(2);
  await expect(p.locator(".impactChange b")).toHaveText(/5.*0/);
  await capture("mitigation");
});
