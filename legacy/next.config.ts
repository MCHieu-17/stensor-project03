import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Remotion's bundler/renderer must stay outside the Next server bundle.
  serverExternalPackages: ["@remotion/bundler", "@remotion/renderer", "esbuild"],
};

export default nextConfig;
