/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        agri: {
          void: "#000000",
          deep: "#080808",
          panel: "#121212",
          border: "rgba(255, 255, 255, 0.08)",
          emerald: "#10B981",
          leaf: "#059669",
          soft: "#34D399",
          ink: "#F4F4F5",
          mut: "#71717A",
        },
      },
      fontFamily: {
        sans: ['"Inter"', '"Plus Jakarta Sans"', '"Noto Sans Devanagari"', "system-ui", "-apple-system", "sans-serif"],
        display: ['"Inter"', '"Plus Jakarta Sans"', '"Noto Sans Devanagari"', "sans-serif"],
        mono: ['"JetBrains Mono"', '"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        clean: "0 1px 2px rgba(0, 0, 0, 0.2), 0 8px 32px rgba(0, 0, 0, 0.4)",
        card: "0 4px 20px rgba(0,0,0,0.5)",
      },
    },
  },
  plugins: [],
};
