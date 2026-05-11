import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Aspire publishes each service on a *.dev.localhost hostname (e.g.
  // web-bryggeriet.dev.localhost). Next 16 blocks dev resources (HMR, etc.)
  // from any origin not on this allowlist, so we whitelist the parent zone.
  allowedDevOrigins: ["*.dev.localhost"],
  async rewrites() {
    // In dev, proxy /api/* to the FastAPI backend running on localhost:8000.
    // In production, Vercel handles /api/* routing via vercel.json so this
    // rewrite intentionally does nothing.
    if (process.env.NODE_ENV !== "development") {
      return [];
    }
    return [
      {
        source: "/api/:path*",
        destination: "http://localhost:8000/api/:path*",
      },
    ];
  },
};

export default nextConfig;
