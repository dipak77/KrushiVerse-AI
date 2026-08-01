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
          soft: "#34D399",
          gold: "#F4C04B",
          ink: "#F1F5F9",
          mut: "#94A3B8",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        glow: "0 0 48px -12px rgba(0,201,80,0.45)",
        card: "0 8px 32px rgba(0,0,0,0.35)",
      },
    },
  },
  plugins: [],
};
