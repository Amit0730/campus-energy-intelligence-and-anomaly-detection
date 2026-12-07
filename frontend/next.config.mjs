/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  devIndicators: false,
  async redirects() {
    return [
      { source: "/:page(sustainability|solar)", destination: "/?metric=solar", permanent: false },
      { source: "/:page(assistant|anomalies|maintenance)", destination: "/incidents", permanent: false },
      { source: "/:page(mlops|simulation|optimization)", destination: "/forecasting", permanent: false },
      { source: "/:page(monitoring|digital-twin|knowledge-graph|microgrid|finance|data-quality|reports|system-health|settings|design-system)", destination: "/", permanent: false },
    ];
  },
  async rewrites() {
    if (process.env.VERCEL === "1" && !process.env.NEXUS_API_URL && !process.env.NEXT_PUBLIC_API_URL) return [];
    const apiOrigin = (
      process.env.NEXUS_API_URL ||
      process.env.NEXT_PUBLIC_API_URL ||
      `http://127.0.0.1:${process.env.NEXT_PUBLIC_NEXUS_API_PORT || "8000"}`
    ).replace(/\/+$/, "");

    return { beforeFiles: [
      {
        source: "/api/v1/:path*",
        destination: `${apiOrigin}/api/v1/:path*`,
      },
    ] };
  },
};

export default nextConfig;
