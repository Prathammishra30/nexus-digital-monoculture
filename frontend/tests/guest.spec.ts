import { expect, test } from "@playwright/test";
import { btn } from "./rehearse";

test("guest tour reaches reports without requesting protected AI routes", async ({
  page,
}) => {
  const privateCalls: string[] = [];
  page.on("request", (r) => {
    const path = new URL(r.url()).pathname;
    if (/\/api\/v1\/(intelligence|mirror|oracle)\//.test(path))
      privateCalls.push(path);
  });
  // The standard browser suite runs against LOCAL_DEMO. Use the guest
  // capability response there, leaving the graph and simulations live.
  if (process.env.EXECUTION_MODE !== "PUBLIC_DEMO") {
    await page.route("**/system/capabilities", async (route) => {
      const response = await route.fetch();
      await route.fulfill({
        response,
        json: {
          ...(await response.json()),
          mode: "PUBLIC_DEMO",
          uploads: false,
        },
      });
    });
  }
  await page.goto("/dashboard");
  await expect(page.locator(".canvas")).toHaveAttribute("data-count", "90");
  await btn(page, "Demo Mode").click();
  for (const view of [
    "Synapse",
    "Kill Switch",
    "Kill Switch",
    "Mitigation",
    "Reports",
  ]) {
    await btn(page, "Next").click();
    await expect(page.locator(".shell")).toHaveAttribute("data-view", view);
  }
  await expect(btn(page, "Export HTML")).toBeVisible();
  await btn(page, "Finish").click();
  await page
    .locator("nav")
    .getByRole("link", { name: "Mirror", exact: true })
    .click();
  await expect(
    page.getByText(/This view requires an authorized workspace/),
  ).toBeVisible();
  await btn(page, "Open Kill Switch").click();
  await expect(page.locator(".shell")).toHaveAttribute(
    "data-view",
    "Kill Switch",
  );
  expect(privateCalls).toEqual([]);
});
