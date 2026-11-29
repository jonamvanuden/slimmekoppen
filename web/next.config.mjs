/** @type {import('next').NextConfig} */
const AGENT_URL = process.env.AGENT_URL || "http://127.0.0.1:8010";

const nextConfig = {
  reactStrictMode: true,
  // In production nginx routes /agent/ straight to the Python service (no buffering, needed for SSE).
  // This rewrite makes `npm run dev` work without nginx.
  async rewrites() {
    return [{ source: "/agent/:path*", destination: `${AGENT_URL}/:path*` }];
  },
};

export default nextConfig;
