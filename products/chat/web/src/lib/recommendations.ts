export interface ContextRecommendation {
  text: string;
  icon: string;
}

export type LangCode = "mr" | "hi" | "en";

// ─── 1. CONFIGURATION DATABASE ───────────────────────────────────────
// To add a new context, just add a new object to this array.
const CONTEXT_CONFIG = [
  {
    id: "safety_alert",
    // High priority: Safety first
    keywords: ["धोका", "सावधान", "warning", "danger", "toxic", "poison", "ppe", "सुरक्षा", "विषारी"],
    prompts: {
      mr: [
        { icon: "🛡️", text: "फवारणी करताना कोणती सुरक्षा उपकरणे (PPE) वापरावी?" },
        { icon: "⚠️", text: "औषधाचा शिंपडण करताना घ्यायची काळजी काय?" },
        { icon: "🚑", text: "विषबाधा झाल्यास तात्काळ काय उपचार करावे?" },
      ],
      hi: [
        { icon: "🛡️", text: "छिड़काव करते समय कौन से सुरक्षा उपकरण (PPE) पहनें?" },
        { icon: "⚠️", text: "दवाई का छिड़काव करते समय क्या सावधानी बरतें?" },
        { icon: "🚑", text: "विषाक्तता (Poisoning) होने पर प्राथमिक उपचार क्या है?" },
      ],
      en: [
        { icon: "🛡️", text: "What PPE kit is required for this spray?" },
        { icon: "⚠️", text: "Safety precautions while handling this chemical?" },
        { icon: "🚑", text: "First aid measures in case of accidental exposure?" },
      ],
    },
  },
  {
    id: "weather_rain",
    keywords: ["हवामान", "पाऊस", "weather", "rain", "forecast", "तापमान", "आठवडा", "मौसम", "बारिश", "barish"],
    prompts: {
      mr: [
        { icon: "🌧️", text: "पुढील ३ दिवसांत मुसळधार पाऊस पडेल का?" },
        { icon: "🌱", text: "या हवामानात कोणती फवारणी करावी?" },
        { icon: "💧", text: "पावसामुळे पाणी देणे थांबवावे का?" },
      ],
      hi: [
        { icon: "🌧️", text: "क्या अगले ३ दिनों में तेज बारिश होगी?" },
        { icon: "🌱", text: "इस मौसम में कौन सा छिड़काव करना चाहिए?" },
        { icon: "💧", text: "सिंचाई कब रोकनी चाहिए?" },
      ],
      en: [
        { icon: "🌧️", text: "Is heavy rain expected in the next 3 days?" },
        { icon: "🌱", text: "What spray is recommended in this weather?" },
        { icon: "💧", text: "Should I delay irrigation due to rain?" },
      ],
    },
  },
  {
    id: "pest_disease",
    keywords: ["कीड", "रोग", "pest", "disease", "fungus", "virus", "बोंड", "अळी", "भुरी", "करपा", "मोझॅक", "whitefly", "thrips", "borer", "फवारणी", "spray", "छिड़काव", "दवाई", "औषध"],
    prompts: {
      mr: [
        { icon: "⏰", text: "फवारणीची सर्वोत्तम वेळ व कोणती काळजी घ्यावी?" },
        { icon: "🍃", text: "जैविक किंवा सेंद्रिय कीटकनाशक पर्याय कोणता आहे?" },
        { icon: "💰", text: "प्रति एकर अंदाजे फवारणी खर्च किती येईल?" },
      ],
      hi: [
        { icon: "⏰", text: "छिड़काव का सही समय और सावधानी क्या है?" },
        { icon: "🍃", text: "जैविक या प्राकृतिक विकल्प क्या है?" },
        { icon: "💰", text: "प्रति एकड़ अनुमानित खर्च कितना आएगा?" },
      ],
      en: [
        { icon: "⏰", text: "What is the best time for spraying?" },
        { icon: "🍃", text: "Are there organic pest control options?" },
        { icon: "💰", text: "What is the estimated cost per acre?" },
      ],
    },
  },
  {
    id: "market_price",
    keywords: ["बाजार", "भाव", "market", "price", "rate", "mandi", "apmc", "क्विंटल", "quintal", "मंडी", "bhav"],
    prompts: {
      mr: [
        { icon: "📈", text: "पुढील आठवड्यात बाजारभाव वाढण्याची शक्यता आहे का?" },
        { icon: "🏢", text: "जवळच्या इतर बाजार समितीचे आजचे भाव सांगा" },
        { icon: "📦", text: "चांगल्या भावासाठी माल साठवणूक कशी करावी?" },
      ],
      hi: [
        { icon: "📈", text: "क्या अगले हफ्ते मंडी में भाव बढ़ेंगे?" },
        { icon: "🏢", text: "पास की अन्य मंडी के आज के भाव क्या हैं?" },
        { icon: "📦", text: "फसल भंडारण की सही विधि क्या है?" },
      ],
      en: [
        { icon: "📈", text: "Will market prices increase next week?" },
        { icon: "🏢", text: "Compare with nearby APMC market rates?" },
        { icon: "📦", text: "Best storage practices for better price?" },
      ],
    },
  },
  {
    id: "scheme_subsidy",
    keywords: ["योजना", "scheme", "subsidy", "अनुदान", "pm kisan", "नमो", "mahadbt", "loan", "कर्ज", "kisan credit card", "kcc"],
    prompts: {
      mr: [
        { icon: "📄", text: "अर्जासाठी कोणती कागदपत्रे आवश्यक आहेत?" },
        { icon: "🌐", text: "ऑनलाइन अर्जाची स्थिती कशी तपासावी?" },
        { icon: "💰", text: "सबसिडीचे पैसे खात्यात कधी जमा होतील?" },
      ],
      hi: [
        { icon: "📄", text: "आवेदन के लिए कौन से दस्तावेज चाहिए?" },
        { icon: "🌐", text: "आधिकारिक वेबसाइट पर स्टेटस कैसे चेक करें?" },
        { icon: "💰", text: "अनुदान खाते में कब जमा होगा?" },
      ],
      en: [
        { icon: "📄", text: "What documents are required to apply?" },
        { icon: "🌐", text: "How to track application status online?" },
        { icon: "💰", text: "When will the subsidy amount be credited?" },
      ],
    },
  },
  {
    id: "fertilizer_soil",
    keywords: ["खत", "fertilizer", "npk", "urea", "dap", "soil", "माती", "compost", "कंपोस्ट", "खाद", "urvarak"],
    prompts: {
      mr: [
        { icon: "🧪", text: "माती परीक्षण रिपोर्ट कशी वाचावी?" },
        { icon: "🌱", text: "सेंद्रिय खत व कंपोस्टची योग्य मात्रा?" },
        { icon: "⚠️", text: "जास्त खतामुळे होणारे नुकसान कसे टाळावे?" },
      ],
      hi: [
        { icon: "🧪", text: "मृदा परीक्षण रिपोर्ट कैसे समझें?" },
        { icon: "🌱", text: "जैविक खाद और कम्पोस्ट की मात्रा?" },
        { icon: "⚠️", text: "अधिक खाद के नुकसान से कैसे बचें?" },
      ],
      en: [
        { icon: "🧪", text: "How to interpret soil test lab report?" },
        { icon: "🌱", text: "Recommended organic compost dosage?" },
        { icon: "⚠️", text: "How to prevent soil damage from over-fertilization?" },
      ],
    },
  },
  {
    id: "sowing_planting", // NEW: Critical for season start
    keywords: ["पेरणी", "sowing", "बियाणे", "seed", "laavni", "लावणी", "rope", "बुवाई", "beej", "variety", "वाण"],
    prompts: {
      mr: [
        { icon: "🌱", text: "या पिकाच्या सुधारित वाणांची माहिती सांगा" },
        { icon: "🧪", text: "बियाणे प्रक्रिया (Seed Treatment) कशी करावी?" },
        { icon: "📏", text: "लावणीचे योग्य अंतर व पद्धत काय आहे?" },
      ],
      hi: [
        { icon: "🌱", text: "इस फसल की उन्नत किस्में कौन सी हैं?" },
        { icon: "🧪", text: "बीज उपचार (Seed Treatment) कैसे करें?" },
        { icon: "📏", text: "बुवाई/रोपाई की सही दूरी और विधि क्या है?" },
      ],
      en: [
        { icon: "🌱", text: "What are the high-yielding varieties for this crop?" },
        { icon: "🧪", text: "How to perform seed treatment before sowing?" },
        { icon: "📏", text: "What is the recommended spacing and planting method?" },
      ],
    },
  },
  {
    id: "irrigation_water", // NEW: Distinct from weather
    keywords: ["सिंचन", "irrigation", "water", "drip", "ठिबक", "पाणी", "sinchai", "pani", "sprinkler"],
    prompts: {
      mr: [
        { icon: "💧", text: "ठिबक सिंचनाचे नियोजन कसे करावे?" },
        { icon: "⚠️", text: "पाण्याचा ताण पडल्यास काय करावे?" },
        { icon: "🌾", text: "या पिकासाठी पाण्याच्या मोक्याच्या अवस्था कोणत्या?" },
      ],
      hi: [
        { icon: "💧", text: "ड्रिप सिंचन (Drip Irrigation) का शेड्यूल क्या है?" },
        { icon: "⚠️", text: "पानी की कमी (Water Stress) होने पर क्या करें?" },
        { icon: "🌾", text: "सिंचाई के लिए सबसे महत्वपूर्ण अवस्थाएं कौन सी हैं?" },
      ],
      en: [
        { icon: "💧", text: "What is the drip irrigation schedule?" },
        { icon: "⚠️", text: "How to manage crop during water stress?" },
        { icon: "🌾", text: "What are the critical growth stages for irrigation?" },
      ],
    },
  },
];

// ─── 2. MAIN FUNCTION ────────────────────────────────────────────────
export function getContextRecommendations(
  userQuery: string,
  answerText: string,
  lang: LangCode = "mr"
): ContextRecommendation[] {
  // Safety check for empty inputs
  const combined = `${userQuery || ""} ${answerText || ""}`.toLowerCase();

  // 1. Iterate through config to find the first match
  for (const context of CONTEXT_CONFIG) {
    // Check if ANY keyword from the context exists in the combined text
    const isMatch = context.keywords.some((keyword) => combined.includes(keyword.toLowerCase()));

    if (isMatch) {
      return context.prompts[lang] || context.prompts["mr"]; // Fallback to Marathi if lang missing
    }
  }

  // 2. Default Fallback (General Crop Management)
  const defaultPrompts: Record<LangCode, ContextRecommendation[]> = {
    mr: [
      { icon: "🔍", text: "या पिकाच्या व्यवस्थापनासाठी आणखी काही टीप सांगा" },
      { icon: "💊", text: "प्रति एकर औषधाची अचूक मात्रा किती?" },
      { icon: "💡", text: "शेतीचा एकूण खर्च कमी करण्याचे उपाय सांगा" },
    ],
    hi: [
      { icon: "🔍", text: "इस फसल की देखरेख के और टिप्स बताएं" },
      { icon: "💊", text: "अनुशंसित दवा की प्रति एकड़ मात्रा?" },
      { icon: "💡", text: "लागत कम करने के मुख्य उपाय?" },
    ],
    en: [
      { icon: "🔍", text: "Give more management tips for this crop" },
      { icon: "💊", text: "What is the per acre chemical dosage?" },
      { icon: "💡", text: "How to reduce overall farming cost?" },
    ],
  };

  return defaultPrompts[lang];
}