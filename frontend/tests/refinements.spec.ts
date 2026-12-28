import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 375, height: 812 }, reducedMotion: "reduce" });

test("bank entry, local manifest dialog and compact network controls", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Review package.json" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  expect((await dialog.boundingBox())!.height).toBeLessThan(812);
  await page.keyboard.press("Escape");
  await page.getByRole("link", { name: "Try the bank demo" }).click();
  await expect(page.locator(".exposure")).toContainText("Shared TSP C");
  await page.getByRole("button", { name: "Trace dependency" }).click();
  await expect(page.locator(".tracePath")).toContainText(
    "Bank 01 → UPI → Shared TSP C",
  );
  await page.getByRole("button", { name: "View as table" }).click();
  await expect(
    page.locator('.netTable [data-current="true"]'),
  ).toBeInViewport();
  await page.getByRole("button", { name: "Explore graph" }).click();
  await expect(page.locator(".canvas")).toHaveAttribute("data-count", "90");
  await expect(page.locator("#node-options")).toBeHidden();
  await page.getByRole("button", { name: "Filters", exact: true }).click();
  await page.getByLabel("Node type", { exact: true }).selectOption("vendor");
  await page
    .getByLabel("Select graph node")
    .selectOption({ label: "Shared TSP C" });
  await expect(page.locator("#node-options")).toBeHidden();
  await expect(page.locator(".inspector")).toContainText("Shared TSP C");
});

test("register preview pages remain scoped to the selected bank", async ({
  page,
}) => {
  await page.goto("/dashboard#Data%20Sources");
  const rows = page.locator(".previewRows .row");
  await expect(rows).toHaveCount(6);
  await expect(rows.first()).toContainText("Bank 01");
  await page.locator(".previewControls").getByText("Next").click();
  await expect(rows.first()).not.toContainText("Bank 01");
  await page.getByLabel("Filter by bank").selectOption({ label: "Bank 01" });
  await expect(rows).toHaveCount(2);
  for (const row of await rows.all())
    await expect(row).toContainText("Bank 01");
  await expect(page.locator(".previewControls button:enabled")).toHaveCount(0);
  await page.getByLabel("Filter by bank").selectOption("");
  await expect(rows.first()).toContainText("Bank 01");
});

test("recorded questions can be edited and evidence filtered by claim", async ({
  page,
}) => {
  await page.goto("/dashboard#Cortex");
  await page.getByRole("button", { name: "Shared TSP outage" }).click();
  await page.getByRole("button", { name: "Investigate", exact: true }).click();
  await page.getByRole("button", { name: "Edit question" }).click();
  await expect(page.getByLabel("Investigation question")).toBeFocused();
  await page.getByRole("button", { name: "Inspect evidence" }).click();
  const registry = page.locator("#evidence-registry");
  await expect(registry.locator("details")).toHaveCount(5);
  await registry.getByRole("button", { name: /Show all/ }).click();
  expect(await registry.locator("details").count()).toBeGreaterThan(5);
  await page.getByLabel("Filter by claim").selectOption({ index: 1 });
  await expect(registry.locator("details").first()).toBeVisible();
  await registry.locator("summary").first().click();
  await expect(registry.locator("details[open] code")).toContainText(
    "evidence:",
  );
});
