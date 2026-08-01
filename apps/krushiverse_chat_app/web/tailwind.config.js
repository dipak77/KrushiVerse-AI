/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        grok: {
          bg: "#0a0a0b",
          panel: "#111113",
          rail: "#0d0d0f",
          border: "#1f1f23",
          muted: "#8b8b93",
          ink: "#f4f4f5",
          accent: "#00C950",
          accentDim: "rgba(0,201,80,0.12)",
          user: "#1a1a1e",
          bot: "#121214",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        glow: "0 0 40px -12px rgba(0,201,80,0.35)",
      },
    },
  },
  plugins: [],
};
