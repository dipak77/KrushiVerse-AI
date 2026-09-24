import { useState, useMemo } from "react";
import { cn } from "../lib/cn";

export interface SuggestionItem {
  id: string;
  category: "crops" | "weather" | "market" | "schemes" | "soil" | "general";
  icon: string;
  color: "emerald" | "sky" | "lime" | "amber" | "purple";
  title: { mr: string; hi: string; en: string };
  sub: { mr: string; hi: string; en: string };
  query: { mr: string; hi: string; en: string };
}

const ALL_SUGGESTIONS: SuggestionItem[] = [
  {
    id: "s1",
    category: "crops",
    icon: "🐛",
    color: "emerald",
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
    title: { mr: "टोमॅटो करपा व फळकुज", hi: "टमाटर झुलसा व फल सड़न", en: "Tomato Blight & Fruit Rot" },
    sub: { mr: "बुरशीनाशक फवारणी डोस", hi: "फफूंदनाशक स्प्रे डोज", en: "Fungicide Spray Dosage" },
    query: { mr: "टोमॅटो पिकावरील करपा आणि फळकुज रोगावर प्रभावी फवारणी औषध कोणते?", hi: "टमाटर में झुलसा और फल सड़न रोग के लिए सबसे अच्छा फफूंदनाशक कौन सा है?", en: "What is the best fungicide spray for tomato early and late blight?" },
  },
  {
    id: "s10",
    category: "crops",
    icon: "🌶️",
    color: "emerald",
    title: { mr: "मिरची चुरडा-मुरडा (बोकड्या)", hi: "मिर्च पत्ता मरोड़ व थ्रिप्स", en: "Chilli Leaf Curl & Thrips" },
    sub: { mr: "थ्रिप्स व कोळी नियंत्रण", hi: "थ्रिप्स व माइट रोकथाम", en: "Thrips & Mites Control" },
    query: { mr: "मिरचीवरील चुरडा-मुरडा (बोकड्या) रोग आणि थ्रिप्स नियंत्रणासाठी काय फवारावे?", hi: "मिर्च में पत्ता मरोड़ (मुरड़ा) और थ्रिप्स कीट के लिए क्या स्प्रे करें?", en: "How to control leaf curl virus, thrips, and mites in chilli crops?" },
  },
  {
    id: "s11",
    category: "crops",
    icon: "🍎",
    color: "emerald",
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
    title: { mr: "कापूस पातेगळ व पोषण", hi: "कपास फूल-कली झड़ना रोकें", en: "Cotton Square Drop Control" },
    sub: { mr: "प्लॅनोफिक्स व १३:००:४५", hi: "प्लानोफिक्स स्प्रे डोज", en: "Planofix & 13:00:45 Dose" },
    query: { mr: "कापसातील पातेगळ आणि फुलगळ रोखण्यासाठी कोणती फवारणी करावी व काय काळजी घ्यावी?", hi: "कपास में फूल और कलियां झड़ने से रोकने के लिए कौन सा स्प्रे करें?", en: "What spray and precautions are required to stop cotton square and flower drop?" },
  },
  {
    id: "s19",
    category: "crops",
    icon: "🌾",
    color: "emerald",
    title: { mr: "ऊस फुटवे व कांडी जाडी", hi: "गन्ना कल्ले व मोटाई खाद", en: "Sugarcane Tillers & Thickness" },
    sub: { mr: "फर्टिगेशन व मोठी बांधणी", hi: "फर्टिगेशन व मिट्टी चढ़ाना", en: "Fertigation & Earthing Up" },
    query: { mr: "उसाला जोमदार फुटवे येण्यासाठी आणि कांडी जाडी वाढवण्यासाठी खत व्यवस्थापन कसे करावे?", hi: "गन्ने में अधिक कल्ले निकालने और गन्ने की मोटाई बढ़ाने के लिए क्या खाद दें?", en: "What fertilizer management boosts sugarcane tillering and cane thickness?" },
  },
  {
    id: "s20",
    category: "crops",
    icon: "🧅",
    color: "emerald",
    title: { mr: "कांदा कंद फुगवण व ००:००:५०", hi: "प्याज कंद फुलाव व वजन", en: "Onion Bulb Sizing & 00:00:50" },
    sub: { mr: "००:००:५० + बोरॉन डोस", hi: "००:००:५० + बोरॉन डोज", en: "00:00:50 + Boron Dose" },
    query: { mr: "कांदा कंद फुगवण्यासाठी आणि वजन वाढवण्यासाठी कोणती फवारणी करावी?", hi: "प्याज का आकार बड़ा करने और कंद का वजन बढ़ाने के लिए कौन सा स्प्रे करें?", en: "What spray should be used for onion bulb sizing and weight enhancement?" },
  },
  {
    id: "s21",
    category: "crops",
    icon: "🌾",
    color: "emerald",
    title: { mr: "गहू तांबेरा व ओंबी भरणी", hi: "गेहूं रतुआ व बाली पोषण", en: "Wheat Rust & Grain Filling" },
    sub: { mr: "टिल्ट बुरशीनाशक डोस", hi: "टिल्ट फफूंदनाशक डोज", en: "Tilt Fungicide Treatment" },
    query: { mr: "गव्हावरील तांबेरा (Rust) आणि गंज रोगावर काय फवारावे?", hi: "गेहूं में पीला व भूरा रतुआ (Rust) रोग नियंत्रण के लिए क्या स्प्रे करें?", en: "What is the recommended fungicide for wheat rust and earhead filling?" },
  },
  {
    id: "s22",
    category: "crops",
    icon: "🌽",
    color: "emerald",
    title: { mr: "मका लष्करी अळी नियंत्रण", hi: "मक्का फॉल आर्मीवर्म", en: "Maize Fall Armyworm" },
    sub: { mr: "पोंगा फवारणी डोस", hi: "पोंगा स्प्रे विधि", en: "Whorl Application Dose" },
    query: { mr: "मक्यावरील लष्करी अळी (Fall Armyworm) च्या नियंत्रणासाठी सर्वोत्तम पोंगा फवारणी कोणती?", hi: "मक्का में फॉल आर्मीवर्म (सैनिक कीट) के नियंत्रण के लिए सबसे असरदार दवा कौन सी है?", en: "What is the best whorl spray treatment for fall armyworm in maize crops?" },
  },
  {
    id: "s23",
    category: "crops",
    icon: "🫘",
    color: "emerald",
    title: { mr: "हरभरा घाटे अळी नियंत्रण", hi: "चना फली छेदक इल्ली", en: "Gram Pod Borer Control" },
    sub: { mr: "इमामेक्टिन व कोराजन डोस", hi: "इमामेक्टिन स्प्रे डोज", en: "Emamectin & Coragen Dose" },
    query: { mr: "हरभरा पिकावरील घाटे अळीच्या नियंत्रणासाठी आणि भरपूर फुलोऱ्यासाठी काय करावे?", hi: "चने में फली छेदक (घाटे अळी) और अधिक फूल-फली के लिए क्या स्प्रे करें?", en: "How to control pod borer and promote heavy flowering in gram/chickpea?" },
  },
  {
    id: "s24",
    category: "crops",
    icon: "🥭",
    color: "emerald",
    title: { mr: "आंबा मोहर संरक्षण", hi: "आम बौर व माहू नियंत्रण", en: "Mango Blossom Protection" },
    sub: { mr: "तुडतुडे व भुरी रोग नियंत्रण", hi: "हॉपर व पाउडरी मिल्ड्यू", en: "Hopper & Powdery Mildew" },
    query: { mr: "आंब्यावरील मोहर संरक्षण, तुडतुडे (Hopper) आणि भुरी रोगाच्या नियंत्रणासाठी फवारणी सांगा", hi: "आम में बौर की सुरक्षा, भुनगा (हॉपर) और चूर्णी फफूंद (भूरी) नियंत्रण के लिए क्या स्प्रे करें?", en: "How to protect mango blossoms from hoppers and powdery mildew fungal attack?" },
  },
  {
    id: "s25",
    category: "crops",
    icon: "🍊",
    color: "emerald",
    title: { mr: "संत्रा-मोसंबी डिंक्या व कॅन्कर", hi: "संतरा-मौसमी गोंदिया व कैंकर", en: "Citrus Gummosis & Canker" },
    sub: { mr: "बोर्डो पेस्ट व आळवणी", hi: "बोर्डो लेप व रिडोमिल", en: "Bordeaux Paste & Drench" },
    query: { mr: "संत्रा व मोसंबी बागेतील डिंक्या (Gummosis) आणि कॅन्कर रोगावर काय उपाय करावा?", hi: "संतरा और मौसमी में डिंक्या (गोंदिया) और कैंकर रोग के नियंत्रण का अचूक उपाय क्या है?", en: "What is the treatment for gummosis and citrus canker in orange orchards?" },
  },
  {
    id: "s26",
    category: "crops",
    icon: "🥜",
    color: "emerald",
    title: { mr: "भुईमूग टिक्का व जिप्सम", hi: "मूंगफली टिक्का व जिप्सम", en: "Groundnut Tikka & Gypsum" },
    sub: { mr: "आऱ्या सुटताना खत नियोजन", hi: "सुई बनते समय खाद", en: "Pegging Stage Nutrition" },
    query: { mr: "भुईमुगावरील टिक्का रोगाचे नियंत्रण आणि आऱ्या सुटण्याच्या अवस्थेत जिप्सम खताचा वापर कसा करावा?", hi: "मूंगफली में टिक्का रोग की रोकथाम और पैगिंग के समय जिप्सम खाद का प्रयोग कैसे करें?", en: "How to manage tikka disease in groundnut and apply gypsum during pegging?" },
  },
  {
    id: "s27",
    category: "crops",
    icon: "🍈",
    color: "emerald",
    title: { mr: "सीताफळ पिठ्या ढेकूण", hi: "सीताफल मिलीबग नियंत्रण", en: "Custard Apple Mealybug" },
    sub: { mr: "फळ काळे पडणे व उपाय", hi: "फल काला पड़ना रोकथाम", en: "Fruit Blackening & Spray" },
    query: { mr: "सीताफळावरील पिठ्या ढेकूण (Mealybug) आणि फळ काळे पडण्यावर काय फवारावे?", hi: "सीताफल (शरीफा) में मिलीबग कीट और फल काले पड़ने पर कौन सी दवा डालें?", en: "How to control mealybug pest and fruit blackening in custard apple?" },
  },
  {
    id: "s28",
    category: "crops",
    icon: "🧄",
    color: "emerald",
    title: { mr: "लसूण जांभळा करपा व कंद फुगवण", hi: "लहसुन झुलसा व कंद फुलाव", en: "Garlic Blotch & Bulb Growth" },
    sub: { mr: "कस्टोडिया व ००:००:५०", hi: "फफूंदनाशक व पोटाश", en: "Fungicide & Potash Dose" },
    query: { mr: "लसूण पिकातील जांभळा करपा नियंत्रण आणि कंद मोठा होण्यासाठी काय फवारावे?", hi: "लहसुन में जामुनी धब्बा (झुलसा) नियंत्रण और कंद मोटा करने के लिए क्या डालें?", en: "What spray prevents purple blotch and increases bulb size in garlic?" },
  },
  {
    id: "s29",
    category: "crops",
    icon: "🫘",
    color: "emerald",
    title: { mr: "तूर मर रोग व शेंगमाशी", hi: "तुअर उकठा व फली मक्खी", en: "Tur Wilt & Pod Fly" },
    sub: { mr: "ट्रायकोडर्मा व कोराजन डोस", hi: "ट्राइकोडर्मा व कीटनाशक", en: "Trichoderma & Pod Spray" },
    query: { mr: "तुरीवरील मर रोग (Fusarium Wilt) आणि शेंगमाशीच्या नियंत्रणासाठी काय उपाय करावा?", hi: "अरहर (तुअर) में उकठा रोग और फली मक्खी से बचाव के लिए क्या उपाय करें?", en: "How to prevent Fusarium wilt and pod fly insect damage in tur/pigeonpea?" },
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
  { id: "general", label: { mr: "सामान्य व संशोधन", hi: "सामान्य व रिसर्च", en: "General & Research" } },
  { id: "crops", label: { mr: "पिके व कीड", hi: "फसल और कीट", en: "Crops & Pests" } },
  { id: "weather", label: { mr: "हवामान", hi: "मौसम", en: "Weather" } },
  { id: "market", label: { mr: "बाजार भाव", hi: "मंडी भाव", en: "Market Rates" } },
  { id: "schemes", label: { mr: "सरकारी योजना", hi: "सरकारी योजनाएं", en: "Govt Schemes" } },
  { id: "soil", label: { mr: "माती व खते", hi: "मिट्टी व खाद", en: "Soil & Fertilizer" } },
];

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
  const langKey = (language === "hi" ? "hi" : language === "en" ? "en" : "mr") as "mr" | "hi" | "en";

  const greetingName = userName?.split(/\s+/)[0] || (langKey === "hi" ? "किसान मित्र" : langKey === "en" ? "Farmer Friend" : "शेतकरी मित्र");

  const filtered = useMemo(() => {
    if (activeTab === "all") return ALL_SUGGESTIONS;
    return ALL_SUGGESTIONS.filter((s) => s.category === activeTab);
  }, [activeTab]);

  return (
    <div className="relative mx-auto flex min-h-full w-full max-w-[820px] flex-col justify-center px-4 py-6 sm:px-6 sm:py-10">
      {/* Premium mesh + grain empty-state backdrop — CSS only, no external fetches */}
      <div className="pointer-events-none absolute inset-0 -z-10 overflow-hidden rounded-[28px]">
        <div className="absolute inset-0 mesh-hero opacity-[0.38]" />
        <div className="absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-[var(--theme-canvas)]/40" />
        {/* floating crop art placeholders — gradient + emoji, zero network */}
        <div className="absolute -top-6 left-[8%] h-24 w-24 rounded-full bg-[radial-gradient(circle_at_center,rgba(214,255,58,0.16),transparent_70%)] blur-[16px]" />
        <div className="absolute top-[18%] right-[6%] h-20 w-20 rounded-full bg-[radial-gradient(circle_at_center,rgba(0,201,80,0.14),transparent_70%)] blur-[14px]" />
        <div className="absolute bottom-[12%] left-[18%] hidden h-16 w-16 rounded-full bg-[radial-gradient(circle_at_center,rgba(52,211,153,0.10),transparent_70%)] blur-[12px] sm:block" />
      </div>
      {/* Brand Hero — premium glass orb with mesh */}
      <div className="text-center">
        <div className="relative mx-auto mb-6 h-20 w-20 sm:mb-8 sm:h-24 sm:w-24">
          <div className="absolute inset-[-16px] rounded-full bg-gradient-to-br from-emerald-500/20 via-[#D6FF3A]/15 to-transparent blur-2xl animate-pulse" />
          <div className="orb-wrap relative h-full w-full flex items-center justify-center rounded-3xl border border-[#D6FF3A]/30 bg-gradient-to-br from-[#D6FF3A]/15 via-emerald-500/10 to-transparent shadow-[0_0_40px_-10px_rgba(214,255,58,0.3)] backdrop-blur-xl">
            <svg width="48" height="48" viewBox="0 0 512 512" fill="none" className="h-12 w-12 sm:h-14 sm:w-14">
              <path d="M 180 400 C 210 320, 250 220, 310 120" stroke="#4ade80" strokeWidth="20" strokeLinecap="round" />
              <path d="M 210 330 C 130 330, 110 260, 180 230 C 230 260, 230 310, 210 330 Z" fill="#D6FF3A" />
              <path d="M 245 240 C 170 210, 170 140, 230 130 C 265 170, 260 220, 245 240 Z" fill="#34d399" />
              <path d="M 285 160 C 240 110, 260 60, 305 75 C 320 110, 305 145, 285 160 Z" fill="#D6FF3A" />
              <path d="M 305 130 C 360 80, 405 110, 375 160 C 335 165, 315 145, 305 130 Z" fill="#4ade80" />
              <path d="M 270 220 C 350 200, 400 240, 360 280 C 310 280, 280 245, 270 220 Z" fill="#D6FF3A" />
              <path d="M 230 300 C 320 310, 350 370, 280 370 C 240 355, 230 330, 230 300 Z" fill="#34d399" />
            </svg>
          </div>
        </div>

        <h1 className="font-display text-[1.85rem] font-bold leading-[1.1] tracking-tight text-white sm:text-[2.5rem]">
          {langKey === "hi" ? "नमस्कार," : langKey === "en" ? "Welcome," : "नमस्कार,"}{" "}
          <span className="brand-text relative inline-block">
            {greetingName}
            <span className="absolute -bottom-1 left-0 right-0 h-[2px] bg-gradient-to-r from-transparent via-[#D6FF3A]/40 to-transparent" />
          </span>
        </h1>
        <p className="mx-auto mt-3 max-w-[26rem] text-[13.5px] leading-relaxed text-zinc-400 sm:mt-4 sm:max-w-md sm:text-[14.5px]">
          {langKey === "hi"
            ? "फसल, कीट-बीमारी, मौसम, मंडी भाव या सरकारी योजना — नीचे चुनें या प्रश्न लिखें।"
            : langKey === "en"
            ? "Crops, pests, weather, market rates, or government schemes — select below or type your question."
            : "पिक, रोग, हवामान, बाजारभाव किंवा योजना — खाली निवडा किंवा प्रश्न विचारण्यासाठी टाइप करा."}
        </p>

        <div className="mx-auto mt-4 flex items-center justify-center gap-2">
          <span className="flex items-center gap-1.5 rounded-full border border-[#D6FF3A]/20 bg-[#D6FF3A]/10 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-[#D6FF3A] backdrop-blur-xl">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#D6FF3A]" /> Live • Edge Neural • 18.12M
          </span>
        </div>
      </div>

      {/* Category Tabs Filter */}
      <div className="mt-8 flex items-center justify-start gap-1.5 overflow-x-auto no-scrollbar pb-1 sm:justify-center">
        {CATEGORY_TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={`shrink-0 rounded-full px-3.5 py-1.5 text-[12px] font-semibold transition-all ${
              activeTab === tab.id
                ? "bg-[#D6FF3A] text-black shadow-[0_0_16px_rgba(214,255,58,0.35)]"
                : "border border-white/[0.06] bg-white/[0.03] text-zinc-400 hover:border-white/10 hover:text-white"
            }`}
          >
            {tab.label[langKey]}
          </button>
        ))}
      </div>

      {/* Recommended Question Bento Grid */}
      <div className="mt-5 grid grid-cols-1 gap-2.5 sm:grid-cols-2 sm:gap-3">
        {filtered.map((s) => (
          <button
            key={s.id}
            type="button"
            disabled={disabled}
            onClick={() => onPrompt(s.query[langKey])}
            className={cn(
              "group bento-card relative flex items-center gap-3.5 overflow-hidden rounded-[20px] border border-white/[0.06] bg-gradient-to-br from-white/[0.04] to-white/[0.02] p-4 text-left backdrop-blur-[20px] transition-all duration-300 sm:p-4.5",
              disabled
                ? "opacity-50 cursor-not-allowed"
                : "hover:border-[#D6FF3A]/25 hover:from-white/[0.07] hover:to-white/[0.03] hover:shadow-[0_8px_32px_-12px_rgba(0,0,0,0.6),0_0_0_1px_rgba(214,255,58,0.1)_inset] hover:-translate-y-0.5 active:translate-y-0 active:scale-[0.99]"
            )}
          >
            <span className="relative flex h-11 w-11 shrink-0 items-center justify-center rounded-[14px] border border-white/[0.06] bg-gradient-to-br from-white/[0.08] to-white/[0.02] text-xl shadow-[inset_0_1px_0_0_rgba(255,255,255,0.06)] backdrop-blur-xl transition-transform duration-300 group-hover:scale-105 group-hover:border-[#D6FF3A]/30 sm:h-12 sm:w-12 sm:text-2xl">
              {s.icon}
            </span>
            <span className="relative min-w-0 flex-1">
              <span className="block truncate text-[13.5px] font-bold tracking-tight text-zinc-100 transition-colors group-hover:text-white sm:text-[14.5px]">
                {s.title[langKey]}
              </span>
              <span className="mt-0.5 block truncate text-[11.5px] font-medium text-zinc-500 transition-colors group-hover:text-zinc-400 sm:text-[12.5px]">
                {s.sub[langKey]}
              </span>
            </span>
            <span className="relative flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-white/[0.06] bg-white/[0.04] text-zinc-500 backdrop-blur-xl transition-all duration-300 group-hover:border-[#D6FF3A]/40 group-hover:bg-[#D6FF3A] group-hover:text-black group-hover:shadow-[0_0_14px_rgba(214,255,58,0.5)]">
              →
            </span>
          </button>
        ))}
      </div>

      <div className="mt-8 flex items-center justify-center gap-2 text-[10.5px] text-zinc-600 sm:text-[11px]">
        <div className="h-px w-10 bg-gradient-to-r from-transparent to-white/10" />
        <span className="font-medium tracking-wide">
          {langKey === "hi"
            ? "सामान्य मार्गदर्शन · लेबल खुराक और स्थानीय विशेषज्ञ से परामर्श करें"
            : langKey === "en"
            ? "General guidance · Verify label doses with local agricultural officer"
            : "सामान्य मार्गदर्शन · लेबल डोस व स्थानिक तज्ज्ञांचा सल्ला घ्या"}
        </span>
        <div className="h-px w-10 bg-gradient-to-l from-transparent to-white/10" />
      </div>
    </div>
  );
}
