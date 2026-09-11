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

const labels = {
  en: {
    title: "Weather & Rainfall Forecast",
    cityPrompt: "Please provide your city or district for a local weather forecast.",
    missing: "Weather data is currently unavailable.",
    rain: "Forecast rainfall",
    temp: "Temperature",
    tempRange: "Temperature range",
    outlook: "Weekly weather outlook",
    tip: "Check local conditions and soil moisture before irrigation or spraying. Avoid foliar spray if rain is expected within 4–6 hours.",
    source: "Open-Meteo live meteorological feed (Asia/Kolkata).",
    colDate: "Date",
    colDay: "Day",
    colCondition: "Condition",
    colTemp: "High / Low",
    colRain: "Rain",
    advisory: "Farm Advisory",
  },
  hi: {
    title: "मौसम एवं वर्षा पूर्वानुमान",
    cityPrompt: "स्थानीय मौसम पूर्वानुमान के लिए अपना शहर या जिला बताएं।",
    missing: "मौसम डेटा अभी उपलब्ध नहीं है।",
    rain: "अनुमानित वर्षा",
    temp: "तापमान",
    tempRange: "तापमान सीमा",
    outlook: "साप्ताहिक मौसम दृष्टिकोण",
    tip: "सिंचाई या कीटनाशक छिड़काव से पहले स्थानीय मौसम और मिट्टी की नमी जांचें। वर्षा की संभावना पर छिड़काव स्थगित करें।",
    source: "Open-Meteo लाइव मौसम डेटा (Asia/Kolkata)।",
    colDate: "दिनांक",
    colDay: "दिन",
    colCondition: "मौसम",
    colTemp: "अधिकतम / न्यूनतम",
    colRain: "वर्षा",
    advisory: "कृषि सलाह",
  },
  mr: {
    title: "हवामान व पाऊस अंदाज",
    cityPrompt: "स्थानिक हवामान अंदाजासाठी आपले शहर किंवा जिल्हा सांगा.",
    missing: "हवामान माहिती सध्या उपलब्ध नाही.",
    rain: "अंदाजित पाऊस",
    temp: "तापमान",
    tempRange: "तापमान मर्यादा",
    outlook: "साप्ताहिक अंदाज दृष्टिक्षेप",
    tip: "सिंचन किंवा फवारणीपूर्वी स्थानिक हवामान व मातीतील ओलावा तपासा. पाऊस अपेक्षित असल्यास फवारणी टाळावी किंवा स्टिकर वापरावे.",
    source: "Open-Meteo लाइव्ह हवामान डेटा (Asia/Kolkata).",
    colDate: "दिनांक",
    colDay: "वार",
    colCondition: "हवामान",
    colTemp: "कमाल / किमान",
    colRain: "पाऊस",
    advisory: "कृषी सल्ला",
  },
};

const CITY_MAP = {
  en: {
    "पुणे": "Pune", "मुंबई": "Mumbai", "नागपूर": "Nagpur", "नाशिक": "Nashik",
    "छत्रपती संभाजीनगर": "Chhatrapati Sambhajinagar", "संभाजीनगर": "Chhatrapati Sambhajinagar",
    "कोल्हापूर": "Kolhapur", "सोलापूर": "Solapur", "सातारा": "Satara", "सांगली": "Sangli",
    "लातूर": "Latur", "नांदेड": "Nanded", "जळगाव": "Jalgaon", "अकोला": "Akola",
    "रत्नागिरी": "Ratnagiri", "अमरावती": "Amravati", "धुळे": "Dhule", "अहिल्यानगर": "Ahilyanagar",
    "बीड": "Beed", "जालना": "Jalna", "चंद्रपूर": "Chandrapur"
  },
  mr: {
    "Pune": "पुणे", "Mumbai": "मुंबई", "Nagpur": "नागपूर", "Nashik": "नाशिक",
    "Chhatrapati Sambhajinagar": "छत्रपती संभाजीनगर", "Aurangabad": "छत्रपती संभाजीनगर",
    "Kolhapur": "कोल्हापूर", "Solapur": "सोलापूर", "Satara": "सातारा", "Sangli": "सांगली",
    "Latur": "लातूर", "Nanded": "नांदेड", "Jalgaon": "जळगाव", "Akola": "अकोला",
    "Ratnagiri": "रत्नागिरी", "Amravati": "अमरावती", "Dhule": "धुळे", "Ahilyanagar": "अहिल्यानगर",
    "Ahmednagar": "अहिल्यानगर", "Beed": "बीड", "Jalna": "जालना", "Chandrapur": "चंद्रपूर"
  },
  hi: {
    "Pune": "पुणे", "Mumbai": "मुंबई", "Nagpur": "नागपूर", "Nashik": "नाशिक",
    "Chhatrapati Sambhajinagar": "छत्रपती संभाजीनगर", "Aurangabad": "छत्रपती संभाजीनगर",
    "Kolhapur": "कोल्हापूर", "Solapur": "सोलापूर", "Satara": "सातारा", "Sangli": "सांगली",
    "Latur": "लातूर", "Nanded": "नांदेड", "Jalgaon": "जळगाव", "Akola": "अकोला",
    "Ratnagiri": "रत्नागिरी", "Amravati": "अमरावती", "Dhule": "धुळे", "Ahilyanagar": "अहिल्यानगर",
    "Ahmednagar": "अहिल्यानगर", "Beed": "बीड", "Jalna": "जालना", "Chandrapur": "चंद्रपूर"
  },
};

const DAY_LABELS = {
  en: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
  hi: ["रवि", "सोम", "मंगल", "बुध", "गुरु", "शुक्र", "शनि"],
  mr: ["रवि", "सोम", "मंगळ", "बुध", "गुरु", "शुक्र", "शनि"],
};

const MONTH_NAMES = {
  en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  hi: ["जन", "फर", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अग", "सितं", "अक्तू", "नवं", "दिसं"],
  mr: ["जाने", "फेब्रु", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑग", "सप्टें", "ऑक्टो", "नोव्हें", "डिसें"],
};

function formatDay(isoStr, lang) {
  if (!isoStr) return { dateStr: "—", dayName: "—" };
  try {
    const parts = String(isoStr).split("-");
    const d = new Date(isoStr + "T12:00:00");
    const dayIdx = d.getDay();
    const dayNum = parts[2] ? parseInt(parts[2], 10) : d.getDate();
    const monthNum = parts[1] ? parseInt(parts[1], 10) - 1 : d.getMonth();
    const mName = (MONTH_NAMES[lang] || MONTH_NAMES.en)[monthNum] || parts[1];
    const dName = (DAY_LABELS[lang] || DAY_LABELS.en)[dayIdx] || "";
    return { dateStr: `${dayNum} ${mName}`, dayName: dName };
  } catch {
    return { dateStr: String(isoStr), dayName: "" };
  }
}

function localizedWeather(query, weather = {}, location = {}, language = "en") {
  const l = labels[language] || labels.en;
  if (location.askCity || weather.askCity) {
    return {
      language,
      kind: "weather",
      status: "needs_context",
      answer: l.cityPrompt,
      premium: { title: l.title, direct_answer: l.cityPrompt, type: "weather" }
    };
  }

  const days = Array.isArray(weather.days) ? weather.days : [];
  if (!days.length) {
    return { ...unavailableResponse(language, "weather_unavailable"), kind: "weather", answer: l.missing };
  }

  const rawCity = String(weather.city || location.city || "").trim();
  const localizedCity = (CITY_MAP[language] && CITY_MAP[language][rawCity]) || rawCity || (language === "en" ? "Pune" : "पुणे");

  const value = n => typeof n === "number" && Number.isFinite(n) ? n : "—";
  const rain = days.every(d => typeof d.precipitation === "number" && Number.isFinite(d.precipitation))
    ? Number(days.reduce((sum, d) => sum + d.precipitation, 0).toFixed(1)) : null;

  let minTemp = Infinity;
  let maxTemp = -Infinity;
  for (const d of days) {
    if (typeof d.min_temp === "number" && d.min_temp < minTemp) minTemp = d.min_temp;
    if (typeof d.max_temp === "number" && d.max_temp > maxTemp) maxTemp = d.max_temp;
  }
  const minTempStr = minTemp !== Infinity ? `${minTemp}` : "—";
  const maxTempStr = maxTemp !== -Infinity ? `${maxTemp}` : "—";

  const condition = (code, rainMm = null, precipProb = null) => {
    const r = typeof rainMm === "number" ? rainMm : 0;
    const p = typeof precipProb === "number" ? precipProb : 0;

    // 1. Thunderstorm / squall
    if (code != null && code >= 95) {
      return ({
        en: "⛈️ Thunderstorm",
        hi: "⛈️ आंधी-तूफान",
        mr: "⛈️ वादळी पाऊस"
      }[language] || "⛈️ Thunderstorm");
    }

    // 2. Heavy Rain
    if ((code != null && [55, 65, 82].includes(code)) || r >= 5.0 || (p >= 80 && r >= 3.0)) {
      return ({
        en: "🌧️ Heavy Rain",
        hi: "🌧️ भारी बारिश",
        mr: "🌧️ मुसळधार पाऊस"
      }[language] || "🌧️ Heavy Rain");
    }

    // 3. Rain & Showers
    if ((code != null && [61, 63, 65, 80, 81, 82].includes(code) && (r >= 0.6 || p >= 60)) || r >= 1.5 || (r >= 1.0 && p >= 65)) {
      return ({
        en: "🌧️ Rain & Showers",
        hi: "🌧️ वर्षा / बौछारें",
        mr: "🌧️ पाऊस / शिडकावा"
      }[language] || "🌧️ Rain & Showers");
    }

    // 4. Mix of Sun & Passing Showers (धूप-छांव व बौछारें / ऊन-पाऊस)
    if ((r >= 0.4 && r < 1.5) || ((code === 51 || code === 53) && (r >= 0.4 || p >= 50))) {
      return ({
        en: "🌦️ Sun & Showers",
        hi: "🌦️ धूप-छांव व बौछारें",
        mr: "🌦️ ऊन-पाऊस (शिडकावा)"
      }[language] || "🌦️ Sun & Showers");
    }

    // 5. Snow
    if (code != null && code >= 71 && code <= 77) {
      return ({
        en: "❄️ Snow",
        hi: "❄️ बर्फ",
        mr: "❄️ बर्फ"
      }[language] || "❄️ Snow");
    }

    // 6. Fog
    if (code != null && (code === 45 || code === 48)) {
      return ({
        en: "🌫️ Foggy",
        hi: "🌫️ कोहरा",
        mr: "🌫️ धुके"
      }[language] || "🌫️ Foggy");
    }

    // 7. Overcast
    if (code === 3) {
      return ({
        en: "☁️ Overcast",
        hi: "☁️ घने बादल",
        mr: "☁️ पूर्ण ढगाळ"
      }[language] || "☁️ Overcast");
    }

    // 8. Partly Cloudy
    if (code === 1 || code === 2) {
      return ({
        en: "⛅ Partly Cloudy",
        hi: "⛅ आंशिक बादल",
        mr: "⛅ अंशतः ढगाळ"
      }[language] || "⛅ Partly Cloudy");
    }

    // 9. Clear
    if (code === 0) {
      return ({
        en: "☀️ Clear",
        hi: "☀️ साफ धूप",
        mr: "☀️ निरभ्र व स्वच्छ"
      }[language] || "☀️ Clear");
    }

    return ({
      en: "🌤️ Clear",
      hi: "🌤️ साफ",
      mr: "🌤️ स्वच्छ"
    }[language] || "🌤️ Clear");
  };

  // Concise agricultural weather narrative for WeatherCard widget
  let narrative = "";
  if (language === "mr") {
    narrative = `आगामी ७ दिवसांत एकूण ~${value(rain)} मिमी पावसाचा अंदाज आहे. कमाल तापमान ${maxTempStr}°C तर किमान ${minTempStr}°C दरम्यान राहील. ${l.tip}`;
  } else if (language === "hi") {
    narrative = `अगले ७ दिनों में कुल ~${value(rain)} मिमी बारिश का अनुमान है। अधिकतम तापमान ${maxTempStr}°C तथा न्यूनतम ${minTempStr}°C के बीच रहेगा। ${l.tip}`;
  } else {
    narrative = `Over the next 7 days, ~${value(rain)} mm total rainfall is expected. Temperatures will range from ${minTempStr}°C to ${maxTempStr}°C. ${l.tip}`;
  }

  // Full clean Markdown response for chat stream, screen readers and exports
  const tableRows = days.map(d => {
    const { dateStr, dayName } = formatDay(d.date, language);
    const cond = condition(d.weathercode, d.precipitation, d.precip_prob);
    const tRange = `${value(d.max_temp)}°C / ${value(d.min_temp)}°C`;
    const rVal = d.precipitation != null ? `${value(d.precipitation)} mm` : "—";
    const probVal = d.precip_prob != null ? ` (${d.precip_prob}%)` : "";
    return `| **${dateStr}** | ${dayName} | ${cond} | ${tRange} | ${rVal}${probVal} |`;
  }).join("\n");

  const answer = `### ⛅ **${localizedCity} — ${l.title}**\n\n` +
    `• **${l.rain}:** ${value(rain)} mm\n` +
    `• **${l.tempRange}:** ${minTempStr}°C – ${maxTempStr}°C\n` +
    `• **${l.outlook}:** ${narrative}\n\n` +
    `| ${l.colDate} | ${l.colDay} | ${l.colCondition} | ${l.colTemp} | ${l.colRain} |\n` +
    `| :--- | :---: | :---: | :---: | :---: |\n` +
    `${tableRows}\n\n` +
    `🌾 **${l.advisory}:** ${l.tip}\n\n` +
    `---\n📌 **${l.source}**`;

  const d0 = days[0] || {};
  const isDay = weather.is_day != null ? weather.is_day : 1;
  const curCode = weather.weathercode ?? d0.weathercode ?? 0;
  const curRain = weather.precip_today_mm ?? 0;
  const curProb = weather.precip_prob_today ?? 10;

  let currentCondStr;
  if (curRain === 0 && curProb <= 35) {
    if (curCode === 3) {
      currentCondStr = { en: "☁️ Overcast", hi: "☁️ घने बादल", mr: "☁️ पूर्ण ढगाळ" }[language] || "☁️ Overcast";
    } else if (curCode === 1 || curCode === 2) {
      currentCondStr = { en: "⛅ Partly Cloudy", hi: "⛅ आंशिक बादल", mr: "⛅ अंशतः ढगाळ" }[language] || "⛅ Partly Cloudy";
    } else if (curCode === 0) {
      currentCondStr = isDay
        ? ({ en: "☀️ Clear", hi: "☀️ साफ धूप", mr: "☀️ निरभ्र व स्वच्छ" }[language] || "☀️ Clear")
        : ({ en: "🌙 Clear Sky", hi: "🌙 साफ रात", mr: "🌙 निरभ्र रात्र" }[language] || "🌙 Clear Sky");
    } else {
      currentCondStr = { en: "☁️ Cloudy", hi: "☁️ बादल", mr: "☁️ ढगाळ" }[language] || "☁️ Cloudy";
    }
  } else {
    currentCondStr = condition(curCode, curRain, curProb);
  }

  const forecast = {
    ...weather,
    city: localizedCity,
    days: days.map(day => ({...day, condition: condition(day.weathercode, day.precipitation, day.precip_prob)})),
    current_condition: currentCondStr,
    total_rain_mm: rain,
    narrative,
    farm_tip: l.tip,
    provider: "Open-Meteo"
  };

  return {
    language,
    kind: "weather",
    answer,
    answer_clean: answer,
    mode: weather.cache_hit ? "weather_cache" : "weather_live",
    neural_used: false,
    sources: [{ title: "Open-Meteo weather forecast", url: "https://open-meteo.com/", publisher: "Open-Meteo", evidence_level: "provider_reference" }],
    premium: {
      title: `${localizedCity} — ${l.title}`,
      direct_answer: answer,
      type: "weather_weekly",
      sections: [],
      meta: {
        mode: weather.cache_hit ? "weather_cache" : "weather_live",
        cache_hit: Boolean(weather.cache_hit),
        neural: false,
        forecast,
      }
    }
  };
}

module.exports = { unavailableResponse, localizedWeather };
