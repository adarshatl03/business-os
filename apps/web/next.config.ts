import path from "node:path";
import type { NextConfig } from "next";

const repoRoot = path.join(__dirname, "../..");

const nextConfig: NextConfig = {
  transpilePackages: ["@businessos/formix-ui"],
  outputFileTracingRoot: repoRoot,
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    root: repoRoot,
    resolveAlias: {
      "@businessos/formix-ui": path.join(repoRoot, "packages/formix-ui/src/index.ts"),
    },
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
