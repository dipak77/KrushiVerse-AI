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
          card: "rgba(8, 18, 12, 0.92)",
          line: "rgba(0, 201, 80, 0.18)",
          line2: "rgba(0, 201, 80, 0.32)",
          leaf: "#00C950",
          leafSoft: "#34D399",
          gold: "#F4C04B",
          ink: "#F1F5F9",
          mut: "#94A3B8",
          dim: "#64748B",
        },
        grok: {
          bg: "#040805",
          panel: "#0a140b",
          rail: "#070d08",
          border: "rgba(0,201,80,0.16)",
          muted: "#8b8b93",
          ink: "#f4f4f5",
          accent: "#00C950",
          accentDim: "rgba(0,201,80,0.12)",
          user: "#122018",
          bot: "#0a140b",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      boxShadow: {
        glow: "0 0 48px -12px rgba(0,201,80,0.45)",
        glass: "0 12px 40px -16px rgba(0,0,0,0.65), inset 0 1px 0 rgba(255,255,255,0.04)",
        card: "0 8px 32px rgba(0,201,80,0.12)",
      },
      backgroundImage: {
        "brand-shine":
          "linear-gradient(90deg, #FFFFFF 0%, #00C950 45%, #34D399 75%, #00C950 100%)",
        "void-radial":
          "radial-gradient(1200px 600px at 50% -10%, rgba(0,201,80,0.14), transparent 55%), radial-gradient(800px 400px at 100% 100%, rgba(52,211,153,0.06), transparent 50%), #040805",
      },
      animation: {
        "brand-shine": "brand-shine 8s linear infinite",
        "orb-pulse": "orb-pulse 3s ease-in-out infinite alternate",
        "spin-slow": "spin 20s linear infinite",
        "laser-sweep": "laser-sweep 1.8s cubic-bezier(0.4, 0, 0.2, 1) infinite",
        "smoke-wave": "smoke-wave 2.5s ease infinite",
        "live-pulse": "live-pulse 2s infinite",
        float: "float 6s ease-in-out infinite",
      },
      keyframes: {
        "brand-shine": {
          "0%": { backgroundPosition: "0% center" },
          "100%": { backgroundPosition: "200% center" },
        },
        "orb-pulse": {
          "0%": { opacity: "0.55", transform: "scale(0.94)" },
          "100%": { opacity: "1", transform: "scale(1.12)" },
        },
        "laser-sweep": {
          "0%": { transform: "translateX(-100%)", opacity: "0" },
          "20%": { opacity: "1" },
          "80%": { opacity: "1" },
          "100%": { transform: "translateX(250%)", opacity: "0" },
        },
        "smoke-wave": {
          "0%": { backgroundPosition: "0% 50%", opacity: "0.3" },
          "50%": { backgroundPosition: "100% 50%", opacity: "0.85" },
          "100%": { backgroundPosition: "0% 50%", opacity: "0.3" },
        },
        "live-pulse": {
          "0%,100%": { opacity: "1", transform: "scale(1)" },
          "50%": { opacity: "0.4", transform: "scale(0.85)" },
        },
        float: {
          "0%,100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-6px)" },
        },
      },
    },
  },
  plugins: [],
};
