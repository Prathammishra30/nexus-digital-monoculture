import { test, expect, type Page } from "@playwright/test";
import { btn, audit } from "./rehearse";

test.beforeEach(async ({ page: p }) => {
  test.setTimeout(95000);
  p.setDefaultTimeout(7000);
  await p.goto("/");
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
  await btn(p, "NEXUS home").click();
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
  await expect(p.locator("main").getByText(/Synthetic sample loaded/)).toBeVisible();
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
  await expect(p.locator("main").getByRole("alert")).toContainText("Invalid input");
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
