import path from "node:path";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

// Build into Firebase Hosting public dir
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, path.resolve(__dirname), "");
  const proxyTarget = env.VITE_API_PROXY_TARGET || "http://127.0.0.1:3000";

  return {
    plugins: [react()],
    base: "/",
    define: {
      "import.meta.env.VITE_BUILD_TIME": JSON.stringify(new Date().toISOString()),
    },
    resolve: {
      alias: { "@": path.resolve(__dirname, "src") },
    },
    server: {
      port: 5174,
      host: "127.0.0.1",
      proxy: {
        // Real model / gateway (prod Hosting rewrite → Node → infer/farmer)
        "/api": {
          target: proxyTarget,
          changeOrigin: true,
          secure: true,
        },
        "/health": {
          target: proxyTarget,
          changeOrigin: true,
          secure: true,
        },
      },
    },
    build: {
      // Chat product → chat.aikrushimitra.in (Firebase Hosting target: chat)
      // Marketing site builds to deploy/firebase/public (main domain)
      outDir: path.resolve(__dirname, "../../../deploy/firebase/public-chat"),
      emptyOutDir: true,
      assetsDir: "assets",
      sourcemap: false,
      rollupOptions: {
        output: {
          // Split the heaviest vendors out of the entry chunk (759kB warning)
          manualChunks(id: string) {
            if (!id.includes("node_modules")) return undefined;
            if (/[\\/]node_modules[\\/](react|react-dom|scheduler)[\\/]/.test(id)) return "react";
            if (id.includes("dompurify")) return "sanitize";
            if (/[\\/]node_modules[\\/]@tanstack[\\/]react-virtual[\\/]/.test(id)) return "virtual";
            return undefined;
          },
        },
      },
    },
  };
});
