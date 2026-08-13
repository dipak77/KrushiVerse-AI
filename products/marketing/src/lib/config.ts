/**
 * Product surface map (top-tier multi-subdomain layout)
 *
 *   aikrushimitra.in          → this marketing site (product, blog, releases)
 *   chat.aikrushimitra.in     → AI Krushi Mitra chat app
 *   dashboard.aikrushimitra.in → farmer client (coming soon)
 */

const isLocal =
  typeof window !== "undefined" &&
  (window.location.hostname === "localhost" ||
    window.location.hostname === "127.0.0.1");

export const SITE_URL =
  import.meta.env.VITE_SITE_URL ||
  (isLocal ? "http://127.0.0.1:5175" : "https://aikrushimitra.in");

export const CHAT_URL =
  import.meta.env.VITE_CHAT_URL ||
  (isLocal ? "http://127.0.0.1:5174" : "https://chat.aikrushimitra.in");

export const DASHBOARD_URL =
  import.meta.env.VITE_DASHBOARD_URL ||
  (isLocal ? "http://127.0.0.1:5176" : "https://dashboard.aikrushimitra.in");

export const COMPANY = {
  name: "DipTech AI",
  product: "AI Krushi Mitra",
  platform: "KrushiVerse AI",
  founder: "Dipak Harane",
  founderRole: "Founder & CEO",
  taglineMr: "महाराष्ट्रातील सर्वात बुद्धिमान कृषी AI साथी",
  taglineEn: "Intelligent agri AI for Maharashtra farmers — built for Bharat",
  city: "Pune, India",
  address: "Pimpri-Chinchwad, Pune 411003",
  email: "hello@aikrushimitra.in",
  model: "KrushiVerseAI Mini v3 · 18.12M Pro Premium",
};
