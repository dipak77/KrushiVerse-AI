import { useState, useMemo, useEffect } from "react";
import { cn } from "../lib/cn";

export interface SuggestionItem {
  id: string;
  category: "crops" | "weather" | "market" | "schemes" | "soil" | "general";
  icon: string;
  color: "emerald" | "sky" | "lime" | "amber" | "purple";
  title: { mr: string; hi: string; en: string };
  sub: { mr: string; hi: string; en: string };
  query: { mr: string; hi: string; en: string };
  image?: string;
  badge?: { mr: string; hi: string; en: string };
}

const ALL_SUGGESTIONS: SuggestionItem[] = [
  {
    id: "s1",
    category: "crops",
    icon: "🐛",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/cotton_bollworm.webp",
    badge: { mr: "बोंड अळी दृश्य", hi: "गुलाबी इल्ली", en: "Bollworm View" },
    title: { mr: "कापूस बोंड अळी", hi: "कपास गुलाबी इल्ली", en: "Cotton Pink Bollworm" },
    sub: { mr: "फवारणी डोस व औषध", hi: "कीटनाशक स्प्रे डोज", en: "Spray Dose & Insecticide" },
    query: { mr: "कापूस बोंड अळी नियंत्रणासाठी सर्वोत्तम फवारणी डोस कोणता?", hi: "कपास में गुलाबी इल्ली नियंत्रण के लिए सबसे अच्छा स्प्रे कौन सा है?", en: "What is the best spray dose for cotton pink bollworm control?" },
  },
  {
    id: "s2",
    category: "weather",
    icon: "🌤",
    color: "sky",
    title: { mr: "हवामान व पाऊस अंदाज", hi: "मौसम और बारिश अनुमान", en: "Weather & Rainfall Forecast" },
    sub: { mr: "७ दिवसांचा अंदाज", hi: "७ दिनों का पूर्वानुमान", en: "7-Day Local Forecast" },
    query: { mr: "माझ्या परिसरातील या आठवड्याचा हवामान व पावसाचा अंदाज काय आहे?", hi: "मेरे क्षेत्र में इस सप्ताह मौसम और बारिश का पूर्वानुमान क्या है?", en: "What is the 7-day weather and rainfall forecast for my area?" },
  },
  {
    id: "s3",
    category: "market",
    icon: "📈",
    color: "lime",
    title: { mr: "APMC ताजे बाजार भाव", hi: "ताजा मंडी भाव", en: "APMC Market Prices" },
    sub: { mr: "सोयाबीन, कापूस, कांदा", hi: "सोयाबीन, कपास, प्याज", en: "Soybean, Cotton, Onion" },
    query: { mr: "महाराष्ट्रातील आजचे ताजे APMC सोयाबीन आणि कापूस बाजार भाव दाखवा", hi: "महाराष्ट्र की प्रमुख मंडियों में आज के सोयाबीन और कपास के भाव बताएं", en: "Show today's latest APMC market prices for soybean and cotton" },
  },
  {
    id: "s4",
    category: "schemes",
    icon: "🏛",
    color: "amber",
    title: { mr: "नमो शेतकरी योजना", hi: "नमो शेतकरी योजना", en: "Namo Shetkari Scheme" },
    sub: { mr: "हप्ता स्टेटस व अर्ज", hi: "किश्त स्थिति और आवेदन", en: "Installment Status & Apply" },
    query: { mr: "नमो शेतकरी महासन्मान निधी योजनेचा हप्ता व अर्जाची सोपी पद्धत सांगा", hi: "नमो शेतकरी महासम्मान निधि योजना की किश्त और आवेदन प्रक्रिया क्या है?", en: "How to check installment status and apply for Namo Shetkari Scheme?" },
  },
  {
    id: "s5",
    category: "crops",
    icon: "🌿",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/soybean_mosaic.webp",
    badge: { mr: "पिवळा मोझॅक", hi: "पीला मोज़ेक", en: "Mosaic View" },
    title: { mr: "सोयाबीन पिवळा मोझॅक", hi: "सोयाबीन पीला मोज़ेक", en: "Soybean Yellow Mosaic" },
    sub: { mr: "पांढरी माशी नियंत्रण", hi: "सफेद मक्खी रोकथाम", en: "Whitefly Management" },
    query: { mr: "सोयाबीनवरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?", hi: "सोयाबीन में पीला मोज़ेक और सफेद मक्खी के नियंत्रण का उपाय बताएं", en: "How to manage yellow mosaic virus and whitefly in soybean?" },
  },
  {
    id: "s6",
    category: "soil",
    icon: "🧪",
    color: "purple",
    title: { mr: "माती NPK परीक्षण", hi: "मृदा NPK परीक्षण", en: "Soil NPK & Fertilizer" },
    sub: { mr: "सेंद्रिय व रासायनिक मात्रा", hi: "जैविक और रासायनिक मात्रा", en: "Organic & Chemical Dosage" },
    query: { mr: "पिकासाठी जमिनीची सुपीकता वाढवण्यासाठी NPK खताची योग्य मात्रा कशी ठरवावी?", hi: "फसल के लिए मिट्टी की उर्वरता बढ़ाने हेतु NPK उर्वरक की सही मात्रा कैसे तय करें?", en: "How to calculate the right NPK fertilizer dosage based on soil test?" },
  },
  {
    id: "s7",
    category: "market",
    icon: "🧅",
    color: "lime",
    title: { mr: "कांदा बाजार भाव व आवक", hi: "प्याज मंडी भाव और आवक", en: "Onion Rates & Trend" },
    sub: { mr: "नाशिक, अहमदनगर भाव", hi: "नाशिक, अहमदनगर भाव", en: "Nashik & Ahmednagar Rates" },
    query: { mr: "आजचे लासलगाव व सोलापूर कांदा बाजार भाव आणि पुढील बाजाराचा कल काय आहे?", hi: "आज के लासलगांव और सोलापुर प्याज मंडी भाव और बाजार का रुख क्या है?", en: "What are today's Lasalgaon onion market rates and market trends?" },
  },
  {
    id: "s8",
    category: "schemes",
    icon: "⚡",
    color: "amber",
    title: { mr: "मागेल त्याला सौर कृषी पंप", hi: "सौर कृषि पंप योजना", en: "PM-KUSUM Solar Pump" },
    sub: { mr: "९०% सबसिडी अर्ज", hi: "९०% सब्सिडी आवेदन", en: "90% Subsidy Application" },
    query: { mr: "मागेल त्याला सौर कृषी पंप योजनेसाठी ९०% सबसिडी कशी मिळवावी?", hi: "सौर कृषि पंप योजना के तहत ९०% सब्सिडी के लिए आवेदन कैसे करें?", en: "How to apply for 90% subsidy under the Solar Agriculture Pump Scheme?" },
  },
  {
    id: "s9",
    category: "crops",
    icon: "🍅",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/tomato_blight.webp",
    badge: { mr: "करपा व फळकुज", hi: "झुलसा व फल सड़न", en: "Blight View" },
    title: { mr: "टोमॅटो करपा व फळकुज", hi: "टमाटर झुलसा व फल सड़न", en: "Tomato Blight & Fruit Rot" },
    sub: { mr: "बुरशीनाशक फवारणी डोस", hi: "फफूंदनाशक स्प्रे डोज", en: "Fungicide Spray Dosage" },
    query: { mr: "टोमॅटो पिकावरील करपा आणि फळकुज रोगावर प्रभावी फवारणी औषध कोणते?", hi: "टमाटर में झुलसा और फल सड़न रोग के लिए सबसे अच्छा फफूंदनाशक कौन सा है?", en: "What is the best fungicide spray for tomato early and late blight?" },
  },
  {
    id: "s10",
    category: "crops",
    icon: "🌶️",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/chilli_curl.webp",
    badge: { mr: "चुरडा-मुरडा दृश्य", hi: "मुरड़ा व थ्रिप्स", en: "Leaf Curl View" },
    title: { mr: "मिरची चुरडा-मुरडा (बोकड्या)", hi: "मिर्च पत्ता मरोड़ व थ्रिप्स", en: "Chilli Leaf Curl & Thrips" },
    sub: { mr: "थ्रिप्स व कोळी नियंत्रण", hi: "थ्रिप्स व माइट रोकथाम", en: "Thrips & Mites Control" },
    query: { mr: "मिरचीवरील चुरडा-मुरडा (बोकड्या) रोग आणि थ्रिप्स नियंत्रणासाठी काय फवारावे?", hi: "मिर्च में पत्ता मरोड़ (मुरड़ा) और थ्रिप्स कीट के लिए क्या स्प्रे करें?", en: "How to control leaf curl virus, thrips, and mites in chilli crops?" },
  },
  {
    id: "s11",
    category: "crops",
    icon: "🍎",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/pomegranate_blight.webp",
    badge: { mr: "तेल्या रोग दृश्य", hi: "तेलीया जीवाणु", en: "Telya Blight" },
    title: { mr: "डाळिंब तेल्या रोग", hi: "अनार तेलीया जीवाणु रोग", en: "Pomegranate Bacterial Blight" },
    sub: { mr: "जिवाणूनाशक फवारणी", hi: "जीवाणुनाशक स्प्रे", en: "Bactericide Treatment" },
    query: { mr: "डाळिंबावरील तेल्या रोगाचा प्रादुर्भाव रोखण्यासाठी कोणती औषधे फवारावीत?", hi: "अनार में तेलीया (बैक्टीरियल ब्लाइट) रोग नियंत्रण के लिए क्या उपाय करें?", en: "How to manage bacterial blight (Telya) disease in pomegranate orchards?" },
  },
  {
    id: "s12",
    category: "weather",
    icon: "🌧️",
    color: "sky",
    title: { mr: "पावसाळी फवारणी नियम", hi: "बारिश में छिड़काव नियम", en: "Rain Spraying Precautions" },
    sub: { mr: "स्टिकर वापर व दक्षता", hi: "स्टीकर उपयोग व सावधानी", en: "Sticker Use & Weather Rules" },
    query: { mr: "पावसाळी व ढगाळ वातावरणात फवारणी करताना कोणती काळजी घ्यावी व स्टिकर कसे वापरावे?", hi: "बरसात और बादलों वाले मौसम में कीटनाशक छिड़काव करते समय क्या सावधानी बरतें?", en: "What precautions should be taken when spraying in rainy or cloudy weather?" },
  },
  {
    id: "s13",
    category: "market",
    icon: "🫘",
    color: "lime",
    title: { mr: "तूर व हरभरा हमीभाव (MSP)", hi: "तुअर व चना मंडी भाव व MSP", en: "Tur & Gram Mandi Rates" },
    sub: { mr: "लातूर, अकोला बाजार भाव", hi: "लातूर, अकोला मंडी रेट", en: "Latur & Akola APMC Rates" },
    query: { mr: "तूर आणि हरभरा पिकाचे चालू बाजार भाव आणि हमीभाव (MSP) दर काय आहेत?", hi: "तुअर (अरहर) और चना का आज का मंडी भाव और सरकारी न्यूनतम समर्थन मूल्य (MSP) क्या है?", en: "What are the latest mandi market rates and MSP for tur and gram pulses?" },
  },
  {
    id: "s14",
    category: "schemes",
    icon: "🌾",
    color: "amber",
    title: { mr: "१ रुपयात पीक विमा (PMFBY)", hi: "१ रुपये में फसल बीमा (PMFBY)", en: "PM Crop Insurance (PMFBY)" },
    sub: { mr: "७२ तासांत क्लेम व अर्ज", hi: "७२ घंटे में क्लेम व आवेदन", en: "72-Hour Claim & Application" },
    query: { mr: "पंतप्रधान पीक विमा योजना (PMFBY) अंतर्गत १ रुपयात अर्ज आणि नुकसानीचा क्लेम कसा करावा?", hi: "प्रधानमंत्री फसल बीमा योजना (PMFBY) में ₹1 में आवेदन और 72 घंटे में क्लेम कैसे दर्ज करें?", en: "How to apply for PMFBY crop insurance for Rs 1 and register a crop damage claim?" },
  },
  {
    id: "s15",
    category: "schemes",
    icon: "🚜",
    color: "amber",
    title: { mr: "महाडीबीटी शेतकरी योजना", hi: "महाडीबीटी किसान योजनाएं", en: "MahaDBT Farmer Subsidies" },
    sub: { mr: "ट्रॅक्टर, ठिबक व शेततळे", hi: "ट्रैक्टर, ड्रिप व खेत तालाब", en: "Tractor, Drip & Farm Ponds" },
    query: { mr: "महाडीबीटी शेतकरी पोर्टलवरून ट्रॅक्टर, ठिबक सिंचन आणि शेततळे सबसिडीसाठी अर्ज कसा करावा?", hi: "महाडीबीटी पोर्टल पर ट्रैक्टर, ड्रिप सिंचाई और कृषि यंत्रों पर सरकारी सब्सिडी के लिए आवेदन कैसे करें?", en: "How to apply for farm machinery, drip irrigation, and farm pond subsidies on MahaDBT portal?" },
  },
  {
    id: "s16",
    category: "soil",
    icon: "⛏️",
    color: "purple",
    title: { mr: "माती नमुना काढण्याची पद्धत", hi: "मृदा नमूना लेने की विधि", en: "Soil Sampling Procedure" },
    sub: { mr: "'V' आकार नमुना कृती", hi: "'V' आकार में नमूना", en: "'V' Shape Sampling Protocol" },
    query: { mr: "माती परीक्षण करण्यासाठी शेतातील मातीचा नमुना 'V' आकारात कसा गोळा करावा?", hi: "मिट्टी परीक्षण के लिए खेत से वैज्ञानिक तरीके से मिट्टी का नमूना कैसे लें?", en: "What is the step-by-step scientific procedure to collect soil samples for soil testing?" },
  },
  {
    id: "s17",
    category: "soil",
    icon: "🌱",
    color: "purple",
    title: { mr: "युरिया ऐवजी जैविक खते", hi: "यूरिया की जगह जैविक खाद", en: "Biofertilizer Alternatives" },
    sub: { mr: "खर्च कमी व जमीन सुधारणा", hi: "लागत बचत व मृदा सुधार", en: "Cost Saving & Soil Health" },
    query: { mr: "रासायनिक खतांचा खर्च कमी करण्यासाठी युरिया ऐवजी कोणती जैविक व सेंद्रिय खते वापरावीत?", hi: "रासायनिक खादों का खर्च घटाने के लिए यूरिया के स्थान पर कौन सी जैविक व जीवामृत खाद अपनाएं?", en: "What biofertilizers and organic alternatives can replace chemical urea to reduce cost?" },
  },
  {
    id: "s18",
    category: "crops",
    icon: "🌿",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/general_healthy.webp",
    badge: { mr: "पातेगळ पोषण", hi: "कली झड़ना रोकें", en: "Square Drop" },
    title: { mr: "कापूस पातेगळ व पोषण", hi: "कपास फूल-कली झड़ना रोकें", en: "Cotton Square Drop Control" },
    sub: { mr: "प्लॅनोफिक्स व १३:००:४५", hi: "प्लानोफिक्स स्प्रे डोज", en: "Planofix & 13:00:45 Dose" },
    query: { mr: "कापसातील पातेगळ आणि फुलगळ रोखण्यासाठी कोणती फवारणी करावी व काय काळजी घ्यावी?", hi: "कपास में फूल और कलियां झड़ने से रोकने के लिए कौन सा स्प्रे करें?", en: "What spray and precautions are required to stop cotton square and flower drop?" },
  },
  {
    id: "s19",
    category: "crops",
    icon: "🌾",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/sugarcane_borer.webp",
    badge: { mr: "खोडकीड व फुटवे", hi: "कंसुआ कीट व कल्ले", en: "Shoot Borer" },
    title: { mr: "ऊस फुटवे व कांडी जाडी", hi: "गन्ना कल्ले व मोटाई खाद", en: "Sugarcane Tillers & Thickness" },
    sub: { mr: "फर्टिगेशन व खोडकीड नियंत्रण", hi: "फर्टिगेशन व तना छेदक", en: "Fertigation & Borer Care" },
    query: { mr: "उसाला जोमदार फुटवे येण्यासाठी आणि कांडी जाडी वाढवण्यासाठी खत व्यवस्थापन कसे करावे?", hi: "गन्ने में अधिक कल्ले निकालने और गन्ने की मोटाई बढ़ाने के लिए क्या खाद दें?", en: "What fertilizer management boosts sugarcane tillering and cane thickness?" },
  },
  {
    id: "s20",
    category: "crops",
    icon: "🧅",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/onion_purple.webp",
    badge: { mr: "जांभळा करपा", hi: "पर्पल ब्लॉच", en: "Purple Blotch" },
    title: { mr: "कांदा जांभळा करपा व कंद फुगवण", hi: "प्याज पर्पल ब्लॉच व फुलाव", en: "Onion Blotch & Sizing" },
    sub: { mr: "बुरशीनाशक व ००:००:५० डोस", hi: "फफूंदनाशक व बोरॉन", en: "Fungicide & Potash Dose" },
    query: { mr: "कांद्यावरील जांभळा करपा आणि करपा रोगावर कोणती प्रभावी फवारणी करावी?", hi: "प्याज में जामुनी धब्बा (पर्पल ब्लॉच) और झुलसा के लिए क्या स्प्रे करें?", en: "What is the recommended fungicide for onion purple blotch disease?" },
  },
  {
    id: "s21",
    category: "crops",
    icon: "🌾",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/wheat_rust.webp",
    badge: { mr: "तांबेरा रोग दृश्य", hi: "रतुआ रोग दृश्य", en: "Wheat Rust" },
    title: { mr: "गहू तांबेरा व ओंबी भरणी", hi: "गेहूं रतुआ व बाली पोषण", en: "Wheat Rust & Grain Filling" },
    sub: { mr: "टिल्ट बुरशीनाशक डोस", hi: "टिल्ट फफूंदनाशक डोज", en: "Tilt Fungicide Treatment" },
    query: { mr: "गव्हावरील तांबेरा (Rust) आणि गंज रोगावर काय फवारावे?", hi: "गेहूं में पीला व भूरा रतुआ (Rust) रोग नियंत्रण के लिए क्या स्प्रे करें?", en: "What is the recommended fungicide for wheat rust and earhead filling?" },
  },
  {
    id: "s22",
    category: "crops",
    icon: "🌽",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/maize_faw.webp",
    badge: { mr: "लष्करी अळी दृश्य", hi: "फॉल आर्मीवर्म", en: "Armyworm View" },
    title: { mr: "मका लष्करी अळी नियंत्रण", hi: "मक्का फॉल आर्मीवर्म", en: "Maize Fall Armyworm" },
    sub: { mr: "पोंगा फवारणी डोस", hi: "पोंगा स्प्रे विधि", en: "Whorl Application Dose" },
    query: { mr: "मक्यावरील लष्करी अळी (Fall Armyworm) च्या नियंत्रणासाठी सर्वोत्तम पोंगा फवारणी कोणती?", hi: "मक्का में फॉल आर्मीवर्म (सैनिक कीट) के नियंत्रण के लिए सबसे असरदार दवा कौन सी है?", en: "What is the best whorl spray treatment for fall armyworm in maize crops?" },
  },
  {
    id: "s23",
    category: "crops",
    icon: "🫘",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/gram_borer.webp",
    badge: { mr: "घाटे अळी दृश्य", hi: "फली छेदक दृश्य", en: "Pod Borer" },
    title: { mr: "हरभरा घाटे अळी नियंत्रण", hi: "चना फली छेदक इल्ली", en: "Gram Pod Borer Control" },
    sub: { mr: "इमामेक्टिन व कोराजन डोस", hi: "इमामेक्टिन स्प्रे डोज", en: "Emamectin & Coragen Dose" },
    query: { mr: "हरभरा पिकावरील घाटे अळीच्या नियंत्रणासाठी आणि भरपूर फुलोऱ्यासाठी काय करावे?", hi: "चने में फली छेदक (घाटे अळी) और अधिक फूल-फली के लिए क्या स्प्रे करें?", en: "How to control pod borer and promote heavy flowering in gram/chickpea?" },
  },
  {
    id: "s24",
    category: "crops",
    icon: "🥭",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/mango_anthracnose.webp",
    badge: { mr: "मोहर करपा दृश्य", hi: "बौर झुलसा दृश्य", en: "Blossom Blight" },
    title: { mr: "आंबा मोहर संरक्षण", hi: "आम बौर व माहू नियंत्रण", en: "Mango Blossom Protection" },
    sub: { mr: "तुडतुडे व भुरी रोग नियंत्रण", hi: "हॉपर व पाउडरी मिल्ड्यू", en: "Hopper & Powdery Mildew" },
    query: { mr: "आंब्यावरील मोहर संरक्षण, तुडतुडे (Hopper) आणि भुरी रोगाच्या नियंत्रणासाठी फवारणी सांगा", hi: "आम में बौर की सुरक्षा, भुनगा (हॉपर) और चूर्णी फफूंद (भूरी) नियंत्रण के लिए क्या स्प्रे करें?", en: "How to protect mango blossoms from hoppers and powdery mildew fungal attack?" },
  },
  {
    id: "s25",
    category: "crops",
    icon: "🍊",
    color: "emerald",
    image: "/assets/plant-diseases/citrus_canker.webp",
    badge: { mr: "खैऱ्या व डिंक्या", hi: "कैंकर व गोंदिया", en: "Citrus Canker" },
    title: { mr: "संत्रा-मोसंबी डिंक्या व कॅन्कर", hi: "संतरा-मौसमी गोंदिया व कैंकर", en: "Citrus Gummosis & Canker" },
    sub: { mr: "बोर्डो पेस्ट व आळवणी", hi: "बोर्डो लेप व रिडोमिल", en: "Bordeaux Paste & Drench" },
    query: { mr: "संत्रा व मोसंबी बागेतील डिंक्या (Gummosis) आणि कॅन्कर रोगावर काय उपाय करावा?", hi: "संतरा और मौसमी में डिंक्या (गोंदिया) और कैंकर रोग के नियंत्रण का अचूक उपाय क्या है?", en: "What is the treatment for gummosis and citrus canker in orange orchards?" },
  },
  {
    id: "s26",
    category: "crops",
    icon: "🥜",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/groundnut_tikka.webp",
    badge: { mr: "टिक्का रोग दृश्य", hi: "टिक्का रोग दृश्य", en: "Tikka Spot" },
    title: { mr: "भुईमूग टिक्का व जिप्सम", hi: "मूंगफली टिक्का व जिप्सम", en: "Groundnut Tikka & Gypsum" },
    sub: { mr: "आऱ्या सुटताना खत नियोजन", hi: "सुई बनते समय खाद", en: "Pegging Stage Nutrition" },
    query: { mr: "भुईमुगावरील टिक्का (Tikka) रोगाचे नियंत्रण आणि बुरशीनाशक फवारणी कोणती?", hi: "मूंगफली में टिक्का रोग की रोकथाम के लिए कौन सा फफूंदनाशक डालें?", en: "What fungicide controls tikka leaf spot in groundnut?" },
  },
  {
    id: "s27",
    category: "crops",
    icon: "🍈",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/custard_mealybug.webp",
    badge: { mr: "पिठ्या ढेकूण दृश्य", hi: "मिलीबग दृश्य", en: "Mealybug View" },
    title: { mr: "सीताफळ पिठ्या ढेकूण", hi: "सीताफल मिलीबग नियंत्रण", en: "Custard Apple Mealybug" },
    sub: { mr: "फळ काळे पडणे व उपाय", hi: "फल काला पड़ना रोकथाम", en: "Fruit Blackening & Spray" },
    query: { mr: "सीताफळावरील पिठ्या ढेकूण (Mealybug) आणि फळ काळे पडण्यावर काय फवारावे?", hi: "सीताफल (शरीफा) में मिलीबग कीट और फल काले पड़ने पर कौन सी दवा डालें?", en: "How to control mealybug pest and fruit blackening in custard apple?" },
  },
  {
    id: "s28",
    category: "crops",
    icon: "🧄",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/garlic_blotch.webp",
    badge: { mr: "जांभळा करपा", hi: "जामुनी धब्बा", en: "Garlic Blotch" },
    title: { mr: "लसूण जांभळा करपा व कंद फुगवण", hi: "लहसुन झुलसा व कंद फुलाव", en: "Garlic Blotch & Bulb Growth" },
    sub: { mr: "कस्टोडिया व ००:००:५०", hi: "फफूंदनाशक व पोटाश", en: "Fungicide & Potash Dose" },
    query: { mr: "लसूण पिकातील जांभळा करपा नियंत्रण आणि कंद मोठा होण्यासाठी काय फवारावे?", hi: "लहसुन में जामुनी धब्बा (झुलसा) नियंत्रण और कंद मोटा करने के लिए क्या डालें?", en: "What spray prevents purple blotch and increases bulb size in garlic?" },
  },
  {
    id: "s29",
    category: "crops",
    icon: "🫘",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/tur_wilt.webp",
    badge: { mr: "मर रोग दृश्य", hi: "उकठा रोग दृश्य", en: "Tur Wilt View" },
    title: { mr: "तूर मर रोग व शेंगमाशी", hi: "तुअर उकठा व फली मक्खी", en: "Tur Wilt & Pod Fly" },
    sub: { mr: "ट्रायकोडर्मा व कोराजन डोस", hi: "ट्राइकोडर्मा व कीटनाशक", en: "Trichoderma & Pod Spray" },
    query: { mr: "तुरीवरील मर रोग (Fusarium Wilt) आणि शेंगमाशीच्या नियंत्रणासाठी काय उपाय करावा?", hi: "अरहर (तुअर) में उकठा रोग और फली मक्खी से बचाव के लिए क्या उपाय करें?", en: "How to prevent Fusarium wilt and pod fly insect damage in tur/pigeonpea?" },
  },
  {
    id: "s39",
    category: "crops",
    icon: "🍇",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/grape_mildew.webp",
    badge: { mr: "भुरी रोग दृश्य", hi: "पाउडरी मिल्ड्यू", en: "Powdery Mildew" },
    title: { mr: "द्राक्ष भुरी व डाउनी मिल्ड्यू", hi: "अंगूर चूर्णी फफूंद (भूरी)", en: "Grape Powdery Mildew" },
    sub: { mr: "मणी फुगवण व बुरशीनाशक", hi: "फल विकास व फफूंदनाशक", en: "Fungicide Spray Plan" },
    query: { mr: "द्राक्षावरील भुरी (Powdery Mildew) आणि डाउनी मिल्ड्यू रोगावर काय फवारावे?", hi: "अंगूर में चूर्णी फफूंद (भूरी) और डाउनी मिल्ड्यू के लिए क्या स्प्रे करें?", en: "How to control powdery mildew and downy mildew in grape vineyards?" },
  },
  {
    id: "s40",
    category: "crops",
    icon: "🍆",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/brinjal_borer.webp",
    badge: { mr: "शेंडा-फळ अळी", hi: "तना व फल छेदक", en: "Fruit Borer" },
    title: { mr: "वांगी शेंडा व फळपोखरणारी अळी", hi: "बैंगन तना व फल छेदक कीट", en: "Brinjal Shoot & Fruit Borer" },
    sub: { mr: "कोराजन व फेरोमोन सापळे", hi: "कोराजन व फेरोमोन ट्रैप", en: "Coragen & Traps" },
    query: { mr: "वांगी पिकातील शेंडा व फळपोखरणारी अळी नियंत्रणासाठी सर्वोत्तम औषध कोणते?", hi: "बैंगन में तना व फल छेदक कीट के लिए सबसे अच्छी दवा कौन सी है?", en: "What is the best treatment for brinjal shoot and fruit borer?" },
  },
  {
    id: "s41",
    category: "crops",
    icon: "🍌",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/banana_sigatoka.webp",
    badge: { mr: "सिगाटोका करपा", hi: "सिगाटोका झुलसा", en: "Sigatoka Blight" },
    title: { mr: "केळी सिगाटोका करपा", hi: "केला सिगाटोका झुलसा रोग", en: "Banana Sigatoka Leaf Spot" },
    sub: { mr: "बुरशीनाशक व तेल फवारणी", hi: "फफूंदनाशक व खनिज तेल", en: "Fungicide & Oil Spray" },
    query: { mr: "केळीवरील सिगाटोका करपा (Sigatoka Leaf Spot) रोगावर प्रभावी बुरशीनाशक फवारणी कोणती?", hi: "केले में सिगाटोका झुलसा रोग नियंत्रण के लिए क्या स्प्रे करें?", en: "What fungicide controls sigatoka leaf spot disease in banana?" },
  },
  {
    id: "s42",
    category: "crops",
    icon: "🫚",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/ginger_rot.webp",
    badge: { mr: "कंदकुज व मर", hi: "कंद सड़न रोग", en: "Rhizome Rot" },
    title: { mr: "आले कंदकुज व खोडकुज", hi: "अदरक कंद सड़न (राइजोम रॉट)", en: "Ginger Rhizome Rot" },
    sub: { mr: "ट्रायकोडर्मा व आळवणी डोस", hi: "ट्राइकोडर्मा व ड्रेन्चिंग विधि", en: "Trichoderma & Drenching" },
    query: { mr: "आले (अद्रक) पिकातील कंदकुज आणि खोडकुज रोगावर प्रभावी आळवणी (Drenching) कोणती?", hi: "अदरक में कंद सड़न (राइजोम रॉट) के लिए क्या ड्रेन्चिंग करें?", en: "What is the best fungicide drenching for ginger rhizome rot?" },
  },
  {
    id: "s43",
    category: "crops",
    icon: "🌱",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/turmeric_spot.webp",
    badge: { mr: "करपा व कंदकुज", hi: "पत्ती धब्बा व सड़न", en: "Leaf Spot" },
    title: { mr: "हळद करपा व कंदकुज", hi: "हल्दी पत्ती धब्बा व सड़न", en: "Turmeric Leaf Spot & Rot" },
    sub: { mr: "बुरशीनाशक फवारणी नियोजन", hi: "फफूंदनाशक स्प्रे योजना", en: "Fungicide Spray Plan" },
    query: { mr: "हळद पिकावरील करपा आणि कंदकुज रोगाच्या नियंत्रणासाठी कोणती फवारणी करावी?", hi: "हल्दी में पत्ती धब्बा (झुलसा) और कंद सड़न के लिए क्या उपाय करें?", en: "How to control leaf spot and rhizome rot in turmeric crops?" },
  },
  {
    id: "s44",
    category: "crops",
    icon: "🌾",
    color: "emerald",
    image: "/assets/crops_stagewise-disease/rice_blast.webp",
    badge: { mr: "कडा करपा व ब्लास्ट", hi: "धान झुलसा व ब्लास्ट", en: "Rice Blast" },
    title: { mr: "भात ब्लास्ट व करपा", hi: "धान ब्लास्ट व झुलसा रोग", en: "Rice Blast & Blight" },
    sub: { mr: "ट्रायसायक्लॅझोल फवारणी", hi: "ट्राइसाइक्लाजोल स्प्रे डोज", en: "Tricyclazole Spray Dose" },
    query: { mr: "भात पिकावरील ब्लास्ट (करपा) रोगाच्या नियंत्रणासाठी सर्वोत्तम फवारणी औषध कोणते?", hi: "धान (चावल) में झुलसा और ब्लास्ट रोग के लिए क्या स्प्रे करें?", en: "What is the recommended spray for blast and blight disease in rice?" },
  },
  {
    id: "s30",
    category: "soil",
    icon: "🧪",
    color: "purple",
    title: { mr: "सूक्ष्म अन्नद्रव्य (झिंक, बोरॉन)", hi: "सूक्ष्म पोषक तत्व (जिंक, बोरॉन)", en: "Micronutrients (Zinc, Boron)" },
    sub: { mr: "फेरस, झिंक व ग्रेड-२ डोस", hi: "जिंक, बोरॉन व फेरस स्प्रे", en: "Zinc, Boron & Ferrous" },
    query: { mr: "पिकांमधील सूक्ष्म अन्नद्रव्य (झिंक, फेरस, बोरॉन) कमतरतेची लक्षणे व ग्रेड-२ फवारणी डोस काय आहे?", hi: "फसलों में सूक्ष्म पोषक तत्वों (जिंक, बोरॉन, फेरस) की कमी के लक्षण और सही स्प्रे डोज क्या है?", en: "What are the symptoms and spray dosages for zinc, iron, and boron micronutrient deficiencies?" },
  },
  {
    id: "s31",
    category: "general",
    icon: "🔬",
    color: "sky",
    title: { mr: "दुष्काळ सहनशील वाण संशोधन", hi: "सूखा प्रतिरोधी फसल रिसर्च", en: "Drought Resilient Varieties" },
    sub: { mr: "कापूस व सोयाबीन नवीन वाण", hi: "कपास व सोयाबीन नई किस्में", en: "Cotton & Soybean Research" },
    query: { mr: "कमी पाऊस आणि दुष्काळी परिस्थितीत तग धरणाऱ्या कापूस आणि सोयाबीनच्या नवीन संशोधन वाणांची माहिती द्या", hi: "कम पानी व सूखे की स्थिति में अच्छी पैदावार देने वाली कपास और सोयाबीन की नई शोध किस्मों की जानकारी दें", en: "What are the latest research findings and approved drought-tolerant varieties for cotton and soybean?" },
  },
  {
    id: "s32",
    category: "general",
    icon: "💧",
    color: "sky",
    title: { mr: "स्मार्ट ठिबक व पाणी बचत", hi: "स्मार्ट ड्रिप व जल संरक्षण", en: "Smart Drip & Water Tech" },
    sub: { mr: "ऑटोमेशन व सेन्सर शेती", hi: "सेंसर आधारित स्वचालित सिंचाई", en: "Sensor-Based Automation" },
    query: { mr: "कमी पाण्यात शेती करण्यासाठी स्मार्ट ठिबक सिंचन ऑटोमेशन आणि मॉइश्चर सेन्सरचा वापर कसा करावा?", hi: "कम पानी में खेती के लिए स्मार्ट ड्रिप इरिगेशन ऑटोमेशन और मिट्टी की नमी सेंसर कैसे काम करते हैं?", en: "How can farmers implement smart drip automation and soil moisture sensors for water conservation?" },
  },
  {
    id: "s33",
    category: "general",
    icon: "🌱",
    color: "emerald",
    title: { mr: "नैसर्गिक शेती व जीवामृत", hi: "प्राकृतिक खेती व जीवामृत", en: "Natural Farming & Jivamrut" },
    sub: { mr: "घरच्या घरी जीवामृत कृती", hi: "जीवामृत व दशपर्णी अर्क विधि", en: "Homemade Jivamrut Protocol" },
    query: { mr: "रासायनिक खतांचा खर्च कमी करण्यासाठी नैसर्गिक शेतीत जीवामृत आणि दशपर्णी अर्क बनवण्याची अचूक कृती काय आहे?", hi: "रासायनिक खादों पर निर्भरता घटाने हेतु प्राकृतिक खेती में जीवामृत और दशपर्णी अर्क बनाने की सही विधि क्या है?", en: "What is the complete scientific method to prepare Jivamrut and Dashaparni Ark for natural farming?" },
  },
  {
    id: "s34",
    category: "general",
    icon: "🛰️",
    color: "purple",
    title: { mr: "ड्रोन फवारणी तंत्रज्ञान", hi: "कृषि ड्रोन स्प्रे तकनीक", en: "Agri Drone Spraying Tech" },
    sub: { mr: "नियम, फायदे व औषध बचत", hi: "नियम, फायदे व पानी की बचत", en: "Guidelines & Water Ratios" },
    query: { mr: "शेतामध्ये कृषी ड्रोनने फवारणी करण्याचे नियम, फायदे आणि औषध-पाण्याचे योग्य प्रमाण काय असावे?", hi: "खेतों में कृषि ड्रोन से कीटनाशक स्प्रे करने के नियम, फायदे और प्रति एकड़ पानी की सही मात्रा क्या है?", en: "What are the regulatory guidelines, advantages, and water-chemical ratios for drone spraying in farms?" },
  },
  {
    id: "s35",
    category: "general",
    icon: "♻️",
    color: "amber",
    title: { mr: "गांडूळ खत व कचरा व्यवस्थापन", hi: "वर्मीकम्पोस्ट व कचरा प्रबंधन", en: "Vermicompost & Farm Waste" },
    sub: { mr: "काडीकचऱ्यापासून सेंद्रिय सोने", hi: "पराली व कचरे से जैविक खाद", en: "Agri-Biomass Recycling" },
    query: { mr: "शेतातील पराली व काडीकचरा न जाळता त्यापासून दर्जेदार गांडूळ खत (Vermicompost) कसे तयार करावे?", hi: "खेत का कचरा और पराली जलाए बिना उससे उच्च गुणवत्ता वाली केंचुआ खाद कैसे बनाएं?", en: "How can farmers produce high-grade vermicompost and recycle farm crop residues without burning?" },
  },
  {
    id: "s36",
    category: "general",
    icon: "📊",
    color: "lime",
    title: { mr: "हमीभाव (MSP) ताज्या घडामोडी", hi: "न्यूनतम समर्थन मूल्य (MSP) दर", en: "Current MSP & Mandi Trends" },
    sub: { mr: "खरीप-रब्बी हमीभाव यादी", hi: "खरीफ-रबी सरकारी भाव", en: "Kharif & Rabi MSP Outlook" },
    query: { mr: "चालू हंगामातील सर्व प्रमुख पिकांचे अधिकृत हमीभाव (MSP) दर आणि खरेदी केंद्रांची माहिती काय आहे?", hi: "इस सीजन की सभी प्रमुख फसलों के आधिकारिक न्यूनतम समर्थन मूल्य (MSP) और खरीद केंद्रों की जानकारी क्या है?", en: "What are the latest official Minimum Support Prices (MSP) and procurement details for this season?" },
  },
  {
    id: "s37",
    category: "general",
    icon: "🐝",
    color: "amber",
    title: { mr: "मधुमक्षिका पालन (Bee Keeping)", hi: "मधुमक्खी पालन व्यवसाय", en: "Apiculture & Bee Keeping" },
    sub: { mr: "परागीभवन व अतिरिक्त उत्पन्न", hi: "परागण व अतिरिक्त आमदनी", en: "Pollination & Extra Income" },
    query: { mr: "पिकांमध्ये परागीभवन वाढवण्यासाठी आणि अतिरिक्त उत्पन्नासाठी मधमाशी पालन कसे सुरू करावे?", hi: "फसलों में परागण बढ़ाने और अतिरिक्त आमदनी के लिए मधुमक्खी पालन कैसे शुरू करें?", en: "How to start apiculture (beekeeping) to boost crop pollination and generate secondary farm income?" },
  },
  {
    id: "s38",
    category: "general",
    icon: "🌡️",
    color: "sky",
    title: { mr: "अवेळी पाऊस व गारपीट उपाय", hi: "बेमौसम बारिश व ओलावृष्टि", en: "Unseasonal Rain & Hail" },
    sub: { mr: "आपत्कालीन पीक संरक्षण", hi: "आपातकालीन फसल बचाव", en: "Emergency Crop Protection" },
    query: { mr: "अवेळी पाऊस किंवा गारपीट झाल्यानंतर पिकांचे नुकसान कमी करण्यासाठी तातडीने काय फवारावे?", hi: "बेमौसम बारिश या ओलावृष्टि के तुरंत बाद फसलों को बचाने के लिए क्या आपातकालीन छिड़काव करें?", en: "What emergency sprays and management practices minimize crop damage after unseasonal rain or hailstorms?" },
  },
];

const CATEGORY_TABS = [
  { id: "all", label: { mr: "सर्व शिफारसी", hi: "सभी प्रश्न", en: "All Questions" } },
  { id: "crops", label: { mr: "पिके व कीड-रोग", hi: "फसल और रोग-कीट", en: "Crops & Diseases" } },
  { id: "weather", label: { mr: "हवामान", hi: "मौसम", en: "Weather" } },
  { id: "market", label: { mr: "बाजार भाव", hi: "मंडी भाव", en: "Market Rates" } },
  { id: "schemes", label: { mr: "सरकारी योजना", hi: "सरकारी योजनाएं", en: "Govt Schemes" } },
  { id: "soil", label: { mr: "माती व खते", hi: "मिट्टी व खाद", en: "Soil & Fertilizer" } },
  { id: "general", label: { mr: "संशोधन व आपत्कालीन", hi: "रिसर्च व आपातकालीन", en: "Emergency & Research" } },
];

const TRENDING_CHIPS = [
  {
    id: "t1",
    icon: "🐛",
    image: "/assets/crops_stagewise-disease/cotton_bollworm.webp",
    badge: "Trending",
    title: { mr: "कापूस बोंड अळी तिसरी फवारणी", hi: "कपास इल्ली तीसरी स्प्रे", en: "Cotton Bollworm 3rd Spray" },
    query: { mr: "कापूस बोंड अळी तिसरी फवारणी डोस काय आहे?", hi: "कपास गुलाबी इल्ली तीसरी स्प्रे डोज क्या है?", en: "What is the recommended 3rd spray for cotton pink bollworm?" },
  },
  {
    id: "t_tomato",
    icon: "🍅",
    image: "/assets/crops_stagewise-disease/tomato_blight.webp",
    badge: "Disease",
    title: { mr: "टोमॅटो करपा व फळकुज", hi: "टमाटर झुलसा व फल सड़न", en: "Tomato Blight & Rot" },
    query: { mr: "टोमॅटो पिकावरील करपा आणि फळकुज रोगावर प्रभावी फवारणी औषध कोणते?", hi: "टमाटर में झुलसा और फल सड़न रोग के लिए सबसे अच्छा फफूंदनाशक कौन सा है?", en: "What is the best fungicide spray for tomato early and late blight?" },
  },
  {
    id: "t4",
    icon: "🌿",
    image: "/assets/crops_stagewise-disease/soybean_mosaic.webp",
    badge: "Disease",
    title: { mr: "सोयाबीन पिवळा मोझॅक", hi: "सोयाबीन पीला मोज़ेक", en: "Soybean Yellow Mosaic" },
    query: { mr: "सोयाबीन पिकावरील पिवळा मोझॅक आणि पांढऱ्या माशीवर उपाय काय करावा?", hi: "सोयाबीन में पीला मोज़ेक और सफेद मक्खी के नियंत्रण का उपाय बताएं", en: "How to manage yellow mosaic virus and whitefly in soybean?" },
  },
  {
    id: "t_chilli",
    icon: "🌶️",
    image: "/assets/crops_stagewise-disease/chilli_curl.webp",
    badge: "Disease",
    title: { mr: "मिरची चुरडा-मुरडा (बोकड्या)", hi: "मिर्च पत्ता मरोड़ व थ्रिप्स", en: "Chilli Leaf Curl" },
    query: { mr: "मिरचीवरील चुरडा-मुरडा (बोकड्या) रोग आणि थ्रिप्स नियंत्रणासाठी काय फवारावे?", hi: "मिर्च में पत्ता मरोड़ (मुरड़ा) और थ्रिप्स कीट के लिए क्या स्प्रे करें?", en: "How to control leaf curl virus, thrips, and mites in chilli crops?" },
  },
  {
    id: "t2",
    icon: "🧅",
    badge: "APMC Live",
    title: { mr: "नाशिक-लासलगाव कांदा भाव", hi: "नासिक-लासलगांव प्याज भाव", en: "Nashik Onion Rates" },
    query: { mr: "आजचे नाशिक व लासलगाव कांदा बाजार भाव काय आहेत?", hi: "आज नासिक और लासलगांव मंडी में प्याज के क्या भाव हैं?", en: "What are today's Nashik and Lasalgaon onion mandi rates?" },
  },
  {
    id: "t3",
    icon: "🌧️",
    badge: "Radar",
    title: { mr: "२४ तास पाऊस अंदाज", hi: "२४ घंटे बारिश अनुमान", en: "24h Rain Forecast" },
    query: { mr: "माझ्या परिसरात पुढील २४ तासांत पावसाचा अंदाज काय आहे?", hi: "मेरे क्षेत्र में अगले २४ घंटे बारिश की क्या संभावना है?", en: "What is the rainfall forecast for the next 24 hours in my area?" },
  },
  {
    id: "t5",
    icon: "🏛️",
    badge: "Subsidy",
    title: { mr: "नमो शेतकरी हप्ता स्टेटस", hi: "नमो शेतकरी किश्त स्थिति", en: "Namo Shetkari Status" },
    query: { mr: "नमो शेतकरी महासन्मान निधी योजनेचा हप्ता व अर्जाची सोपी पद्धत सांगा", hi: "नमो शेतकरी महासम्मान निधि योजना की किश्त और आवेदन प्रक्रिया क्या है?", en: "How to check installment status and apply for Namo Shetkari Scheme?" },
  },
];

function iconWellClass(category: SuggestionItem["category"]) {
  switch (category) {
    case "crops":
      return "kv-well-emerald";
    case "weather":
      return "kv-well-sky";
    case "market":
    case "schemes":
      return "kv-well-amber";
    case "soil":
    case "general":
    default:
      return "kv-well-violet";
  }
}

export function Overview({
  onPrompt,
  userName,
  language = "mr",
  disabled = false,
}: {
  onPrompt: (q: string) => void;
  userName?: string;
  language?: "mr" | "hi" | "en" | "auto";
  disabled?: boolean;
}) {
  const [activeTab, setActiveTab] = useState<string>("all");
  const [showAllTopics, setShowAllTopics] = useState<boolean>(false);
  const [previewImage, setPreviewImage] = useState<{
    url: string;
    title: string;
    sub: string;
    query: string;
  } | null>(null);

  useEffect(() => {
    if (!previewImage) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPreviewImage(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [previewImage]);

  const langKey = (language === "hi" ? "hi" : language === "en" ? "en" : "mr") as "mr" | "hi" | "en";

  const greetingName = userName?.split(/\s+/)[0] || (langKey === "hi" ? "किसान मित्र" : langKey === "en" ? "Farmer Friend" : "शेतकरी मित्र");

  const FEATURED_IDS = useMemo(() => new Set(["s1", "s2", "s3", "s4", "s9", "s6"]), []);

  const filtered = useMemo(() => {
    if (activeTab === "all") {
      if (showAllTopics) return ALL_SUGGESTIONS;
      return ALL_SUGGESTIONS.filter((s) => FEATURED_IDS.has(s.id));
    }
    return ALL_SUGGESTIONS.filter((s) => s.category === activeTab);
  }, [activeTab, showAllTopics, FEATURED_IDS]);

  return (
    <div className="relative mx-auto flex min-h-full w-full max-w-[880px] flex-col justify-center px-3.5 py-6 sm:px-6 sm:py-10">
      {/* Studio ambient mesh */}
      <div className="pointer-events-none absolute inset-0 -z-10 overflow-hidden rounded-[36px]">
        <div className="absolute inset-0 mesh-hero opacity-[0.35]" />
        <div className="absolute -top-12 left-[10%] h-36 w-36 rounded-full bg-[radial-gradient(circle_at_center,var(--theme-mesh-1),transparent_70%)] blur-[24px]" />
        <div className="absolute top-[20%] right-[8%] h-32 w-32 rounded-full bg-[radial-gradient(circle_at_center,var(--theme-mesh-2),transparent_70%)] blur-[20px]" />
      </div>

      {/* Brand Hero */}
      <div className="text-center">
        <div className="relative mx-auto mb-5 h-20 w-20 sm:mb-7 sm:h-24 sm:w-24">
          <div className="orb-ring" />
          <div className="absolute inset-[-12px] rounded-full bg-gradient-to-br from-[#0B6B45]/18 via-[#0D9488]/12 to-[#D97706]/12 blur-2xl" />
          <div className="orb-3d-glow relative flex h-full w-full items-center justify-center transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] hover:scale-[1.06]">
            <svg width="48" height="48" viewBox="0 0 512 512" fill="none" className="h-12 w-12 sm:h-14 sm:w-14 drop-shadow-sm">
              <path d="M 180 400 C 210 320, 250 220, 310 120" stroke="#0B6B45" strokeWidth="22" strokeLinecap="round" />
              <path d="M 210 330 C 130 330, 110 260, 180 230 C 230 260, 230 310, 210 330 Z" fill="#10B981" />
              <path d="M 245 240 C 170 210, 170 140, 230 130 C 265 170, 260 220, 245 240 Z" fill="#0B6B45" />
              <path d="M 285 160 C 240 110, 260 60, 305 75 C 320 110, 305 145, 285 160 Z" fill="#34D399" />
              <path d="M 305 130 C 360 80, 405 110, 375 160 C 335 165, 315 145, 305 130 Z" fill="#0B6B45" />
              <path d="M 270 220 C 350 200, 400 240, 360 280 C 310 280, 280 245, 270 220 Z" fill="#10B981" />
              <path d="M 230 300 C 320 310, 350 370, 280 370 C 240 355, 230 330, 230 300 Z" fill="#059669" />
            </svg>
          </div>
        </div>

        <h1 className="font-display text-[1.95rem] font-extrabold leading-[1.08] tracking-tight text-[var(--kv-ink)] sm:text-[2.75rem]">
          {langKey === "hi" ? "नमस्कार," : langKey === "en" ? "Welcome," : "नमस्कार,"}{" "}
          <span className="brand-text relative inline-block">
            {greetingName}
            <span className="kv-hairline-shimmer absolute -bottom-1 left-0 right-0 h-[2.5px] rounded-full bg-gradient-to-r from-[#0B6B45]/20 via-[#059669] via-[#0D9488] to-[#D97706]/70" />
          </span>
        </h1>
        <p className="mx-auto mt-2.5 max-w-[28rem] text-[14px] leading-relaxed text-[var(--kv-ink-soft)] sm:mt-3.5 sm:max-w-xl sm:text-[15.5px]">
          {langKey === "hi"
            ? "फसल रोग वास्तविक फोटो पूर्वावलोकन, सटीक स्प्रे दवा, मौसम पूर्वानुमान, मंडी भाव या सरकारी योजना — नीचे चुनें।"
            : langKey === "en"
            ? "Crop disease visual previews, verified spray remedies, real-time weather, APMC mandi rates, or government subsidies."
            : "पिकांवरील रोगांचे वास्तव दृश्य पूर्वावलोकन, अचूक फवारणी औषध, हवामान अंदाज, APMC बाजारभाव किंवा योजना — खाली निवडा."}
        </p>

        {/* Live Multi-Agent Telemetry Ribbon */}
        <div className="mx-auto mt-4 flex flex-wrap items-center justify-center gap-2">
          <span className="kv-chip--lime tabular inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-mono text-[10.5px] font-bold uppercase tracking-wider shadow-sm">
            <span className="h-1.5 w-1.5 rounded-full bg-[var(--theme-primary)] status-ripple" /> v3.4 · 18.12M Edge SLM Live
          </span>
          <span className="overview-badge-emerald inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-mono text-[10.5px] font-bold uppercase tracking-wider shadow-sm">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> APMC Mandis Synced
          </span>
          <span className="overview-badge-sky inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-mono text-[10.5px] font-bold uppercase tracking-wider shadow-sm">
            <span>📸</span> 22+ Crop Disease Previews
          </span>
        </div>
      </div>

      {/* Trending Farmer Searches Ribbon */}
      <div className="mt-7">
        <div className="mb-2 flex items-center justify-between px-1">
          <span className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--kv-ink-soft)]">
            <span>🔥</span>
            <span>{langKey === "hi" ? "चर्चित कृषि प्रश्न" : langKey === "en" ? "Trending Topics" : "शेतकऱ्यांचे ताजे प्रश्न"}</span>
          </span>
          <span className="text-[10px] font-mono text-[var(--kv-ink-dim)]">{langKey === "hi" ? "त्वरित उत्तर" : langKey === "en" ? "Instant Advisory" : "१-क्लिक उत्तर"}</span>
        </div>
        <div className="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1">
          {TRENDING_CHIPS.map((chip) => (
            <button
              key={chip.id}
              type="button"
              disabled={disabled}
              onClick={() => onPrompt(chip.query[langKey])}
              className="trending-chip kv-chip group shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:ring-offset-0"
              title={chip.query[langKey]}
            >
              {chip.image ? (
                <span className="relative flex h-5 w-5 shrink-0 items-center justify-center overflow-hidden rounded-full border border-[var(--theme-primary)]/35 shadow-sm">
                  <img
                    src={chip.image}
                    alt=""
                    loading="lazy"
                    className="h-full w-full object-cover"
                    style={{ width: "20px", height: "20px", maxWidth: "20px", maxHeight: "20px" }}
                    onError={(e) => {
                      e.currentTarget.style.display = "none";
                    }}
                  />
                </span>
              ) : (
                <span className="kv-well-sky flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[11px]">
                  {chip.icon}
                </span>
              )}
              <span className="truncate">{chip.title[langKey]}</span>
              <span className="rounded-full bg-[var(--theme-raised)] px-1.5 py-0.5 font-mono text-[9px] font-bold text-[var(--kv-ink-soft)] group-hover:bg-[var(--theme-primary)]/15 group-hover:text-[var(--theme-primary)]">
                {chip.badge}
              </span>
            </button>
          ))}
        </div>
      </div>

      {/* Category Tabs Filter */}
      <div className="mt-5 flex items-center justify-start gap-1.5 overflow-x-auto no-scrollbar pb-1 sm:justify-center">
        {CATEGORY_TABS.map((tab) => {
          const count = tab.id === "all" ? ALL_SUGGESTIONS.length : ALL_SUGGESTIONS.filter((s) => s.category === tab.id).length;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`shrink-0 rounded-full px-3.5 py-1.5 text-[12px] font-bold transition-all duration-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:ring-offset-0 ${
                activeTab === tab.id
                  ? "bg-gradient-to-r from-[#0B6B45] via-[#059669] to-[#0D9488] text-white shadow-[0_6px_18px_-4px_rgba(11,107,69,0.42)] scale-[1.02]"
                  : "border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[var(--kv-ink-soft)] hover:border-[#059669]/50 hover:text-[var(--kv-ink)]"
              }`}
            >
              <span>{tab.label[langKey]}</span>
              <span className={`tabular ml-1.5 rounded-full px-1.5 py-0.5 text-[10px] font-mono ${activeTab === tab.id ? "bg-white/20 text-white" : "bg-[var(--theme-raised)] text-[var(--kv-ink-dim)]"}`}>
                {count}
              </span>
            </button>
          );
        })}
      </div>

      {/* Recommended Question Bento Grid with Real Image Previews */}
      <div className="mt-5 grid grid-cols-1 gap-2.5 sm:grid-cols-2 sm:gap-3">
        {filtered.map((s) => (
          <button
            key={s.id}
            type="button"
            disabled={disabled}
            onClick={() => onPrompt(s.query[langKey])}
            className={cn(
              "group bento-card relative flex items-center gap-3.5 overflow-hidden rounded-[20px] border border-[var(--kv-panel-border)] bg-[var(--kv-panel-bg)] p-3.5 text-left shadow-[var(--shadow-soft)] transition-all duration-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--theme-primary)] focus-visible:ring-offset-0 sm:p-[18px]",
              disabled
                ? "opacity-50 cursor-not-allowed"
                : "hover:border-[#059669]/45 hover:shadow-[0_14px_34px_-12px_rgba(11,107,69,0.2)] hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.99]"
            )}
          >
            {/* Iridescent emerald-teal top hairline & wash on hover */}
            <span className="pointer-events-none absolute inset-x-4 top-0 h-[2px] rounded-full bg-gradient-to-r from-transparent via-[#059669]/65 via-[#0D9488]/65 to-transparent opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
            <span className="pointer-events-none absolute inset-0 bg-gradient-to-br from-[#0B6B45]/[0.03] via-transparent to-[#0D9488]/[0.04] opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
            {/* Real Disease Visual Preview Thumbnail */}
            {s.image ? (
              <div
                role="button"
                tabIndex={0}
                title={langKey === "hi" ? "बड़ा फोटो देखें" : langKey === "en" ? "Enlarge preview" : "मोठा फोटो पाहा"}
                onClick={(e) => {
                  e.stopPropagation();
                  setPreviewImage({
                    url: s.image!,
                    title: s.title[langKey],
                    sub: s.sub[langKey],
                    query: s.query[langKey],
                  });
                }}
                className="relative h-11 w-11 sm:h-12 sm:w-12 shrink-0 cursor-pointer overflow-hidden rounded-[14px] border border-[var(--kv-chip-border)] bg-[var(--theme-raised)] shadow-sm transition-all duration-300 group-hover:scale-105 group-hover:border-[var(--theme-primary)]"
              >
                <img
                  src={s.image}
                  alt={s.title[langKey]}
                  loading="lazy"
                  className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-110"
                  onError={(e) => {
                    const target = e.currentTarget;
                    target.style.display = "none";
                    if (target.nextElementSibling) {
                      (target.nextElementSibling as HTMLElement).style.display = "flex";
                    }
                  }}
                />
                <div className={cn("hidden absolute inset-0 items-center justify-center text-xl border", iconWellClass(s.category))}>
                  {s.icon}
                </div>
                <div className="absolute inset-0 bg-gradient-to-t from-black/45 via-transparent to-transparent pointer-events-none" />
                <span className="absolute bottom-0.5 right-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-white/90 text-[8px] shadow">
                  {s.icon}
                </span>
                <span className="absolute top-0.5 left-0.5 flex h-3.5 w-3.5 items-center justify-center rounded-full bg-black/60 text-[7px] text-white">
                  🔍
                </span>
              </div>
            ) : (
              <span className={cn("relative flex h-11 w-11 shrink-0 items-center justify-center rounded-[14px] border text-xl shadow-sm transition-all duration-300 group-hover:scale-105 sm:h-12 sm:w-12 sm:text-2xl", iconWellClass(s.category))}>
                {s.icon}
              </span>
            )}

            <span className="relative min-w-0 flex-1">
              <div className="flex items-center gap-1.5 flex-wrap">
                <span className="block truncate text-[14px] font-bold tracking-tight text-[var(--kv-ink)] transition-colors group-hover:text-[var(--theme-primary)] sm:text-[14.5px]">
                  {s.title[langKey]}
                </span>
                {s.image && (
                  <span className="overview-badge-emerald inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[9px] font-bold text-emerald-300 shrink-0">
                    📸 {s.badge ? s.badge[langKey] : (langKey === "hi" ? "रोग दृश्य" : langKey === "en" ? "Preview" : "रोग दृश्य")}
                  </span>
                )}
              </div>
              <span className="mt-0.5 block truncate text-[11.5px] font-medium text-[var(--kv-ink-soft)] transition-colors group-hover:text-[var(--kv-ink)] sm:text-[12.5px]">
                {s.sub[langKey]}
              </span>
            </span>

            <span className="relative flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[var(--kv-ink-soft)] backdrop-blur-xl transition-all duration-300 group-hover:border-[#0B6B45]/40 group-hover:bg-gradient-to-r group-hover:from-[#0B6B45] group-hover:via-[#059669] group-hover:to-[#0D9488] group-hover:text-white group-hover:shadow-[0_4px_14px_-2px_rgba(11,107,69,0.45)] group-hover:translate-x-0.5">
              →
            </span>
          </button>
        ))}
      </div>

      {/* Expand / Collapse All Topics Toggle on Recommended Tab */}
      {activeTab === "all" && (
        <div className="mt-4 flex justify-center">
          <button
            type="button"
            onClick={() => setShowAllTopics((v) => !v)}
            className="kv-chip inline-flex items-center gap-2 !px-4 !py-1.5 text-[12px]"
          >
            <span>
              {showAllTopics
                ? langKey === "hi"
                  ? "केवल मुख्य विषय दिखाएं"
                  : langKey === "en"
                  ? "Show featured topics"
                  : "केवळ मुख्य विषय दाखवा"
                : langKey === "hi"
                ? `सभी ${ALL_SUGGESTIONS.length} विषय देखें`
                : langKey === "en"
                ? `Explore all ${ALL_SUGGESTIONS.length} farm topics`
                : `सर्व ${ALL_SUGGESTIONS.length} विषय पहा`}
            </span>
            <span className="font-mono text-[11px]">{showAllTopics ? "↑" : "↓"}</span>
          </button>
        </div>
      )}

      <div className="mt-8 flex items-center justify-center gap-2 text-[10.5px] text-[var(--kv-ink-dim)] sm:text-[11px]">
        <div className="h-px w-10 bg-gradient-to-r from-transparent to-[var(--kv-veil-line)]" />
        <span className="font-medium tracking-wide">
          {langKey === "hi"
            ? "वैज्ञानिक कृषि मार्गदर्शन · लेबल खुराक व कृषि विज्ञान केंद्र (KVK) से परामर्श लें"
            : langKey === "en"
            ? "Scientific Agriculture Advisory · Verified with ICAR & State Agricultural Universities"
            : "शास्त्रीय कृषी मार्गदर्शन · अधिकृत लेबल डोस व कृषी विज्ञान केंद्र (KVK) सल्ला घ्या"}
        </span>
        <div className="h-px w-10 bg-gradient-to-l from-transparent to-[var(--kv-veil-line)]" />
      </div>

      {/* Enlarged Real Disease Image Inspection Modal */}
      {previewImage && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-md animate-fade-in"
          onClick={() => setPreviewImage(null)}
        >
          <div
            className="relative w-full max-w-lg overflow-hidden rounded-[28px] border border-[var(--theme-line)] bg-[var(--theme-surface)] p-5 text-[var(--kv-ink)] shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Header */}
            <div className="flex items-center justify-between pb-3 border-b border-[var(--theme-line)]">
              <div className="flex items-center gap-2">
                <span className="overview-badge-emerald inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold">
                  📸 {langKey === "hi" ? "वास्तविक रोग दृश्य पूर्वावलोकन" : langKey === "en" ? "Real Disease Visual Preview" : "वास्तविक रोग दृश्य पूर्वावलोकन"}
                </span>
              </div>
              <button
                type="button"
                autoFocus
                aria-label="Close preview"
                onClick={() => setPreviewImage(null)}
                className="flex h-8 w-8 items-center justify-center rounded-full border border-[var(--kv-chip-border)] bg-[var(--kv-chip-bg)] text-[var(--kv-ink-soft)] hover:bg-[var(--theme-raised)] hover:text-[var(--kv-ink)] transition-colors"
              >
                ✕
              </button>
            </div>

            {/* High-Resolution Preview Image */}
            <div className="relative mt-3.5 overflow-hidden rounded-[20px] border border-[var(--theme-line)] bg-black aspect-video max-h-[300px]">
              <img
                src={previewImage.url}
                alt={previewImage.title}
                className="h-full w-full object-contain"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-black/75 via-transparent to-transparent pointer-events-none" />
              <div className="absolute bottom-2.5 left-3 right-3 text-white">
                <div className="font-bold text-[15px] text-white drop-shadow-md">{previewImage.title}</div>
                <div className="text-[12px] text-white/85">{previewImage.sub}</div>
              </div>
            </div>

            {/* Advisory Action Button */}
            <div className="mt-4 flex flex-col gap-2">
              <button
                type="button"
                disabled={disabled}
                onClick={() => {
                  const q = previewImage.query;
                  setPreviewImage(null);
                  onPrompt(q);
                }}
                className="flex w-full items-center justify-center gap-2 rounded-2xl bg-[var(--theme-primary)] px-4 py-3 font-bold text-[var(--theme-primary-fg)] shadow-md hover:opacity-95 active:scale-[0.99] transition-all"
              >
                <span>
                  {langKey === "hi"
                    ? "यह प्रश्न पूछें व संपूर्ण फवारणी सलाह पाएं"
                    : langKey === "en"
                    ? "Ask & Get Complete Spray Advisory"
                    : "हा प्रश्न विचारून संपूर्ण फवारणी सल्ला मिळवा"}
                </span>
                <span>→</span>
              </button>
              <p className="text-center text-[10.5px] text-[var(--kv-ink-dim)]">
                {langKey === "hi"
                  ? "तुलना स्लाइडर, रासायनिक व जैविक फवारणी डोस उत्तर में उपलब्ध होंगे।"
                  : langKey === "en"
                  ? "Comparison slider, chemical & organic spray dosage provided in the answer."
                  : "तुलना स्लायडर, रासायनिक व जैविक फवारणी डोस उत्तरात उपलब्ध होतील."}
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
