import type { NextApiRequest, NextApiResponse } from "next";
import process from "node:process";

// Fixed destination. No user-controlled URLs, forwarded hosts or redirects.
const upstream = "https://nexus-digital-monoculture.onrender.com/api/v1/";
export const config = { api: { bodyParser: false }, maxDuration: 100 };

export default async function gateway(
  req: NextApiRequest,
  res: NextApiResponse,
) {
  res.setHeader("Cache-Control", "private, no-store");
  const key = process.env.NEXUS_GATEWAY_SECRET;
  const { path } = req.query;
  const method = req.method || "";
  if (!key || key.length < 32) return res.status(404).end();
  if (!["GET", "POST", "DELETE"].includes(method)) return res.status(405).end();
  if (
    !Array.isArray(path) ||
    path.length > 8 ||
    path.some((s) => s !== "sample.csv" && !/^[a-zA-Z0-9_-]{1,128}$/.test(s))
  )
    return res.status(400).end();

  const origin = req.headers.origin;
  if (method !== "GET" && (!origin || origin !== "https://" + req.headers.host))
    return res.status(403).end();
  const headers = new Headers({ "x-nexus-gateway": key });
  if (origin) headers.set("origin", origin);
  for (const name of ["authorization", "content-type", "idempotency-key"]) {
    const value = req.headers[name];
    if (typeof value === "string") headers.set(name, value);
  }
  const route = path.join("/");
  const names = ["__Host-nexus"];
  if (route === "account/exchange") names.push("__Host-nexus-pkce");
  const cookies = names
    .filter((name) => /^[\w-]{43}$/.test(req.cookies[name] ?? ""))
    .map((name) => name + "=" + req.cookies[name]);
  if (cookies.length) headers.set("cookie", cookies.join("; "));
  const url = new URL(path.join("/"), upstream);
  url.search = new URL(req.url || "/", "https://localhost").search;
  try {
    const chunks: Buffer[] = [];
    let size = 0;
    for await (const chunk of req) {
      size += chunk.length;
      if (size > 65536) return res.status(413).end();
      chunks.push(chunk);
    }
    if (method === "GET" && size) return res.status(400).end();
    const result = await fetch(url, {
      method,
      headers,
      redirect: "error",
      cache: "no-store",
      body: size ? new Uint8Array(Buffer.concat(chunks)) : undefined,
      signal: AbortSignal.timeout(90_000),
    });
    for (const name of [
      "content-type",
      "content-disposition",
      "retry-after",
      "x-request-id",
    ]) {
      const value = result.headers.get(name);
      if (value) res.setHeader(name, value);
    }
    const allowed = result.headers
      .getSetCookie()
      .filter(
        (cookie) =>
          (cookie.startsWith("__Host-nexus=") &&
            /^account\/(verify|logout|exchange)$/.test(route)) ||
          (cookie.startsWith("__Host-nexus-pkce=") &&
            /^account\/(google|exchange)$/.test(route)),
      );
    if (allowed.length) res.setHeader("Set-Cookie", allowed);
    res.status(result.status).end(Buffer.from(await result.arrayBuffer()));
  } catch {
    res.status(502).end();
  }
}
