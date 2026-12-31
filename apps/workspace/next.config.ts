import type { NextConfig } from "next";

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";

// Previews open in a frame, each at its own address below this one. Fixed when it is built.
const previews = new URL(process.env.PREVIEW_ORIGIN || "http://preview.localhost:8001");
const developing = process.env.NODE_ENV === "development";

// What a page may load. Next.js starts its pages with inline scripts, so those have to be allowed.
const policy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${developing ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https://*.alicdn.com", // photos that somebody has just chosen, and suppliers' ones
  "font-src 'self'",
  "connect-src 'self'",
  `frame-src ${previews.protocol}//*.${previews.host}`,
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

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
        { key: "Content-Security-Policy", value: policy },
        // Browsers remember for a year to use only the safe connection. They ignore it without HTTPS.
        { key: "Strict-Transport-Security", value: "max-age=31536000" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "same-origin" },
      ],
    },
  ],
};

export default config;
