import process from "node:process";
import { URL } from "node:url";
const api = process.env.NEXT_PUBLIC_API_URL || "/api/v1";
const target = api === "/api/v1" ? null : new URL(api);
if (
  target &&
  (target.username ||
    target.password ||
    target.search ||
    target.hash ||
    !/^\/api\/v1\/?$/.test(target.pathname) ||
    !(
      target.protocol === "https:" ||
      (target.protocol === "http:" &&
        ["127.0.0.1", "localhost", "[::1]"].includes(target.hostname))
    ))
)
  throw Error("Expected HTTPS API or loopback /api/v1");
const csp =
  "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; frame-src 'none'; form-action 'none'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; connect-src 'self' " +
  (target?.origin || "");
export default {
  async rewrites() {
    // Only proxy local development. Production uses a configured origin or same-origin gateway.
    return process.env.NODE_ENV === "development" &&
      !process.env.NEXT_PUBLIC_API_URL
      ? [
          {
            source: "/api/v1/:path*",
            destination: "http://127.0.0.1:8000/api/v1/:path*",
          },
        ]
      : [];
  },
  devIndicators: false,
  poweredByHeader: false,
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          ...(process.env.NODE_ENV === "production"
            ? [{ key: "Content-Security-Policy", value: csp.trim() }]
            : []),
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=(), payment=()",
          },
          { key: "Strict-Transport-Security", value: "max-age=31536000" },
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
};
