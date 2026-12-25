// Optional trusted developer session only. This module is never imported by Next pages.
import { createServer } from "node:http";
import { randomUUID } from "node:crypto";
import { execFileSync } from "node:child_process";
import { lstatSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import process from "node:process";
import next from "next";

const host = "127.0.0.1",
  port = 3137;
const oldText = [
  "> the current default graph backend; deterministic risk, agent, and frontend",
  "> capabilities described below are largely not implemented yet.",
];
const replacement = [
  "> the default graph backend. The synthetic demo includes exact simulation,",
  "> offline investigations and a browser workspace. See README.md for the current workflow.",
];
const git = (cwd, ...args) =>
  execFileSync("git", args, {
    cwd,
    encoding: "utf8",
    timeout: 3000,
    windowsHide: true,
  }).trim();
function preview(root) {
  const branch = git(root, "branch", "--show-current");
  if (!branch || /^(main|master|production|release|trunk)(\/|$)/i.test(branch))
    throw Error("Branch required");
  const file = resolve(root, "ARCHITECTURE.md");
  const stat = lstatSync(file);
  if (
    !stat.isFile() ||
    stat.nlink !== 1 ||
    stat.size > 100000 ||
    git(root, "status", "--porcelain", "--", "ARCHITECTURE.md")
  )
    throw Error("File unavailable");
  const before = readFileSync(file, "utf8");
  const nl = before.includes("\r\n") ? "\r\n" : "\n";
  const original = oldText.join(nl);
  if (before.split(original).length !== 2) throw Error("Stale proposal");
  const line = before.split(original)[0].split(nl).length;
  const after = before.replace(original, replacement.join(nl));
  return {
    file,
    before,
    after,
    head: git(root, "rev-parse", "HEAD"),
    branch,
    diff: [
      "--- a/ARCHITECTURE.md",
      "+++ b/ARCHITECTURE.md",
      "@@ -" + line + ",2 +" + line + ",2 @@",
      ...oldText.map((x) => "-" + x),
      ...replacement.map((x) => "+" + x),
    ].join("\n"),
  };
}
function testFrontend(root) {
  execFileSync(
    process.execPath,
    ["--import", "tsx", "--test", "tests/unit.test.tsx"],
    {
      cwd: resolve(root, "frontend"),
      timeout: 25000,
      windowsHide: true,
      stdio: "ignore",
    },
  );
}
export function reviewHandler(root, code, verify = testFrontend) {
  let pending;
  return function handle(req, res) {
    const send = (status, data) => {
      res.writeHead(status, {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      });
      res.end(JSON.stringify(data));
    };
    const deny = () =>
      send(403, {
        message:
          "Review denied. Check local code, clean document and feature branch.",
      });
    const h = req.headers;
    if (
      req.socket.remoteAddress !== host ||
      h.host !== host + ":" + port ||
      h.origin !== "http://" + h.host ||
      h["sec-fetch-site"] !== "same-origin" ||
      req.method !== "POST" ||
      h["transfer-encoding"] ||
      Number(h["content-length"] || 0) !== 0
    )
      return deny();
    try {
      if (req.url === "/__review/preview" && h["x-review"] === code) {
        const proposal = preview(root);
        const ticket = randomUUID();
        pending = { proposal, ticket, expires: Date.now() + 60000 };
        return send(200, {
          ticket,
          diff: proposal.diff,
          branch: proposal.branch,
        });
      }
      if (
        req.url !== "/__review/approve" ||
        !pending ||
        h["x-review"] !== pending.ticket ||
        Date.now() > pending.expires
      )
        return deny();
      const { proposal } = pending;
      pending = undefined;
      const fresh = preview(root);
      if (
        fresh.branch !== proposal.branch ||
        fresh.head !== proposal.head ||
        fresh.before !== proposal.before
      )
        return deny();
      const { file, before, after } = fresh;
      writeFileSync(file, after);
      try {
        verify(root);
        if (readFileSync(file, "utf8") !== after)
          throw Error("Document changed");
      } catch {
        if (readFileSync(file, "utf8") !== after)
          return send(409, {
            message: "Concurrent change. Review ARCHITECTURE.md manually.",
          });
        writeFileSync(file, before);
        return send(422, {
          message: "Tests failed. Original document restored.",
        });
      }
      return send(200, {
        message:
          "Frontend unit tests passed. ARCHITECTURE.md updated locally and left uncommitted.",
      });
    } catch {
      return deny();
    }
  };
}
if (
  process.argv[1] &&
  resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  if (
    process.env.NODE_ENV === "production" ||
    process.env.EXECUTION_MODE === "PUBLIC_DEMO"
  )
    throw Error("Development only");
  process.env.NODE_ENV = "development";
  process.env.NEXT_PUBLIC_LOCAL_REVIEW = "1";
  const code = randomUUID();
  const app = next({ dev: true, hostname: host, port, webpack: true });
  await app.prepare();
  const handle = app.getRequestHandler();
  const review = reviewHandler(resolve(process.cwd(), ".."), code);
  createServer((req, res) => {
    if (req.url.startsWith("/__review/")) return review(req, res);
    if (req.headers.host !== host + ":" + port) {
      res.writeHead(403);
      return res.end();
    }
    res.setHeader("X-Frame-Options", "DENY");
    return handle(req, res);
  }).listen(port, host, () =>
    process.stdout.write(
      "Development review at http://127.0.0.1:3137\nPrivate review code " +
        code +
        "\n",
    ),
  );
}
