// Each workflow group starts its own server with the real request limits.
// Give recovery tests a fresh session quota after navigation and expiry checks.
import { spawnSync } from "node:child_process";
import { mkdtempSync, readdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import process from "node:process";
import { createRequire } from "node:module";
const cli = createRequire(import.meta.url).resolve("@playwright/test/cli");
const args = process.argv.slice(2);
const special = [
  "CONTROLS",
  "ENTERPRISE",
  "VISUAL",
  "PRIVACY",
  "SCREENING",
  "REHEARSE",
].some((k) => process.env[k]);
const files = readdirSync("tests").filter((f) => f.endsWith(".spec.ts"));
const groups =
  args.length || special
    ? [args]
    : [
        files.filter(
          (f) => !["workflow.spec.ts", "submission.spec.ts", "welcome.spec.ts"].includes(f),
        ),
        ["workflow.spec.ts"],
        ["submission.spec.ts"],
        ["welcome.spec.ts"],
      ];
const state =
  process.env.NEXUS_STATE_DIR || mkdtempSync(join(tmpdir(), "nexus-browser-"));
for (const [index, filters] of groups.entries()) {
  const child = spawnSync(process.execPath, [cli, "test", ...filters], {
    env: {
      ...process.env,
      NEXUS_STATE_DIR:
        groups.length === 1 ? state : join(state, "group-" + index),
    },
    stdio: "inherit",
    windowsHide: true,
  });
  if (child.status !== 0) process.exitCode = 1;
}
