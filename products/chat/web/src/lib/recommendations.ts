export interface ContextRecommendation {
  text: string;
  icon: string;
}

export function getContextRecommendations(
  userQuery: string,
  answerText: string,
  lang: "mr" | "hi" | "en" = "mr"
): ContextRecommendation[] {
  const combined = `${userQuery} ${answerText}`.toLowerCase();

  // 1. Weather / Rain / Forecast
  if (/हवामान|पाऊस|weather|rain|forecast|तापमान|आठवड/i.test(combined)) {
    if (lang === "hi") {
      return [
        { icon: "🌧", text: "क्या अगले ३ दिनों में तेज बारिश होगी?" },
        { icon: "🌱", text: "इस मौसम में कौन सा छिड़काव करना चाहिए?" },
        { icon: "💧", text: "सिंचाई कब रोकनी चाहिए?" },
      ];
    }
    if (lang === "en") {
      return [
        { icon: "🌧", text: "Will it rain heavily in the next 3 days?" },
        { icon: "🌱", text: "What spray is recommended in this weather?" },
        { icon: "💧", text: "Should I delay irrigation due to rain?" },
      ];
    }
    return [
      { icon: "🌧", text: "पुढील ३ दिवसांत मुसळधार पाऊस पडेल का?" },
      { icon: "🌱", text: "या हवामानात कोणती फवारणी करावी?" },
      { icon: "💧", text: "पावसामुळे पाणी देणे थांबवावे का?" },
    ];
  }

  // 2. Cotton / Bollworm / Pest
  if (/कापूस|अळी|बोंड|cotton|bollworm|pest|फवारणी|कीड/i.test(combined)) {
    if (lang === "hi") {
      return [
        { icon: "⏰", text: "छिड़काव का सही समय और सावधानी क्या है?" },
        { icon: "🍃", text: "जैविक या प्राकृतिक विकल्प क्या है?" },
        { icon: "💰", text: "प्रति एकड़ अनुमानित खर्च कितना आएगा?" },
      ];
    }
    if (lang === "en") {
      return [
        { icon: "⏰", text: "What is the best time for spraying?" },
        { icon: "🍃", text: "Are there organic pest control options?" },
        { icon: "💰", text: "What is the estimated cost per acre?" },
      ];
    }
    return [
      { icon: "⏰", text: "फवारणीची सर्वोत्तम वेळ व काळजी कोणती?" },
      { icon: "🍃", text: "जैविक कीटकनाशक पर्याय कोणता आहे?" },
      { icon: "💰", text: "प्रति एकर अंदाजे खर्च किती येईल?" },
    ];
  }

  // 3. Market Rates / APMC / Prices
  if (/बाजार|मंडी|भाव|apmc|price|rate|रुपये|क्विंटल/i.test(combined)) {
    if (lang === "hi") {
      return [
        { icon: "📈", text: "क्या अगले हफ्ते मंडी में भाव बढ़ेंगे?" },
        { icon: "🏢", text: "पास की अन्य मंडी के आज के भाव क्या हैं?" },
        { icon: "📦", text: "फसल भंडारण की सही विधि क्या है?" },
      ];
    }
    if (lang === "en") {
      return [
        { icon: "📈", text: "Will market prices increase next week?" },
        { icon: "🏢", text: "Compare with nearby APMC market rates?" },
        { icon: "📦", text: "Best storage practices for better price?" },
      ];
    }
    return [
      { icon: "📈", text: "पुढील आठवड्यात बाजारभाव वाढण्याची शक्यता आहे का?" },
      { icon: "🏢", text: "जवळच्या इतर बाजार समितीचे आजचे भाव सांगा" },
      { icon: "📦", text: "चांगल्या भावासाठी माल साठवणूक कशी करावी?" },
    ];
  }

  // 4. Schemes / Subsidies / Govt
  if (/योजना|अर्जना|सबसिडी|scheme|subsidy|नमो|शेतकरी|अनुदान/i.test(combined)) {
    if (lang === "hi") {
      return [
        { icon: "📄", text: "आवेदन के लिए कौन से दस्तावेज चाहिए?" },
        { icon: "🌐", text: "आधिकारिक वेबसाइट पर स्टेटस कैसे चेक करें?" },
        { icon: "💰", text: "अनुदान खाते में कब जमा होगा?" },
      ];
    }
    if (lang === "en") {
      return [
        { icon: "📄", text: "What documents are required to apply?" },
        { icon: "🌐", text: "How to track application status online?" },
        { icon: "💰", text: "When will the subsidy amount be credited?" },
      ];
    }
    return [
      { icon: "📄", text: "अर्जासाठी कोणती कागदपत्रे आवश्यक आहेत?" },
      { icon: "🌐", text: "ऑनलाइन अर्जाची स्थिती कशी तपासावी?" },
      { icon: "💰", text: "सबसिडीचे पैसे खात्यात कधी जमा होतील?" },
    ];
  }

  // 5. Fertilizer / Soil / NPK
  if (/खत|माती|npk|fertilizer|soil|युरिया|डीएपी/i.test(combined)) {
    if (lang === "hi") {
      return [
        { icon: "🧪", text: "मृदा परीक्षण रिपोर्ट कैसे समझें?" },
        { icon: "🌱", text: "जैविक खाद और कम्पोस्ट की मात्रा?" },
        { icon: "⚠️", text: "अधिक खाद के नुकसान से कैसे बचें?" },
      ];
    }
    if (lang === "en") {
      return [
        { icon: "🧪", text: "How to interpret soil test lab report?" },
        { icon: "🌱", text: "Recommended organic compost dosage?" },
        { icon: "⚠️", text: "How to prevent soil damage from over-fertilization?" },
      ];
    }
    return [
      { icon: "🧪", text: "माती परीक्षण रिपोर्ट कशी वाचावी?" },
      { icon: "🌱", text: "सेंद्रिय खत व कंपोस्टची योग्य मात्रा?" },
      { icon: "⚠️", text: "जास्त खतामुळे होणारे नुकसान कसे टाळावे?" },
    ];
  }

  // Default smart recommendations based on language
  if (lang === "hi") {
    return [
      { icon: "🔍", text: "इस फसल की देखरेख के और टिप्स बताएं" },
      { icon: "💊", text: "अनुशंसित दवा की प्रति एकड़ मात्रा?" },
      { icon: "💡", text: "लागत कम करने के मुख्य उपाय?" },
    ];
  }
  if (lang === "en") {
    return [
      { icon: "🔍", text: "Give more management tips for this crop" },
      { icon: "💊", text: "What is the per acre chemical dosage?" },
      { icon: "💡", text: "How to reduce overall farming cost?" },
    ];
  }
  return [
    { icon: "🔍", text: "या पिकाच्या व्यवस्थापनासाठी आणखी काही टीप सांगा" },
    { icon: "💊", text: "प्रति एकर औषधाची अचूक मात्रा किती?" },
    { icon: "💡", text: "शेतीचा एकूण खर्च कमी करण्याचे उपाय सांगा" },
  ];
}
