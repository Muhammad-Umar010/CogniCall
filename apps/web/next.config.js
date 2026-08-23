const path = require("path");

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  transpilePackages: ["@cognicall/shared", "@cognicall/shared"],
  webpack: (config) => {
    const shared = path.resolve(__dirname, "../../packages/shared/src");
    config.resolve.alias["@cognicall/shared"] = shared;
    config.resolve.alias["@cognicall/shared"] = shared;
    return config;
  },
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
    NEXT_PUBLIC_WS_URL: process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000",
  },
};

module.exports = nextConfig;
