export interface ContextRecommendation {
  text: string;
  icon: string;
  image?: string;
}

export type LangCode = "mr" | "hi" | "en";

// ─── 1. CONFIGURATION DATABASE ───────────────────────────────────────
// Context configuration with real image previews for crop disease topics
const CONTEXT_CONFIG: Array<{
  id: string;
  keywords: string[];
  prompts: Record<LangCode, ContextRecommendation[]>;
}> = [
  {
    id: "safety_alert",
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
    id: "tomato_crop",
    keywords: ["टोमॅटो", "टमाटर", "tomato", "करपा", "फळकुज"],
    prompts: {
      mr: [
        { icon: "🍅", image: "/assets/crops_stagewise-disease/tomato_blight.webp", text: "टोमॅटो पिकावरील करपा आणि फळकुज रोगावर प्रभावी फवारणी औषध कोणते?" },
        { icon: "🌿", text: "टोमॅटो फळधारणा वाढवण्यासाठी काय फवारावे?" },
        { icon: "💧", text: "टोमॅटोसाठी ठिबक सिंचन कसे करावे?" },
      ],
      hi: [
        { icon: "🍅", image: "/assets/crops_stagewise-disease/tomato_blight.webp", text: "टमाटर में झुलसा और फल सड़न रोग के लिए सबसे अच्छा फफूंदनाशक कौन सा है?" },
        { icon: "🌿", text: "टमाटर में फल वृद्धि और फूल झड़ने से रोकने का उपाय?" },
        { icon: "💧", text: "टमाटर में ड्रिप सिंचाई का सही समय?" },
      ],
      en: [
        { icon: "🍅", image: "/assets/crops_stagewise-disease/tomato_blight.webp", text: "What is the best fungicide spray for tomato early and late blight?" },
        { icon: "🌿", text: "How to prevent flower and fruit drop in tomato?" },
        { icon: "💧", text: "What is the drip schedule for tomato crop?" },
      ],
    },
  },
  {
    id: "cotton_crop",
    keywords: ["कापूस", "कापस", "cotton", "बोंड", "पातेगळ"],
    prompts: {
      mr: [
        { icon: "🐛", image: "/assets/crops_stagewise-disease/cotton_bollworm.webp", text: "कापूस बोंड अळी नियंत्रणासाठी सर्वोत्तम फवारणी डोस कोणता?" },
        { icon: "🌿", text: "कापसातील पातेगळ आणि फुलगळ रोखण्यासाठी कोणती फवारणी करावी?" },
        { icon: "💧", text: "उन्हाळ्यात कापसाला ठिबक किती तास चालवावे?" },
      ],
      hi: [
        { icon: "🐛", image: "/assets/crops_stagewise-disease/cotton_bollworm.webp", text: "कपास में गुलाबी इल्ली के लिए सबसे असरदार दवा कौन सी है?" },
        { icon: "🌿", text: "कपास में कलियां झड़ने से रोकने के लिए क्या करें?" },
        { icon: "💧", text: "कपास में ड्रिप सिंचाई का सही समय क्या है?" },
      ],
      en: [
        { icon: "🐛", image: "/assets/crops_stagewise-disease/cotton_bollworm.webp", text: "What is the best spray for cotton pink bollworm?" },
        { icon: "🌿", text: "How to prevent square and flower drop in cotton?" },
        { icon: "💧", text: "What is the drip irrigation schedule for cotton?" },
      ],
    },
  },
  {
    id: "soybean_crop",
    keywords: ["सोयाबीन", "सोयाबिन", "soybean", "मोझॅक", "चक्रीभुंगा"],
    prompts: {
      mr: [
        { icon: "🌿", image: "/assets/crops_stagewise-disease/soybean_mosaic.webp", text: "सोयाबीनवरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?" },
        { icon: "🐛", text: "सोयाबीन खोडमाशी व चक्रीभुंगा नियंत्रणासाठी काय फवारावे?" },
        { icon: "🌱", text: "सोयाबीन शेंगा भरताना ००:५२:३४ चा डोस कसा द्यावा?" },
      ],
      hi: [
        { icon: "🌿", image: "/assets/crops_stagewise-disease/soybean_mosaic.webp", text: "सोयाबीन में पीला मोज़ेक और सफेद मक्खी की रोकथाम कैसे करें?" },
        { icon: "🐛", text: "सोयाबीन में गर्डल बीटल और तना मक्खी का स्प्रे बताएं" },
        { icon: "🌱", text: "सोयाबीन में दाना भरते समय 00:52:34 का डोज?" },
      ],
      en: [
        { icon: "🌿", image: "/assets/crops_stagewise-disease/soybean_mosaic.webp", text: "How to control yellow mosaic virus and whitefly in soybean?" },
        { icon: "🐛", text: "What is the spray for girdle beetle and stem fly in soybean?" },
        { icon: "🌱", text: "How to apply 00:52:34 during soybean pod filling?" },
      ],
    },
  },
  {
    id: "chilli_crop",
    keywords: ["मिरची", "मिर्च", "chilli", "चुरडा", "मुरडा", "बोकड्या"],
    prompts: {
      mr: [
        { icon: "🌶️", image: "/assets/crops_stagewise-disease/chilli_curl.webp", text: "मिरचीवरील चुरडा-मुरडा (बोकड्या) रोग आणि थ्रिप्स नियंत्रणासाठी काय फवारावे?" },
        { icon: "🍃", text: "मिरचीतील फुले वाढवण्यासाठी आणि फळगळ थांबवण्यासाठी काय करावे?" },
        { icon: "💧", text: "मिरची पिकाला ठिबक सिंचन पाणी व्यवस्थापन सांगा" },
      ],
      hi: [
        { icon: "🌶️", image: "/assets/crops_stagewise-disease/chilli_curl.webp", text: "मिर्च में पत्ता मरोड़ (मुरड़ा) और थ्रिप्स कीट के लिए क्या स्प्रे करें?" },
        { icon: "🍃", text: "मिर्च में अधिक फूल-फल के लिए क्या छिड़काव करें?" },
        { icon: "💧", text: "मिर्च में सिंचाई प्रबंधन की सही विधि?" },
      ],
      en: [
        { icon: "🌶️", image: "/assets/crops_stagewise-disease/chilli_curl.webp", text: "How to control leaf curl virus, thrips, and mites in chilli crops?" },
        { icon: "🍃", text: "How to boost flowering and reduce flower drop in chilli?" },
        { icon: "💧", text: "What is the irrigation schedule for chilli?" },
      ],
    },
  },
  {
    id: "pomegranate_crop",
    keywords: ["डाळिंब", "अनार", "pomegranate", "तेल्या"],
    prompts: {
      mr: [
        { icon: "🍎", image: "/assets/crops_stagewise-disease/pomegranate_blight.webp", text: "डाळिंबावरील तेल्या रोगाचा प्रादुर्भाव रोखण्यासाठी कोणती औषधे फवारावीत?" },
        { icon: "✨", text: "डाळिंब फळांचा आकार आणि चकाकी वाढवण्यासाठी काय फवारावे?" },
        { icon: "🛡️", text: "डाळिंब बागेत बोर्डो मिश्रणाचा वापर कसा करावा?" },
      ],
      hi: [
        { icon: "🍎", image: "/assets/crops_stagewise-disease/pomegranate_blight.webp", text: "अनार में तेलीया (बैक्टीरियल ब्लाइट) रोग नियंत्रण के लिए क्या उपाय करें?" },
        { icon: "✨", text: "अनार में फलों की चमक और साइज बढ़ाने का स्प्रे?" },
        { icon: "🛡️", text: "अनार में बोर्डो मिश्रण का उपयोग कैसे करें?" },
      ],
      en: [
        { icon: "🍎", image: "/assets/crops_stagewise-disease/pomegranate_blight.webp", text: "How to manage bacterial blight (Telya) disease in pomegranate orchards?" },
        { icon: "✨", text: "How to improve pomegranate fruit size and shine?" },
        { icon: "🛡️", text: "How to apply Bordeaux mixture in pomegranate orchards?" },
      ],
    },
  },
  {
    id: "sugarcane_crop",
    keywords: ["ऊस", "गन्ना", "sugarcane", "कांडी", "खोडकीड"],
    prompts: {
      mr: [
        { icon: "🌾", image: "/assets/crops_stagewise-disease/sugarcane_borer.webp", text: "उसातील पोंगा कीड आणि खोडकिडीवर प्रभावी उपाय व फवारणी कोणती?" },
        { icon: "🌾", text: "उसाला जोमदार फुटवे येण्यासाठी आणि कांडी जाडी वाढवण्यासाठी खत व्यवस्थापन?" },
        { icon: "💧", text: "ऊस पिकाला पाणी किती दिवसांनी द्यावे चिकण मातीत?" },
      ],
      hi: [
        { icon: "🌾", image: "/assets/crops_stagewise-disease/sugarcane_borer.webp", text: "गन्ने में कंसुआ (तना छेदक) कीट का असरदार नियंत्रण कैसे करें?" },
        { icon: "🌾", text: "गन्ने में अधिक कल्ले और मोटाई के लिए क्या खाद दें?" },
        { icon: "💧", text: "गन्ने में भारी मिट्टी में कितने दिनों बाद पानी दें?" },
      ],
      en: [
        { icon: "🌾", image: "/assets/crops_stagewise-disease/sugarcane_borer.webp", text: "How to control shoot borer and stem borer in sugarcane?" },
        { icon: "🌾", text: "What fertilizer schedule boosts tillering and cane thickness?" },
        { icon: "💧", text: "How often should sugarcane be irrigated in clay soil?" },
      ],
    },
  },
  {
    id: "onion_crop",
    keywords: ["कांदा", "प्याज", "onion", "जांभळा", "करपा"],
    prompts: {
      mr: [
        { icon: "🧅", image: "/assets/crops_stagewise-disease/onion_purple.webp", text: "कांद्यावरील जांभळा करपा आणि करपा रोगावर कोणती प्रभावी फवारणी करावी?" },
        { icon: "🧅", text: "कांदा कंद फुगवण्यासाठी आणि वजन वाढवण्यासाठी कोणती फवारणी करावी?" },
        { icon: "📈", text: "आजचे लासलगाव व सोलापूर कांदा बाजार भाव काय आहेत?" },
      ],
      hi: [
        { icon: "🧅", image: "/assets/crops_stagewise-disease/onion_purple.webp", text: "प्याज में जामुनी धब्बा (पर्पल ब्लॉच) और झुलसा के लिए क्या स्प्रे करें?" },
        { icon: "🧅", text: "प्याज का कंद मोटा करने और वजन बढ़ाने के लिए क्या डालें?" },
        { icon: "📈", text: "आज के प्रमुख मंडियों में प्याज के क्या भाव हैं?" },
      ],
      en: [
        { icon: "🧅", image: "/assets/crops_stagewise-disease/onion_purple.webp", text: "What is the recommended fungicide for onion purple blotch disease?" },
        { icon: "🧅", text: "What spray enhances onion bulb size and weight?" },
        { icon: "📈", text: "What are today's onion market rates in APMC?" },
      ],
    },
  },
  {
    id: "wheat_crop",
    keywords: ["गहू", "गेहूं", "wheat", "तांबेरा", "rust"],
    prompts: {
      mr: [
        { icon: "🌾", image: "/assets/crops_stagewise-disease/wheat_rust.webp", text: "गव्हावरील तांबेरा (Rust) आणि गंज रोगावर काय फवारावे?" },
        { icon: "🌾", text: "गव्हाची ओंबी भरताना कोणती खते व फवारणी द्यावी?" },
        { icon: "💧", text: "गहू पिकाला पाणी देण्याच्या नाजूक अवस्था कोणत्या?" },
      ],
      hi: [
        { icon: "🌾", image: "/assets/crops_stagewise-disease/wheat_rust.webp", text: "गेहूं में पीला व भूरा रतुआ (Rust) रोग नियंत्रण के लिए क्या स्प्रे करें?" },
        { icon: "🌾", text: "गेहूं में बाली भरते समय कौन सा पोषक तत्व छिड़कें?" },
        { icon: "💧", text: "गेहूं में सिंचाई की क्रांतिक अवस्थाएं कौन सी हैं?" },
      ],
      en: [
        { icon: "🌾", image: "/assets/crops_stagewise-disease/wheat_rust.webp", text: "What is the recommended fungicide for wheat rust and earhead filling?" },
        { icon: "🌾", text: "What nutrition boosts wheat grain filling stage?" },
        { icon: "💧", text: "What are the critical irrigation stages for wheat?" },
      ],
    },
  },
  {
    id: "maize_crop",
    keywords: ["मका", "मक्का", "maize", "लष्करी", "armyworm"],
    prompts: {
      mr: [
        { icon: "🌽", image: "/assets/crops_stagewise-disease/maize_faw.webp", text: "मक्यावरील लष्करी अळी (Fall Armyworm) च्या नियंत्रणासाठी सर्वोत्तम पोंगा फवारणी कोणती?" },
        { icon: "🌽", text: "मका कणसे भरताना दाणे टपोरे होण्यासाठी खत व्यवस्थापन?" },
        { icon: "🌱", text: "मक्यातील तण नियंत्रणासाठी योग्य तणनाशक कोणते?" },
      ],
      hi: [
        { icon: "🌽", image: "/assets/crops_stagewise-disease/maize_faw.webp", text: "मक्का में फॉल आर्मीवर्म (सैनिक कीट) के नियंत्रण के लिए सबसे असरदार दवा कौन सी है?" },
        { icon: "🌽", text: "मक्के में भुट्टे में दाने भरने के लिए क्या खाद दें?" },
        { icon: "🌱", text: "मक्के में खरपतवार नियंत्रण का सही तरीका क्या है?" },
      ],
      en: [
        { icon: "🌽", image: "/assets/crops_stagewise-disease/maize_faw.webp", text: "What is the best whorl spray treatment for fall armyworm in maize crops?" },
        { icon: "🌽", text: "What fertilizer improves grain filling in maize cobs?" },
        { icon: "🌱", text: "What is the best weed control method in maize?" },
      ],
    },
  },
  {
    id: "grape_crop",
    keywords: ["द्राक्ष", "अंगूर", "grape", "भुरी", "डाउनी"],
    prompts: {
      mr: [
        { icon: "🍇", image: "/assets/crops_stagewise-disease/grape_mildew.webp", text: "द्राक्षावरील भुरी (Powdery Mildew) आणि डाउनी मिल्ड्यू रोगावर काय फवारावे?" },
        { icon: "🍇", text: "द्राक्ष घड लांबवणे आणि मणी फुगवण्यासाठी संजीवकांचा वापर?" },
        { icon: "🛡️", text: "द्राक्ष बागेत छाटणीनंतर बोर्डो पेस्ट लावण्याचे नियम?" },
      ],
      hi: [
        { icon: "🍇", image: "/assets/crops_stagewise-disease/grape_mildew.webp", text: "अंगूर में चूर्णी फफूंद (भूरी) और डाउनी मिल्ड्यू के लिए क्या स्प्रे करें?" },
        { icon: "🍇", text: "अंगूर के गुच्छों और दानों की मोटाई बढ़ाने के लिए क्या डालें?" },
        { icon: "🛡️", text: "अंगूर में छंटाई के बाद बोर्डो लेप कैसे लगाएं?" },
      ],
      en: [
        { icon: "🍇", image: "/assets/crops_stagewise-disease/grape_mildew.webp", text: "How to control powdery mildew and downy mildew in grape vineyards?" },
        { icon: "🍇", text: "What growth regulators enhance grape berry size and cluster stretch?" },
        { icon: "🛡️", text: "What are the pruning paste guidelines in grape vineyards?" },
      ],
    },
  },
  {
    id: "mango_fruit",
    keywords: ["आंबा", "mango", "आम", "मोहर"],
    prompts: {
      mr: [
        { icon: "🥭", image: "/assets/crops_stagewise-disease/mango_anthracnose.webp", text: "आंब्यावरील मोहर संरक्षण, तुडतुडे (Hopper) आणि भुरी रोगाच्या नियंत्रणासाठी फवारणी सांगा" },
        { icon: "🐝", text: "आंब्यामध्ये फुलोरा अवस्थेत कोणती काळजी घ्यावी?" },
        { icon: "🍎", text: "आंबा फळगळ थांबवण्यासाठी कोणती संजीवके फवारावीत?" },
      ],
      hi: [
        { icon: "🥭", image: "/assets/crops_stagewise-disease/mango_anthracnose.webp", text: "आम में बौर सुरक्षा, भुनगा (हॉपर) और भूरी रोग नियंत्रण का स्प्रे?" },
        { icon: "🐝", text: "आम के फूल खिलते समय क्या सावधानी बरतें?" },
        { icon: "🍎", text: "आम में फल झड़ने से रोकने के लिए क्या करें?" },
      ],
      en: [
        { icon: "🥭", image: "/assets/crops_stagewise-disease/mango_anthracnose.webp", text: "How to protect mango blossoms from hoppers and powdery mildew?" },
        { icon: "🐝", text: "What precautions are needed during mango full bloom?" },
        { icon: "🍎", text: "How to prevent fruit drop in mango orchards?" },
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
    id: "fertilizer_soil",
    keywords: ["खत", "माती", "fertilizer", "soil", "urea", "dap", "npk", "युरिया", "पोटॅश", "सेंद्रिय"],
    prompts: {
      mr: [
        { icon: "🧪", text: "माती परीक्षण कसे करावे व नमुना कसा घ्यावा?" },
        { icon: "🌱", text: "रासायनिक खतांचा खर्च कमी करण्यासाठी काय करावे?" },
        { icon: "⚖️", text: "सेंद्रिय आणि रासायनिक खतांचे योग्य प्रमाण काय असावे?" },
      ],
      hi: [
        { icon: "🧪", text: "मिट्टी की जांच (Soil Test) कैसे कराएं?" },
        { icon: "🌱", text: "रासायनिक खाद का खर्च कम करने के उपाय?" },
        { icon: "⚖️", text: "जैविक और रासायनिक खाद का सही संतुलन क्या है?" },
      ],
      en: [
        { icon: "🧪", text: "How to take soil sample for testing?" },
        { icon: "🌱", text: "How to reduce chemical fertilizer expenditure?" },
        { icon: "⚖️", text: "What is the right balance of organic and chemical fertilizers?" },
      ],
    },
  },
  {
    id: "scheme_gov",
    keywords: ["योजना", "अनुदान", "scheme", "subsidy", "विमा", "पंप", "नमो", "pmfby", "kusum", "mahadbt"],
    prompts: {
      mr: [
        { icon: "📋", text: "या योजनेसाठी आवश्यक कागदपत्रे कोणती आहेत?" },
        { icon: "💻", text: "ऑनलाइन अर्ज करण्याची सोपी पद्धत काय आहे?" },
        { icon: "⏱️", text: "अर्जाची स्थिती (Application Status) कशी तपासावी?" },
      ],
      hi: [
        { icon: "📋", text: "इस योजना के लिए आवश्यक दस्तावेज कौन से हैं?" },
        { icon: "💻", text: "ऑनलाइन आवेदन करने का आसान तरीका क्या है?" },
        { icon: "⏱️", text: "आवेदन की स्थिति (Status) कैसे चेक करें?" },
      ],
      en: [
        { icon: "📋", text: "What documents are required for this scheme?" },
        { icon: "💻", text: "How to apply online step-by-step?" },
        { icon: "⏱️", text: "How to check application status online?" },
      ],
    },
  },
  {
    id: "general_crop",
    keywords: ["पीक", "लागवड", "पेरणी", "crop", "sowing", "बियाणे", "वाण", "variety"],
    prompts: {
      mr: [
        { icon: "🌱", text: "या पिकाचे सुधारित आणि भरघोस उत्पादन देणारे वाण कोणते?" },
        { icon: "🧪", text: "पेरणीपूर्वी बियाण्यावर बीजप्रक्रिया कशी करावी?" },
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
    id: "irrigation_water",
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
  const combined = `${userQuery || ""} ${answerText || ""}`.toLowerCase();

  for (const context of CONTEXT_CONFIG) {
    const isMatch = context.keywords.some((keyword) => combined.includes(keyword.toLowerCase()));

    if (isMatch) {
      return context.prompts[lang] || context.prompts["mr"];
    }
  }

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