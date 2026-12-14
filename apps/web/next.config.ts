import type { NextConfig } from "next";

// The browser only talks to Next.js; /api/* is proxied to the Django backend,
// so session cookies stay same-origin and no CORS is needed.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` }];
  },
};

export default nextConfig;
