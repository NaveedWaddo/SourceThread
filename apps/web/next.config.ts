import type { NextConfig } from "next";
import { validateApiOrigin } from "./src/lib/health/config.ts";

validateApiOrigin(process.env.API_ORIGIN);

const nextConfig: NextConfig = {
  poweredByHeader: false,
  experimental: { serverActions: { bodySizeLimit: "5mb" } },
  // A dedicated output directory lets HTTP checks avoid an active dev build.
  distDir: process.env.SOURCETHREAD_HTTP_CHECK === "1" ? ".next-http-check" : ".next",
};

export default nextConfig;
