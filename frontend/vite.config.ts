import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
export default defineConfig({
  plugins: [vue()],
  server: { port: 4193, proxy: { "/api": "http://127.0.0.1:4192" } },
  build: {
    outDir: "../src/main/resources/static",
    emptyOutDir: true,
    rollupOptions: { output: { manualChunks: { charts: ["echarts"] } } },
  },
});
