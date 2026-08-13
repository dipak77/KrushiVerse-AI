import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Main product site → Firebase Hosting (aikrushimitra.in)
export default defineConfig({
  plugins: [react()],
  base: "/",
  resolve: {
    alias: { "@": path.resolve(__dirname, "src") },
  },
  server: {
    port: 5175,
    host: "127.0.0.1",
  },
  build: {
    outDir: path.resolve(__dirname, "../../deploy/firebase/public"),
    emptyOutDir: true,
    assetsDir: "assets",
    sourcemap: false,
  },
});
