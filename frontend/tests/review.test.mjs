import { URL } from "node:url";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { reviewHandler } from "../review.mjs";

function fixture(verify) {
  const root = mkdtempSync(join(tmpdir(), "nexus-approval-"));
  const file = join(root, "ARCHITECTURE.md");
  const original = readFileSync(
    new URL("../../ARCHITECTURE.md", import.meta.url),
    "utf8",
  );
  const originalText = original
    .replace(
      "> the default graph backend. The synthetic demo includes exact simulation,",
      "\u003e the current default graph backend; deterministic risk, agent, and frontend",
    )
    .replace(
      "> offline investigations and a browser workspace. See README.md for the current workflow.",
      "> capabilities described below are largely not implemented yet.",
    );
  writeFileSync(file, originalText);
  const git = (...args) =>
    execFileSync("git", args, { cwd: root, stdio: "ignore" });
  git("init", "-b", "testing");
  git("add", "ARCHITECTURE.md");
  git(
    "-c",
    "user.name=Local test",
    "-c",
    "user.email=test@example.invalid",
    "commit",
    "-m",
    "Fixture",
  );
  const code = randomUUID(),
    review = reviewHandler(root, code, verify);
  function request(action, key = code, origin = "http://127.0.0.1:3137") {
    let status, data;
    review(
      {
        method: "POST",
        url: "/__review/" + action,
        socket: { remoteAddress: "127.0.0.1" },
        headers: {
          host: "127.0.0.1:3137",
          origin,
          "sec-fetch-site": "same-origin",
          "x-review": key,
        },
      },
      {
        writeHead(n) {
          status = n;
        },
        end(body) {
          data = JSON.parse(body);
        },
      },
    );
    return { status, ...data };
  }
  return {
    request,
    git,
    read: () => readFileSync(file, "utf8"),
    file,
    originalText,
  };
}
test("preview cannot write, approval is single use and scoped to a clean branch", () => {
  let runs = 0;
  const { request, read, originalText } = fixture(() => {
    runs++;
  });
  assert.equal(request("preview", "wrong").status, 403);
  assert.equal(
    request("preview", undefined, "https://untrusted.invalid").status,
    403,
  );
  assert.equal(request("approve").status, 403);
  const preview = request("preview");
  assert.match(preview.diff, /ARCHITECTURE.md/);
  assert.equal(read(), originalText);
  assert.equal(request("approve", preview.ticket).status, 200);
  assert.match(read(), /browser workspace/);
  assert.equal(request("approve", preview.ticket).status, 403);
  assert.equal(runs, 1);
});
test("a failing check restores the original bytes in a disposable fixture", () => {
  const { request, read, originalText } = fixture(() => {
    throw Error("test failure");
  });
  assert.equal(request("approve", request("preview").ticket).status, 422);
  assert.equal(read(), originalText);
});
test("refuse main and preserve concurrent edits", () => {
  const { git, request, file, read } = fixture(() => assert.fail());
  git("switch", "-c", "main");
  assert.equal(request("preview").status, 403);
  git("switch", "testing");
  const { ticket } = request("preview");
  writeFileSync(file, "User changes");
  assert.equal(request("approve", ticket).status, 403);
  assert.equal(read(), "User changes");
});
