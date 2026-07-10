import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";

export default defineConfig({
  base: "/",
  resolve: {
    alias: { "@shared": fileURLToPath(new URL("../shared-ui", import.meta.url)) },
  },
  build: { outDir: "dist", emptyOutDir: true },
});
