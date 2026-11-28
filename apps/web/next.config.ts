import path from "node:path";
import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  outputFileTracingRoot: process.env.VERCEL === "1" ? process.cwd() : path.resolve(process.cwd(), "../.."),
  webpack(webpackConfig) {
    // Peer-specific pnpm copies must share the same wallet context at runtime.
    webpackConfig.resolve.alias = {
      ...webpackConfig.resolve.alias,
      "@solana/wallet-adapter-react": path.resolve(
        process.cwd(),
        "node_modules/@solana/wallet-adapter-react",
      ),
    };
    return webpackConfig;
  },
};

export default config;
