import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // allow fetching from the FastAPI backend during SSR / API routes
  async rewrites() {
    return [
      {
        source: "/api/backend/:path*",
        destination: "http://localhost:8000/:path*",
      },
    ];
  },
};

export default nextConfig;
