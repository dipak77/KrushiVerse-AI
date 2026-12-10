/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        agri: {
          void: "#FAFBF8",
          deep: "#F3F6EE",
          panel: "#FFFFFF",
          leaf: "#0B6B45",
          neon: "#0B6B45",
          cyber: "#059669",
          soft: "#10B981",
          gold: "#B45309",
          ink: "#0F1714",
          mut: "#4E5E56",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', '"Noto Sans Devanagari"', "system-ui", "sans-serif"],
        display: ['"Manrope"', '"Plus Jakarta Sans"', '"Noto Sans Devanagari"', "system-ui", "sans-serif"],
        luxury: ['"Manrope"', '"Instrument Serif"', '"Plus Jakarta Sans"', "sans-serif"],
        editorial: ['"Instrument Serif"', "Georgia", "serif"],
        marathi: ['"Noto Sans Devanagari"', '"Plus Jakarta Sans"', "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        glow: "0 12px 36px -10px rgba(11,107,69,0.22)",
        card: "0 1px 2px rgba(15,23,20,0.04), 0 12px 32px -12px rgba(15,23,20,0.08)",
        luxury: "0 2px 6px rgba(11,107,69,0.06), 0 18px 42px -14px rgba(15,23,20,0.10)",
      },
    },
  },
  plugins: [],
};
