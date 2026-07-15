/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",
  reactStrictMode: true,
  eslint: {
    // Linting is not wired into this repo yet; don't block production builds.
    ignoreDuringBuilds: true,
  },
};

export default nextConfig;
