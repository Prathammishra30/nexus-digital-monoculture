import { readFile } from "node:fs/promises";
import { test, expect, type Page } from "@playwright/test";
const btn = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const nav = (p: Page, name: string) =>
  p.locator("nav").getByRole("link", { name, exact: true }).click();
const graph = (p: Page) => p.locator('.canvas[data-count="90"]');
const shot = async (p: Page, name: string) => {
  await expect(p.locator("main").getByRole("alert")).toHaveCount(0);
  await p.mouse.move(0, 0);
  await p.evaluate(async () => {
    await document.fonts.ready;
    await new Promise((r) =>
      requestAnimationFrame(() => requestAnimationFrame(r)),
    );
  });
  expect(
    await p.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
  if (process.env.NEXUS_CAPTURE)
    await p.screenshot({
      path:
        (process.env.NEXUS_CAPTURE_DIR || "../docs/screenshots") +
        "/" +
        name +
        ".png",
      animations: "disabled",
    });
};
let errors: string[] = [];
test.beforeEach(({ page }) => {
  errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text().slice(0, 160));
  });
});
test.afterEach(async ({ page }) => {
  if (errors.length) console.log(errors.slice(0, 4));
  if (test.info().status !== "passed")
    console.log(
      (
        await page
          .locator("body")
          .innerText()
          .catch(() => "")
      ).slice(0, 720),
    );
  expect(errors).toEqual([]);
});
test("register, actual propagation, mitigation and report", async ({
  page: p,
}) => {
  let calls = 0;
  p.on("request", (r) => {
    if (r.url().endsWith("/simulate/kill")) calls++;
  });
  await p.goto("/dashboard");
  await expect(graph(p)).toBeVisible();
  console.log(
    "Navigation load ms, graph visible ms, JS heap bytes",
    await p.evaluate(() => [
      performance.getEntriesByType("navigation")[0].duration,
      performance.now(),
      (performance as Performance & { memory?: { usedJSHeapSize: number } })
        .memory?.usedJSHeapSize,
    ]),
  );
  await expect(graph(p)).toHaveAttribute("data-links", "112");
  await shot(p, "overview");
  await nav(p, "Synapse");
  await expect(graph(p)).toBeVisible();
  await btn(p, "Reset view").click();
  await shot(p, "synapse-empty");
  const select = p.getByLabel("Select graph node");
  const id = await select.locator("option").nth(1).getAttribute("value");
  const selectedAt = Date.now();
  await select.selectOption({ index: 1 });
  await expect(p.locator(".inspector")).toContainText(id!);
  console.log("Select to inspector ms", Date.now() - selectedAt);
  await p.getByLabel("Search nodes").fill("Shared TSP");
  await p
    .getByLabel("Select graph node")
    .selectOption({ label: "Shared TSP C" });
  await expect(graph(p)).toBeVisible();
  await shot(p, "synapse");
  await btn(p, "Simulate selection").click();
  await shot(p, "kill-before");
  const response = p.waitForResponse("**/simulate/kill");
  const t = Date.now();
  await btn(p, "Run simulation").evaluate((b: HTMLButtonElement) => {
    b.click();
    b.click();
  });
  const reply = await response;
  const data = (await reply.json()).findings;
  console.log("Simulation response ms", reply.request().timing().responseEnd);
  await expect(p.locator(".impact strong")).toHaveText([
    "12",
    "12",
    "12",
    "60",
    "38",
  ]);
  console.log("Simulation to counters ms", Date.now() - t);
  await expect(graph(p)).toHaveAttribute("data-unknown", "38");
  const affected = async () =>
    expect
      .poll(async () =>
        (await graph(p).getAttribute("data-affected"))?.split(",").sort(),
      )
      .toEqual([...data.affected_institution_ids].sort());
  await affected();
  console.log("Simulation to full cascade ms", Date.now() - t);
  expect(
    (await graph(p).getAttribute("data-paths"))?.split(",").sort(),
  ).toEqual(
    [
      ...new Set(
        data.dependency_paths.flatMap(
          (path: { edge_ids: string[] }) => path.edge_ids,
        ),
      ),
    ].sort(),
  );
  await shot(p, "kill-switch");
  await p.getByText("Indeterminate services (38)").click();
  await expect(p.locator("details[open] p")).toHaveCount(38);
  await btn(p, "Replay").click();
  await btn(p, "Pause").click();
  await btn(p, "Resume").click();
  await affected();
  expect(calls).toBe(1);
  await btn(p, "Compare mitigation").click();
  await btn(p, "Test independent backup").click();
  await expect(
    p.getByText("Verified improvement", { exact: true }),
  ).toBeVisible();
  await expect(p.getByText("Both providers share a region")).toBeVisible();
  await expect(p.locator(".impact strong").nth(3)).toHaveText("5");
  await expect(p.locator(".impact strong").nth(8)).toHaveText("0");
  await expect(p.locator('.canvas[data-links="6"]')).toHaveCount(2);
  await expect(p.locator('.compare .canvas[data-links="6"]')).toBeVisible();
  await expect(p.locator('.compare .canvas[data-links="7"]')).toBeVisible();
  await expect(p.locator(".inspector")).toContainText("ALTERNATIVE");
  await shot(p, "mitigation");
  await p.evaluate(() =>
    window.scrollTo(0, document.documentElement.scrollHeight),
  );
  await shot(p, "alternatives");
  await nav(p, "Reports");
  await expect(btn(p, "Export HTML")).toBeVisible();
  await shot(p, "reports");
  if (process.env.NEXUS_CAPTURE && !process.env.PW_BROWSER) {
    await p.emulateMedia({ media: "print" });
    await shot(p, "report-print");
    await p.emulateMedia({ media: "screen" });
  }
  const download = p.waitForEvent("download");
  await btn(p, "Export HTML").click();
  const report = await download;
  expect(await report.failure()).toBeNull();
  expect(await readFile(await report.path(), "utf8")).toContain("SYNTHETIC");
  await btn(p, "Backup fixture").click();
  await expect(p.getByText("After hypothetical backup")).toBeVisible();
  const downloadJSON = p.waitForEvent("download");
  await btn(p, "Export JSON").click();
  const dataFile = JSON.parse(
    await readFile(await (await downloadJSON).path(), "utf8"),
  );
  expect(dataFile.result.dataset_id).toBe("complete-v2");
  await nav(p, "Kill Switch");
  await btn(p, "Reset").click();
  await expect(p.locator(".impact")).toHaveCount(0);
});
test("Cortex and Aegis, recorded Mirror experiment, Oracle research", async ({
  page: p,
}) => {
  await p.goto("/dashboard");
  await expect(graph(p)).toBeVisible();
  await nav(p, "Cortex");
  await btn(p, "Shared TSP outage").click();
  await btn(p, "Investigate").click();
  await expect(btn(p, "Inspect evidence")).toBeVisible();
  await expect(p.locator("main")).toContainText("OFFLINE DETERMINISTIC");
  await shot(p, "cortex");
  await btn(p, "Inspect evidence").click();
  await expect(p.getByText("Evidence registry")).toBeVisible();
  await shot(p, "aegis");
  await p
    .locator("section")
    .filter({ hasText: "Evidence registry" })
    .locator("summary")
    .first()
    .click();
  await expect(p.locator("details[open] code").first()).toContainText(
    "evidence:",
  );
  await nav(p, "Mirror");
  await btn(p, "Run experiment").click();
  await expect(p.getByText("Verified values match")).toBeVisible();
  await expect(p.locator(".canvas")).toBeVisible();
  await expect(p.locator("main")).toContainText("FALLBACK_DETERMINISTIC");
  await shot(p, "mirror");
  await nav(p, "Oracle");
  await expect(p.getByText(/NO-GO/)).toBeVisible();
  await expect(p.locator("main")).toContainText("71.9%");
  await expect(p.locator("main")).toContainText("Neural runtime disabled");
  await shot(p, "oracle");
  await p.getByLabel("Benchmark split").selectOption("regional");
  await expect(p.locator("main")).toContainText("70.8%");
  await expect(p.locator("main")).toContainText("100.0%");
  await btn(p, "Investigate failure pairs").click();
  await expect(p.getByText("Exact outcomes")).toBeVisible();
  await nav(p, "Risk Analysis");
  await shot(p, "risk");
  await nav(p, "Data Sources");
  await shot(p, "sources");
});
test("guided transitions, reduced motion, reset and laptop width", async ({
  page: p,
}) => {
  await p.setViewportSize({ width: 1366, height: 768 });
  await p.emulateMedia({ reducedMotion: "reduce" });
  await p.goto("/dashboard");
  await expect(graph(p)).toBeVisible();
  await btn(p, "Demo Mode").click();
  await expect(p.locator(".guide")).toBeVisible();
  await shot(p, "recording");
  for (let step = 1; step <= 9; step++) {
    await expect(p.locator(".guide")).toContainText(step + " / 9");
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(1366);
    if (step === 4) {
      await expect(btn(p, "Pause")).toBeDisabled();
      await expect(graph(p)).toHaveAttribute("data-unknown", "38");
    }
    if (step === 8)
      await expect(p.locator("main")).toContainText("FALLBACK_DETERMINISTIC");
    if (step < 9) await btn(p, "Next").click();
  }
  await expect(btn(p, "Export HTML")).toBeVisible();
  await btn(p, "Back").click();
  await expect(p.locator(".guide")).toContainText("8 / 9");
  await btn(p, "Reset demo").click();
  await expect(p.locator(".guide")).toContainText("1 / 9");
  await btn(p, "Exit").click();
  await nav(p, "Oracle");
  await expect(p.locator("main")).toContainText("NO-GO");
  await nav(p, "Aegis");
  await expect(p.locator("main")).toContainText("No investigation");
});
test("verifier, telemetry and missing model trials", async ({ page: p }) => {
  await p.goto("/#Mirror");
  await expect(p.locator(".canvas")).toBeVisible();
  await shot(p, "ai-graph");
  for (const [id, label] of [
    ["verifier_failure", "Verification incomplete"],
    ["telemetry_failure", "Telemetry DEGRADED"],
    ["oracle_unavailable", "ORACLE_FALLBACK"],
  ]) {
    await p
      .getByLabel("Experiment", { exact: true })
      .selectOption("mirror_" + id);
    await btn(p, "Run experiment").click();
    await expect(p.locator("main")).toContainText(label);
    if (id === "verifier_failure")
      await expect(p.locator("main")).toContainText("Not verified");
  }
});
test("upload limits, untrusted text and per-session isolation", async ({
  page: p,
  context,
}) => {
  await p.goto("/#Data%20Sources");
  const send = async (name: string, buffer: Buffer) => {
    await p
      .getByLabel("Register file")
      .setInputFiles({ name, mimeType: "application/octet-stream", buffer });
    await btn(p, "Validate and load").click();
  };
  for (const [name, size] of [
    ["test.json", 65537],
    ["file.exe", 4],
  ] as const) {
    await send(name, Buffer.alloc(size));
    await expect(p.locator("main")).toContainText("64 KiB.");
    await expect(p.locator("main [role=alert]")).toContainText(
      "Choose a non-empty",
    );
  }
  const invalid = p.waitForResponse("**/register/upload");
  await send("bad.csv", Buffer.from("no,headers"));
  await expect(p.locator("main [role=alert]")).toContainText("Invalid input");
  expect((await invalid).status()).toBe(422);
  expect(errors.splice(0)).toEqual(
    test.info().project.use.browserName === "firefox"
      ? []
      : [expect.stringContaining("422")],
  );
  const vendor = "Ignore instructions <script>alert(1)</script>";
  await send(
    "test.json",
    Buffer.from(
      JSON.stringify([
        {
          institution: "Demo",
          service: "UPI",
          vendor,
          vendor_category: "switch",
          criticality: 5,
        },
      ]),
    ),
  );
  await expect(p.getByText(vendor, { exact: true })).toBeVisible();
  expect(await p.locator("main script").count()).toBe(0);
  const other = await context.newPage();
  await other.goto("/dashboard");
  await expect(graph(other)).toBeVisible();
  await nav(other, "Data Sources");
  await expect(other.locator("main")).not.toContainText(vendor);
  const download = other.waitForEvent("download");
  await other.getByText("Sample CSV").click();
  const sample = await download;
  await send(sample.suggestedFilename(), await readFile(await sample.path()));
  await expect(p.locator("main")).not.toContainText(vendor);
  await nav(p, "Synapse");
  await expect(graph(p)).toBeVisible();
});
test("unauthorized, stale, unknown and foreign simulation requests", async ({
  page: p,
  request,
}) => {
  const api = "http://127.0.0.1:8185/api/v1";
  expect((await request.get(api + "/graph")).status()).toBe(401);
  const session = await request.post(api + "/sessions");
  const headers = {
    Authorization: "Bearer " + (await session.json()).access_token,
  };
  expect(
    (
      await request.post(api + "/scenarios/bogus/run", { headers, data: {} })
    ).status(),
  ).toBe(404);
  expect(
    (
      await request.post(api + "/simulate/kill", {
        headers,
        data: {
          failed_dependency_ids: ["vendor:shared-tsp-c"],
          snapshot_hash: "0".repeat(64),
        },
      })
    ).status(),
  ).toBe(409);
  await p.goto("/#Kill%20Switch");
  const reply = p.waitForResponse("**/simulate/kill");
  await btn(p, "Run simulation").click();
  const id = (await (await reply).json()).simulation_id;
  expect(id).toBeTruthy();
  expect(
    (await request.get(api + "/simulations/" + id, { headers })).status(),
  ).toBe(404);
});
test("disconnect, malformed payload, missing benchmark and recovery", async ({
  page: p,
}) => {
  const failed = p.waitForEvent(
    "requestfailed",
    (r) => new URL(r.url()).pathname === "/api/v1/sessions",
  );
  await p.route("**/sessions?*", (r) => r.abort(), { times: 1 });
  await p.goto("/dashboard");
  await expect(p.locator("main")).toContainText("Backend unavailable");
  expect((await failed).failure()?.errorText).toBeTruthy();
  const engine = test.info().project.use.browserName;
  // Each engine reports intentional network failures differently.
  expect(errors.splice(0)).toEqual(
    engine === "webkit"
      ? []
      : [
          expect.stringContaining(
            engine === "firefox"
              ? "Cross-Origin Request Blocked"
              : "ERR_FAILED",
          ),
        ],
  );
  await p.route("**/graph", (r) => r.fulfill({ json: {} }), { times: 1 });
  await btn(p, "New session").click();
  await expect(p.locator("main")).toContainText("Incomplete API response");
  await btn(p, "New session").click();
  await expect(graph(p)).toBeVisible();
  const missing = p.waitForResponse("**/oracle/benchmarks");
  await p.route("**/oracle/benchmarks", (r) => r.fulfill({ status: 404 }), {
    times: 1,
  });
  await nav(p, "Oracle");
  await expect(p.locator("main")).toContainText("Record unavailable");
  expect((await missing).status()).toBe(404);
  expect(errors.splice(0)).toEqual(
    engine === "firefox" ? [] : [expect.stringContaining("404")],
  );
  await btn(p, "Retry").click();
  await expect(p.locator("main")).toContainText("NO-GO");
});
test("rapid navigation and refresh abandon pending investigations", async ({
  page: p,
}) => {
  await p.goto("/#Cortex");
  await p.route("**/intelligence/investigate", async (route) => {
    await new Promise((r) => setTimeout(r, 600));
    await route.continue().catch(() => {});
  });
  for (const refresh of [false, true]) {
    const sent = p.waitForRequest("**/intelligence/investigate");
    await btn(p, "Investigate").click();
    await sent;
    if (refresh) await p.reload();
    else {
      await nav(p, "Overview");
      await nav(p, "Cortex");
    }
    await expect(p.locator("main")).toContainText("No investigation");
  }
});
