/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        agri: {
          void: "#040805",
          deep: "#070d08",
          panel: "#0a140b",
          leaf: "#00C950",
          neon: "#D6FF3A",
          cyber: "#00E55B",
          soft: "#34D399",
          gold: "#F59E0B",
          ink: "#F1F5F9",
          mut: "#94A3B8",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', '"Yantramanav"', "system-ui", "sans-serif"],
        display: ['"Outfit"', '"Syne"', '"Space Grotesk"', '"Tiro Devanagari Marathi"', "system-ui", "sans-serif"],
        luxury: ['"Syne"', '"Outfit"', "sans-serif"],
        marathi: ['"Tiro Devanagari Marathi"', '"Yantramanav"', "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        glow: "0 0 48px -12px rgba(0,201,80,0.45)",
        card: "0 8px 32px rgba(0,0,0,0.35)",
        luxury: "0 0 40px rgba(214,255,58,0.25), inset 0 1px 0 rgba(255,255,255,0.15)",
      },
    },
  },
  plugins: [],
};
