"use strict";

const failureText = {
  en: "I could not produce a reliable answer. Please try again with your crop and question.",
  hi: "विश्वसनीय उत्तर तैयार नहीं हो सका। कृपया फसल और प्रश्न के साथ फिर प्रयास करें।",
  mr: "विश्वसनीय उत्तर तयार करता आले नाही. कृपया पीक आणि प्रश्नासह पुन्हा प्रयत्न करा.",
};

function unavailableResponse(language, mode = "response_unavailable") {
  return { answer: failureText[language] || failureText.en, answer_clean: failureText[language] || failureText.en,
    language, status: "unavailable", mode, neural_used: false, grounded: false };
}

function localizedWeather(query, weather = {}, location = {}, language = "en") {
  const labels = {
    en: { title: "Weather forecast", city: "Please provide your city or district for a local weather forecast.", missing: "Weather data is currently unavailable.", rain: "Forecast rainfall", temp: "Temperature", tip: "Check local conditions and soil moisture before irrigation or spraying." },
    hi: { title: "मौसम पूर्वानुमान", city: "स्थानीय मौसम पूर्वानुमान के लिए अपना शहर या जिला बताएं।", missing: "मौसम डेटा अभी उपलब्ध नहीं है।", rain: "अनुमानित वर्षा", temp: "तापमान", tip: "सिंचाई या छिड़काव से पहले स्थानीय मौसम और मिट्टी की नमी जांचें।" },
    mr: { title: "हवामान अंदाज", city: "स्थानिक हवामान अंदाजासाठी आपले शहर किंवा जिल्हा सांगा.", missing: "हवामान माहिती सध्या उपलब्ध नाही.", rain: "अंदाजित पाऊस", temp: "तापमान", tip: "सिंचन किंवा फवारणीपूर्वी स्थानिक हवामान व मातीतील ओलावा तपासा." },
  }[language] || {};
  if (location.askCity || weather.askCity) return { language, kind: "weather", status: "needs_context", answer: labels.city, premium: { title: labels.title, direct_answer: labels.city, type: "weather" } };
  const days = Array.isArray(weather.days) ? weather.days : [];
  if (!days.length) return { ...unavailableResponse(language, "weather_unavailable"), kind: "weather", answer: labels.missing };
  const value = n => typeof n === "number" && Number.isFinite(n) ? n : "—";
  const rain = days.every(d => typeof d.precipitation === "number" && Number.isFinite(d.precipitation))
    ? days.reduce((sum, d) => sum + d.precipitation, 0) : null;
  const answer = `${weather.city || ""} — ${labels.title}\n${labels.rain}: ${value(rain)} mm\n\n` + days.map(d => `${d.date}: ${labels.temp} ${value(d.min_temp)}–${value(d.max_temp)} °C; ${labels.rain} ${value(d.precipitation)} mm`).join("\n");
  const condition = code => {
    if (code == null) return "—";
    const key = code === 0 ? 0 : code <= 3 ? 1 : code <= 48 ? 2 : code <= 67 ? 3 : code <= 77 ? 4 : code <= 82 ? 3 : 5;
    return ({ en: ["Clear", "Cloudy", "Fog", "Rain", "Snow", "Thunderstorm"], hi: ["साफ", "बादल", "कोहरा", "वर्षा", "बर्फ", "आंधी और वर्षा"], mr: ["निरभ्र", "ढगाळ", "धुके", "पाऊस", "बर्फ", "वादळी पाऊस"] }[language] || [])[key] || "—";
  };
  const forecast = { ...weather, days: days.map(day => ({...day, condition: condition(day.weathercode)})), current_condition: condition(weather.weathercode), total_rain_mm: rain, narrative: answer, farm_tip: labels.tip, provider: "Open-Meteo" };
  return { language, kind: "weather", answer, answer_clean: answer, mode: weather.cache_hit ? "weather_cache" : "weather_live", neural_used: false,
    sources: [{ title: "Open-Meteo weather forecast", url: "https://open-meteo.com/", publisher: "Open-Meteo", evidence_level: "provider_reference" }],
    premium: { title: `${weather.city || ""} — ${labels.title}`, direct_answer: answer, type: "weather_weekly", sections: [],
      meta: { mode: weather.cache_hit ? "weather_cache" : "weather_live", cache_hit: Boolean(weather.cache_hit), neural: false, forecast } } };
}

module.exports = { unavailableResponse, localizedWeather };
