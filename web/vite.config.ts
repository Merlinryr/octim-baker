import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  root: "demo",
  assetsInclude: ["**/*.glb"],
  server: { port: 5180, strictPort: true, fs: { allow: [".."] } },
  test: { root: fileURLToPath(new URL(".", import.meta.url)), include: ["test/**/*.test.ts"] },
});
