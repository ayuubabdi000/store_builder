import type { NextConfig } from "next";

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  poweredByHeader: false,
  distDir: process.env.NEXT_DIST_DIR ?? ".next", // lets tests build beside a running copy
  turbopack: { root: __dirname },
  // The browser reaches the API through this site, so the session cookie stays on one address.
  rewrites: async () => [
    { source: "/api/v1/:path*", destination: `${apiUrl}/api/v1/:path*` },
  ],
  headers: async () => [
    {
      source: "/:path*",
      headers: [
        { key: "X-Frame-Options", value: "DENY" },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "same-origin" },
      ],
    },
  ],
};

export default config;
