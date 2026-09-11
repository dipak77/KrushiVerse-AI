export type WeatherState =
  | "thunderstorm"
  | "heavy_rain"
  | "rain"
  | "mix_sun_rain"
  | "overcast"
  | "partly_cloudy"
  | "sunny"
  | "fog"
  | "windy";

export interface WeatherInput {
  code?: number | null;
  condition?: string;
  rainMm?: number | null;
  precipProb?: number | null;
  windKmh?: number | null;
}

export function detectWeatherState(input: WeatherInput): WeatherState {
  const code = input.code;
  const cond = (input.condition || "").toLowerCase();
  const rain = typeof input.rainMm === "number" && !Number.isNaN(input.rainMm) ? input.rainMm : 0;
  const prob = typeof input.precipProb === "number" && !Number.isNaN(input.precipProb) ? input.precipProb : 0;
  const wind = typeof input.windKmh === "number" && !Number.isNaN(input.windKmh) ? input.windKmh : 0;

  // 1. Thunderstorm / severe lightning
  if ((code != null && code >= 95) || cond.includes("⛈") || cond.includes("thunder") || cond.includes("वादळ") || cond.includes("तूफान")) {
    return "thunderstorm";
  }

  // 2. Heavy Rain / torrential downpour
  if ((code != null && [55, 65, 82].includes(code)) || rain >= 4.5 || (prob >= 80 && rain >= 3.0) || cond.includes("मुसळधार") || cond.includes("भारी") || cond.includes("heavy rain")) {
    return "heavy_rain";
  }

  // 3. Explicit Mix of Sun & Passing Rain (ऊन-पाऊस / धूप-छांव)
  const isExplicitMix = cond.includes("ऊन") || cond.includes("धूप") || cond.includes("mix") || cond.includes("scattered");
  if (isExplicitMix) {
    return "mix_sun_rain";
  }

  // 4. Rain & Showers (High probability or sustained volume)
  if ((code != null && [51, 53, 61, 63, 81].includes(code)) || rain >= 1.2 || prob >= 65 || cond.includes("🌧") || cond.includes("पाऊस") || cond.includes("वर्षा")) {
    return "rain";
  }

  // 5. Light Passing Showers / Mix
  const hasRainSignal = rain > 0.1 || prob >= 30 || cond.includes("शिडकावा") || cond.includes("बौछार") || cond.includes("shower") || cond.includes("drizzle");
  if (hasRainSignal) {
    return "mix_sun_rain";
  }

  // 5. Fog / Mist
  if ((code != null && (code === 45 || code === 48)) || cond.includes("🌫") || cond.includes("धुके") || cond.includes("कोहरा") || cond.includes("fog") || cond.includes("mist")) {
    return "fog";
  }

  // 6. Windy (High air velocity with calm/dry conditions)
  if (wind >= 24 && rain < 0.5) {
    return "windy";
  }

  // 7. Overcast (Dense clouds, no rain)
  if (code === 3 || cond.includes("☁") || cond.includes("overcast") || cond.includes("घने बादल") || cond.includes("पूर्ण ढगाळ")) {
    return "overcast";
  }

  // 8. Partly Cloudy (Sun + soft clouds)
  if (code === 1 || code === 2 || cond.includes("⛅") || cond.includes("partly") || cond.includes("अंशतः") || cond.includes("आंशिक") || cond.includes("cloud")) {
    return "partly_cloudy";
  }

  // 9. Sunny & Clear
  if (code === 0 || cond.includes("☀️") || cond.includes("sunny") || cond.includes("clear") || cond.includes("निरभ्र") || cond.includes("साफ")) {
    return "sunny";
  }

  // Default fallback based on rain probability
  if (prob >= 40 || rain > 0) return "rain";
  return "partly_cloudy";
}

export function getLocalizedCondition(
  state: WeatherState,
  lang = "en",
  precipProb?: number | null,
  rainMm?: number | null
): string {
  const probStr = precipProb != null && precipProb > 0 ? ` (${Math.round(precipProb)}%)` : "";

  switch (state) {
    case "thunderstorm":
      return lang === "mr" ? `⛈️ वादळी पाऊस (विजांसह)${probStr}` : lang === "hi" ? `⛈️ आंधी-तूफान (मेघगर्जना)${probStr}` : `⛈️ Thunderstorm${probStr}`;
    case "heavy_rain":
      return lang === "mr" ? `🌧️ मुसळधार पाऊस${probStr}` : lang === "hi" ? `🌧️ भारी वर्षा${probStr}` : `🌧️ Heavy Rain${probStr}`;
    case "rain":
      return lang === "mr" ? `🌧️ पाऊस व शिडकावा${probStr}` : lang === "hi" ? `🌧️ वर्षा व बौछारें${probStr}` : `🌧️ Rain & Showers${probStr}`;
    case "mix_sun_rain":
      return lang === "mr" ? `🌦️ ऊन-पाऊस (हलका शिडकावा)${probStr}` : lang === "hi" ? `🌦️ धूप-छांव व बौछारें${probStr}` : `🌦️ Sun & Showers${probStr}`;
    case "overcast":
      return lang === "mr" ? "☁️ पूर्ण ढगाळ हवामान" : lang === "hi" ? "☁️ घने बादल (मेघाच्छादित)" : "☁️ Overcast Cloudy";
    case "partly_cloudy":
      return lang === "mr" ? "⛅ अंशतः ढगाळ" : lang === "hi" ? "⛅ आंशिक बादल" : "⛅ Partly Cloudy";
    case "sunny":
      return lang === "mr" ? "☀️ निरभ्र व स्वच्छ सूर्यप्रकाश" : lang === "hi" ? "☀️ साफ मौसम व धूप" : "☀️ Sunny & Clear";
    case "fog":
      return lang === "mr" ? "🌫️ दाट धुके" : lang === "hi" ? "🌫️ कोहरा व धुंध" : "🌫️ Fog & Mist";
    case "windy":
      return lang === "mr" ? "💨 जोरदार वारे" : lang === "hi" ? "💨 तेज हवाएं" : "💨 Windy & Breezy";
    default:
      return lang === "mr" ? "⛅ हवामान" : lang === "hi" ? "⛅ मौसम" : "⛅ Weather";
  }
}
