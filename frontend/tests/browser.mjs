// Run the complete default suite with a fresh server for the new command
// workflows. Both runs use the real quota, even on fast CI workers.
import { spawnSync } from "node:child_process";
import { readdirSync } from "node:fs";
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
    : [files.filter((f) => f !== "submission.spec.ts"), ["submission.spec.ts"]];
for (const filters of groups) {
  const child = spawnSync(process.execPath, [cli, "test", ...filters], {
    stdio: "inherit",
    windowsHide: true,
  });
  if (child.status !== 0) process.exitCode = 1;
}
