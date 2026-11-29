/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `http://127.0.0.1:${process.env.NEXT_PUBLIC_NEXUS_API_PORT || "8000"}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
