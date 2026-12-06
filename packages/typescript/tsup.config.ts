import { defineConfig } from "tsup";

export default defineConfig({
  entry: ["src/index.ts", "src/adapters.ts"],
  format: ["esm", "cjs"],
  dts: true,
  clean: true,
  sourcemap: false,
});
