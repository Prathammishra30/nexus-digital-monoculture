import process from "node:process";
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
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
};
