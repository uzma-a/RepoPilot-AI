const backend = process.env.BACKEND_URL || "http://localhost:8000";
export default {
  experimental: { proxyTimeout: 180_000 }, // answers can take longer than the 30s default
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};
