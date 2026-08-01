import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Build into Firebase Hosting public dir
export default defineConfig({
  plugins: [react()],
  base: "./",
  resolve: {
    alias: { "@": path.resolve(__dirname, "src") },
  },
  server: {
    port: 5174,
    proxy: {
      "/api": { target: "http://127.0.0.1:3000", changeOrigin: true },
      "/health": { target: "http://127.0.0.1:3000", changeOrigin: true },
    },
  },
  build: {
    outDir: path.resolve(__dirname, "../../../deploy/firebase/public"),
    emptyOutDir: false, // keep chat-app.js legacy if present; vite overwrites index + assets
    assetsDir: "assets",
    sourcemap: false,
  },
});
