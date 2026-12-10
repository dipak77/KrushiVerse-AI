import type { ChatResponse, VisionFeaturesTelemetry } from "../types";
import { scanImageBase64InBrowser } from "./image_scanner";

export interface ClientVisionResult extends ChatResponse {
  is_vision_diagnosis: boolean;
  crop_id: string;
  disease_id: string;
  confidence_score: number;
  severity_percentage: number;
}

const VISION_REFERENCE_IMAGES: Record<string, Array<{ url: string; title: string; caption: string; symptoms: string; credit: string; stage: string; tag: string; evidence: string; confidence: number }>> = {
  cotton: [
    { url: "/assets/crops_stagewise-disease/cotton_bollworm.webp", title: "कापूस - बोंड अळी प्रादुर्भाव संदर्भ (Illustrative)", caption: "गुलाबी बोंड अळी प्रादुर्भाव व लक्षणे. Illustration — not field photo.", symptoms: "बोंडांवर छिद्र, पाते गळणे व आतून विष्ठा.", credit: "KrushiVerse - Illustrative Reference (offline fallback, not field diagnosis)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "कापूस - निरोगी पीक संदर्भ (Illustrative)", caption: "निरोगी कापूस झाड व पाने.", symptoms: "निरोगी चकचकीत पाने, समसमान वाढ.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  soybean: [
    { url: "/assets/crops_stagewise-disease/soybean_mosaic.webp", title: "सोयाबीन - पिवळा मोझॅक संदर्भ (Illustrative)", caption: "सोयाबीन पिवळा मोझॅक विषाणू प्रादुर्भाव.", symptoms: "पानांवर पिवळे अनियमित चट्टे, शिरा हिरव्या राहणे व पाने आकसणे.", credit: "KrushiVerse - Illustrative Reference (offline fallback, not field diagnosis)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "सोयाबीन - निरोगी पीक संदर्भ (Illustrative)", caption: "निरोगी सोयाबीन पाने व वाढ.", symptoms: "निरोगी गडद हिरवी पाने व जोमदार वाढ.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  tomato: [
    { url: "/assets/crops_stagewise-disease/tomato_blight.webp", title: "टोमॅटो - अल्टरनेरिया करपा संदर्भ (Illustrative)", caption: "टोमॅटो अर्ली ब्लाईट / करपा लक्षणे.", symptoms: "पानांवर गोलाकार काळे-तपकिरी डाग, कडा पिवळ्या पडणे व फळकुज.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "टोमॅटो - निरोगी पीक संदर्भ (Illustrative)", caption: "निरोगी टोमॅटो झाड व पाने.", symptoms: "डागमुक्त पाने व निरोगी फळधारणा.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  pomegranate: [
    { url: "/assets/crops_stagewise-disease/pomegranate_blight.webp", title: "डाळिंब - तेल्या रोग संदर्भ (Illustrative)", caption: "डाळिंब तेलकट डाग / तेल्या लक्षणे.", symptoms: "पानांवर व फळांवर त्रिकोणी/अनियमित काळे तेलकट डाग व 'L' किंवा 'Y' आकाराचे तडे.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/pomegranate_healthy.webp", title: "डाळिंब - निरोगी फळ संदर्भ (Illustrative)", caption: "निरोगी चकचकीत डाळिंब फळे.", symptoms: "डागमुक्त चकचकीत साल व निरोगी पाने.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  grape: [
    { url: "/assets/crops_stagewise-disease/grape_mildew.webp", title: "द्राक्ष - भुरी रोग संदर्भ (Illustrative)", caption: "द्राक्ष पावडरी मिल्ड्यू (भुरी) लक्षणे.", symptoms: "पानांवर, मण्यांवर व घडावर पांढरट-राखाडी भुकटीचे थर.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/grape_healthy.webp", title: "द्राक्ष - निरोगी घड संदर्भ (Illustrative)", caption: "निरोगी द्राक्ष घड व पाने.", symptoms: "स्वच्छ चमकदार पाने व निरोगी मणी.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  sugarcane: [
    { url: "/assets/crops_stagewise-disease/sugarcane_borer.webp", title: "ऊस - पोंगा कीड / खोडकीड संदर्भ (Illustrative)", caption: "ऊस खोडकीड व मर लक्षणे.", symptoms: "मधला कोंब वाळणे (Dead heart), खोडावर छिद्रे.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/sugarcane_healthy.webp", title: "ऊस - निरोगी पीक संदर्भ (Illustrative)", caption: "निरोगी ऊस वाढ व फुटवे.", symptoms: "जाड कांड्या, रुंद हिरवी पाने व जोमदार वाढ.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  wheat: [
    { url: "/assets/crops_stagewise-disease/wheat_rust.webp", title: "गहू - तांबेरा रोग संदर्भ (Illustrative)", caption: "गहू तांबेरा (Rust) लक्षणे.", symptoms: "पानांवर नारिंगी, पिवळसर-तपकिरी किंवा काळ्या रंगाची भुकटी (प्युस्ट्यूल्स).", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/wheat_healthy.webp", title: "गहू - निरोगी ओंबी संदर्भ (Illustrative)", caption: "निरोगी गहू पीक व ओंब्या.", symptoms: "सोनेरी टपोऱ्या ओंब्या व निरोगी पाने.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  rice: [
    { url: "/assets/crops_stagewise-disease/rice_blast.webp", title: "भात - कडा करपा संदर्भ (Illustrative)", caption: "भात ब्लास्ट / करपा लक्षणे.", symptoms: "पानांवर दोन्ही टोकांना टोकदार डोळ्याच्या आकाराचे करडे-तपकिरी डाग.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/rice_healthy.webp", title: "भात - निरोगी लोंबी संदर्भ (Illustrative)", caption: "निरोगी भात पीक.", symptoms: "भरलेली सोनेरी लोंबी व हिरवे फुटवे.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  chilli: [
    { url: "/assets/crops_stagewise-disease/chilli_curl.webp", title: "मिरची - चुरडा-मुरडा व थ्रिप्स संदर्भ (Illustrative)", caption: "मिरची बोकड्या व रसशोषक कीड लक्षणे.", symptoms: "पाने वरच्या किंवा खालच्या बाजूने होडीसारखी आकसणे, झाड खुंटणे.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "मिरची - निरोगी झाड संदर्भ (Illustrative)", caption: "निरोगी मिरची पाने व फुले.", symptoms: "समसमान पाने, भरपूर फुलोरा व फळधारणा.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  onion: [
    { url: "/assets/crops_stagewise-disease/onion_purple.webp", title: "कांदा - जांभळा करपा संदर्भ (Illustrative)", caption: "कांदा पर्पल ब्लॉच (जांभळा करपा) लक्षणे.", symptoms: "पातीवर लांबट जांभळट-तपकिरी चट्टे, पाण्याचे ठिपके व शेंडे वाळणे.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "कांदा - निरोगी पात संदर्भ (Illustrative)", caption: "निरोगी कांदा पात व वाढ.", symptoms: "सरळ ताठ हिरवी पात व निरोगी गड्डा वाढ.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  general: [
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "पीक आरोग्य संदर्भ (Illustrative)", caption: "निरोगी वनस्पती संदर्भ.", symptoms: "हिरवीगार पाने, जोमदार वाढ व समसमान पोषण.", credit: "KrushiVerse - Illustrative Reference (offline fallback)", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
};

const DISEASE_METADATA: Record<string, {
  name_mr: string;
  name_hi: string;
  name_en: string;
  disease_id: string;
  disease_mr: string;
  disease_hi: string;
  disease_en: string;
  severity: number;
  spots: number;
  risk_mr: string;
  risk_hi: string;
  risk_en: string;
  urgency_mr: string;
  urgency_hi: string;
  urgency_en: string;
  symptoms_mr: string;
  symptoms_hi: string;
  symptoms_en: string;
  ipm_mr: string;
  ipm_hi: string;
  ipm_en: string;
  chemical_mr: string;
  chemical_hi: string;
  chemical_en: string;
  safety_mr: string;
  safety_hi: string;
  safety_en: string;
}> = {
  cotton: {
    name_mr: "कापूस (Cotton)",
    name_hi: "कपास (Cotton)",
    name_en: "Cotton",
    disease_id: "cotton_bollworm",
    disease_mr: "गुलाबी बोंड अळी व रसशोषक कीड प्रादुर्भाव",
    disease_hi: "गुलाबी सुंडी (Bollworm) एवं रसचूसक कीट",
    disease_en: "Pink Bollworm & Sucking Pest Infestation",
    severity: 14.5,
    spots: 8,
    risk_mr: "मध्यम ते गंभीर (Moderate-High Risk)",
    risk_hi: "मध्यम से गंभीर",
    risk_en: "Moderate-High Risk",
    urgency_mr: "पुढील २४ ते ४८ तासांत उपाययोजना करा",
    urgency_hi: "अगले 24-48 घंटों में उपचार करें",
    urgency_en: "Action recommended in next 24-48 hrs",
    symptoms_mr: "पानांवर व बोंडांवर प्रादुर्भावाची लक्षणे दिसत आहेत. बोंडात शिरण्यासाठी लहान छिद्रे व पाने आकसणे दिसून येत आहे.",
    symptoms_hi: "पत्तियों और डेंडों पर कीट का प्रकोप है। डेंडों में छेद व पत्तियां सिकुड़ने के लक्षण मौजूद हैं।",
    symptoms_en: "Visual signs of bollworm entry holes, square drop, and sucking pest leaf curling detected on foliage.",
    ipm_mr: "• एकरी ५-८ कामगंध सापळे (Pheromone Traps) उभारावेत.\n• १०-१२ पक्षी थांबे (Bird Perches) शेतात लावावेत.\n• ५% निंबोळी अर्क (Neem Extract) ५० मिली प्रति १५ लिटर पाण्यात मिसळून फवारावे.\n• ट्रायकोकार्ड (Trichogramma) २-३ कार्ड प्रति एकर लावावेत.",
    ipm_hi: "• प्रति एकड़ 5-8 फेरोमोन ट्रैप लगाएं।\n• 10-12 पक्षी आश्रय (Bird Perches) स्थापित करें।\n• 5% नीम तेल/अर्क 50ml प्रति 15 लीटर पानी में छिड़कें।\n• ट्राइकोग्रामा कार्ड 2-3 प्रति एकड़ लगाएं।",
    ipm_en: "• Install 5-8 Pheromone traps per acre.\n• Erect 10-12 T-shaped bird perches across the field.\n• Spray 5% Neem Seed Kernel Extract (50ml/15L water).\n• Release Trichogramma egg parasitoids (2-3 cards/acre).",
    chemical_mr: "• रासायनिक फवारणी हीउरिस्टिकवरून करू नये — पिकाची वाढीची अवस्था, हवामान व स्थानिक कृषी तज्ञांच्या (KVK) सल्ल्यानुसारच लेबल-प्रमाणित फवारणी करावी.",
    chemical_hi: "• हीउरिस्टिक अनुमान पर रासायनिक छिड़काव न करें — फसल अवस्था, मौसम व स्थानीय KVK कृषि अधिकारी की सलाह पर ही लेबल-सत्यापित छिड़काव करें।",
    chemical_en: "• No chemical dose from provisional heuristic — consult local KVK / Agriculture Officer for verified stage-specific CIBRC label recommendations.",
    safety_mr: "• काढणीपूर्व अंतर (PHI): १४ दिवस पाळावे.\n• फवारणी नेहमी सकाळी ९ पूर्वी किंवा दुपारी ४ नंतर शांत हवेत करावी.\n• मधमाश्या व परागीभवनाच्या सुरक्षेसाठी फुलोरा अवस्थेत कडक रसायने टाळावीत.",
    safety_hi: "• छिड़काव के बाद तुड़ाई पूर्व अंतर (PHI) 14 दिन रखें।\n• छिड़काव हमेशा सुबह 9 बजे से पहले या शाम को 4 बजे के बाद करें।\n• मधुमक्खियों की सुरक्षा के लिए तेज रसायनों से बचें।",
    safety_en: "• Pre-Harvest Interval (PHI): 14 days.\n• Spray during cool morning (before 9 AM) or late afternoon (after 4 PM).\n• Use protective gear (mask & gloves) during chemical application."
  },
  soybean: {
    name_mr: "सोयाबीन (Soybean)",
    name_hi: "सोयाबीन (Soybean)",
    name_en: "Soybean",
    disease_id: "soybean_yellow_mosaic",
    disease_mr: "पिवळा मोझॅक विषाणू (Yellow Mosaic Virus) व पांढरी माशी",
    disease_hi: "पीला मोज़ेक वायरस (Yellow Mosaic Virus) एवं सफेद मक्खी",
    disease_en: "Yellow Mosaic Virus & Whitefly Vector",
    severity: 16.2,
    spots: 11,
    risk_mr: "गंभीर प्रादुर्भाव (High Risk)",
    risk_hi: "गंभीर प्रकोप",
    risk_en: "High Risk",
    urgency_mr: "तात्काळ पांढऱ्या माशीचे नियंत्रण आवश्यक",
    urgency_hi: "सफेद मक्खी का तत्काल नियंत्रण जरूरी",
    urgency_en: "Immediate Vector Control Needed",
    symptoms_mr: "पानांवर अनियमित पिवळे-हिरवे चट्टे दिसत आहेत. पांढऱ्या माशीच्या संसर्गामुळे विषाणूचा फैलाव वेगाने होतो.",
    symptoms_hi: "पत्तियों पर अनियमित पीले धब्बे दिखाई दे रहे हैं। सफेद मक्खी द्वारा यह वायरस तेजी से फैलता है।",
    symptoms_en: "Irregular yellow patches along leaf veins detected. Spread by whitefly vector (Bemisia tabaci).",
    ipm_mr: "• बाधित रोगट झाडे तात्काळ उपटून जमिनीत गाडून नष्ट करावीत.\n• प्रति एकर १५-२० पिवळे चिकट सापळे (Yellow Sticky Traps) लावावेत.\n• ५% निंबोळी अर्क ५० मिली किंवा व्हर्टिसिलियम लेकानी ५० ग्रॅम प्रति पंप फवारावे.",
    ipm_hi: "• रोगग्रस्त पौधों को उखाड़कर तुरंत नष्ट करें।\n• प्रति एकड़ 15-20 पीले चिपचिपे ट्रैप लगाएं।\n• 5% नीम तेल 50ml प्रति 15 लीटर पंप छिड़कें।",
    ipm_en: "• Rogue out and bury heavily infected plants immediately.\n• Install 15-20 Yellow Sticky Traps per acre.\n• Spray 5% Neem Seed Kernel Extract or Verticillium lecanii (50g/pump).",
    chemical_mr: "• रासायनिक फवारणी हीउरिस्टिकवरून करू नये — पिकाची वाढीची अवस्था, हवामान व स्थानिक कृषी तज्ञांच्या (KVK) सल्ल्यानुसारच लेबल-प्रमाणित फवारणी करावी.",
    chemical_hi: "• हीउरिस्टिक अनुमान पर रासायनिक छिड़काव न करें — फसल अवस्था, मौसम व स्थानीय KVK कृषि अधिकारी की सलाह पर ही लेबल-सत्यापित छिड़काव करें।",
    chemical_en: "• No chemical dose from provisional heuristic — consult local KVK / Agriculture Officer for verified stage-specific CIBRC label recommendations.",
    safety_mr: "• एकाच रासायनिक गटाची औषधे सलग फवारू नयेत; गट बदलून फवारावे.\n• पावसाची शक्यता तपासून द्रावणात चांगल्या दर्जाचे सिलिकॉन स्टिकर (५ मिली) वापरावे.",
    safety_hi: "• कीटनाशकों का समूह बदल-बदल कर छिड़काव करें।\n• सिलिकॉन आधारित स्टिकर 5ml प्रति पंप अवश्य मिलाएं।",
    safety_en: "• Alternate chemical IRAC modes of action to prevent resistance.\n• Mix silicone super-spreader (5ml/pump) during rainy conditions."
  },
  tomato: {
    name_mr: "टोमॅटो (Tomato)",
    name_hi: "टमाटर (Tomato)",
    name_en: "Tomato",
    disease_id: "tomato_early_blight",
    disease_mr: "अल्टरनेरिया करपा (Early Blight) व फळकुज",
    disease_hi: "टमाटर अगेती झुलसा (Early Blight) व फल सड़न",
    disease_en: "Early Blight (Alternaria solani) & Fruit Rot",
    severity: 13.8,
    spots: 9,
    risk_mr: "मध्यम प्रादुर्भाव (Moderate Risk)",
    risk_hi: "मध्यम प्रकोप",
    risk_en: "Moderate Risk",
    urgency_mr: "पुढील २४ तासांत बुरशीनाशक फवारणी करा",
    urgency_hi: "अगले 24 घंटे में कवकनाशी का छिड़काव करें",
    urgency_en: "Fungicide spray needed in 24 hrs",
    symptoms_mr: "खालच्या पानांवर गोलाकार काळे-तपकिरी चक्राकार डाग (Target-board rings) दिसत आहेत व कडा पिवळ्या पडत आहेत.",
    symptoms_hi: "निचली पत्तियों पर गोल भूरे-काले छल्लेदार धब्बे और पीलापन दिखाई दे रहा है।",
    symptoms_en: "Concentric ring lesions (target-board spots) with chlorotic halos detected on leaves and stems.",
    ipm_mr: "• झाडाची खालची रोगट पाने छाटून नष्ट करावीत.\n• ठिबक सिंचनाचा वापर करून पानांवर पाणी उडणे टाळावे.\n• ट्रायकोडर्मा व्हिरिडी (Trichoderma viride) ५ ग्रॅम/लिटर द्रावणाची आळवणी व फवारणी करावी.",
    ipm_hi: "• नीचे की रोगग्रस्त पत्तियों को काटकर नष्ट करें।\n• ड्रिप सिंचाई का उपयोग करें ताकि पत्तियों पर पानी न पड़े।\n• ट्राइकोडर्मा 5 ग्राम प्रति लीटर पानी का छिड़काव करें।",
    ipm_en: "• Prune lower infected leaves to improve air circulation.\n• Avoid overhead sprinkler irrigation to keep foliage dry.\n• Apply Trichoderma viride bio-fungicide (5g/L).",
    chemical_mr: "• रासायनिक फवारणी हीउरिस्टिकवरून करू नये — पिकाची वाढीची अवस्था, हवामान व स्थानिक कृषी तज्ञांच्या (KVK) सल्ल्यानुसारच लेबल-प्रमाणित फवारणी करावी.",
    chemical_hi: "• हीउरिस्टिक अनुमान पर रासायनिक छिड़काव न करें — फसल अवस्था, मौसम व स्थानीय KVK कृषि अधिकारी की सलाह पर ही लेबल-सत्यापित छिड़काव करें।",
    chemical_en: "• No chemical dose from provisional heuristic — consult local KVK / Agriculture Officer for verified stage-specific CIBRC label recommendations.",
    safety_mr: "• काढणीपूर्वी ३ दिवस फवारणी थांबवावी (PHI = 3 days).\n• झाडाच्या सर्व भागांवर औषधाचा समसमान थर बसेल याची काळजी घ्यावी.",
    safety_hi: "• तुड़ाई से 3 दिन पहले छिड़काव बंद करें (PHI = 3 दिन)।",
    safety_en: "• Pre-Harvest Interval (PHI): 3 days.\n• Ensure thorough spray coverage on both upper and lower leaf surfaces."
  },
  pomegranate: {
    name_mr: "डाळिंब (Pomegranate)",
    name_hi: "अनार (Pomegranate)",
    name_en: "Pomegranate",
    disease_id: "pomegranate_bacterial_blight",
    disease_mr: "तेल्या रोग (Bacterial Blight / Xanthomonas)",
    disease_hi: "अनार तेल्या रोग (Bacterial Blight)",
    disease_en: "Bacterial Blight (Telya - Xanthomonas axonopodis)",
    severity: 18.5,
    spots: 14,
    risk_mr: "अति-गंभीर प्रादुर्भाव (Critical High Alert)",
    risk_hi: "अति-गंभीर प्रकोप",
    risk_en: "Critical High Alert",
    urgency_mr: "तातडीने जिवाणूनाशक व कॉपर फवारणी करा",
    urgency_hi: "तुरंत जीवाणुनाशक व कॉपर का छिड़काव करें",
    urgency_en: "Immediate Bactericide Action Required",
    symptoms_mr: "पानांवर व फळांवर काळे तेलकट डाग व 'L' किंवा 'Y' आकाराचे खोल तडे दिसून येत आहेत.",
    symptoms_hi: "पत्तियों और फलों पर काले तैलीय धब्बे और 'L'/'Y' आकार की दरारें दिख रही हैं।",
    symptoms_en: "Water-soaked oily dark angular spots with characteristic 'L' or 'Y' cracks on fruit pericarp.",
    ipm_mr: "• बाधित फांद्या व रोगट फळे बागेबाहेर नेऊन जाळून किंवा खड्ड्यात गाडून टाका.\n• छाटणीनंतर बोर्डो पेस्ट (१०%) छाटलेल्या भागांवर लावा.\n• बागेत पाण्याचा निचरा योग्य ठेवा आणि तणमुक्त ठेवा.",
    ipm_hi: "• रोगग्रस्त टहनियों और फलों को बगीचे से बाहर नष्ट करें।\n• छंटाई के बाद 10% बोर्डो पेस्ट लगाएं।",
    ipm_en: "• Collect and burn all infected fruits and twigs away from orchard.\n• Apply 10% Bordeaux paste on pruned cuts.\n• Maintain strict orchard sanitation and proper drainage.",
    chemical_mr: "• रासायनिक फवारणी हीउरिस्टिकवरून करू नये — पिकाची वाढीची अवस्था, हवामान व स्थानिक कृषी तज्ञांच्या (KVK) सल्ल्यानुसारच लेबल-प्रमाणित फवारणी करावी.",
    chemical_hi: "• हीउरिस्टिक अनुमान पर रासायनिक छिड़काव न करें — फसल अवस्था, मौसम व स्थानीय KVK कृषि अधिकारी की सलाह पर ही लेबल-सत्यापित छिड़काव करें।",
    chemical_en: "• No chemical dose from provisional heuristic — consult local KVK / Agriculture Officer for verified stage-specific CIBRC label recommendations.",
    safety_mr: "• कॉपरयुक्त फवारणी उन्हाच्या वेळी करू नये; पाने होरपळू शकतात.\n• फवारणीसाठी निर्जंतुक पाणी वापरावे.",
    safety_hi: "• तेज धूप में कॉपर का छिड़काव न करें।",
    safety_en: "• Avoid spraying copper compounds under intense direct sunlight to prevent phytotoxicity."
  },
  general: {
    name_mr: "पीक (General)",
    name_hi: "फसल (General)",
    name_en: "Crop (General)",
    disease_id: "not_covered",
    disease_mr: "अज्ञात / कव्हरेज नाही",
    disease_hi: "अज्ञात / कवरेज नहीं",
    disease_en: "Unknown / Not Covered",
    severity: 0,
    spots: 0,
    risk_mr: "अज्ञात",
    risk_hi: "अज्ञात",
    risk_en: "Unknown",
    urgency_mr: "कृपया पिकाचे नाव आणि 3 फोटो पाठवा",
    urgency_hi: "कृपया फसल का नाम और 3 फ़ोटो भेजें",
    urgency_en: "Please send crop name and 3 photos",
    symptoms_mr: "पिकाचे नाव अज्ञात असल्याने विशिष्ट लक्षणे देता येत नाहीत. कृपया पिकाचे नाव सांगा.",
    symptoms_hi: "फसल का नाम अज्ञात है, लक्षण नहीं बता सकते।",
    symptoms_en: "Cannot provide specific symptoms without crop name.",
    ipm_mr: "• पिकाचे नाव सांगा आणि 3 फोटो पाठवा.\n• स्वच्छ एक पान, चांगला प्रकाश.",
    ipm_hi: "• फसल का नाम बताएं और 3 फ़ोटो भेजें।",
    ipm_en: "• Please provide crop name and 3 photos (whole plant, close-up, underside).",
    chemical_mr: "",
    chemical_hi: "",
    chemical_en: "",
    safety_mr: "• रासायनिक डोस सध्या नाही.",
    safety_hi: "• रासायनिक डोस नहीं।",
    safety_en: "• No chemical dose yet."
  }
};

export function performClientVisionAnalysis(
  _imageBase64: string,
  query: string,
  lang: "mr" | "hi" | "en" = "mr",
  clientScan?: VisionFeaturesTelemetry | null
): ChatResponse {
  const startedAt = typeof performance !== "undefined" ? performance.now() : Date.now();
  const qLow = String(query || "").toLowerCase();
  let cropId: string = "general";
  // 28-crop detection (matches products/chat/data/crop_taxonomy.json)
  if (qLow.includes("सोयाबीन") || qLow.includes("soybean") || qLow.includes("मोझॅक") || qLow.includes("mosaic")) cropId = "soybean";
  else if (qLow.includes("टोमॅटो") || qLow.includes("tomato") || qLow.includes("करपा") || qLow.includes("blight")) cropId = "tomato";
  else if (qLow.includes("डाळिंब") || qLow.includes("pomegranate") || qLow.includes("तेल्या") || qLow.includes("telya")) cropId = "pomegranate";
  else if (qLow.includes("द्राक्ष") || qLow.includes("grape") || qLow.includes("भुरी") || qLow.includes("mildew")) cropId = "grape";
  else if (qLow.includes("ऊस") || qLow.includes("sugarcane") || qLow.includes("गन्ना") || qLow.includes("खोडकीड")) cropId = "sugarcane";
  else if (qLow.includes("गहू") || qLow.includes("wheat") || qLow.includes("तांबेरा") || qLow.includes("rust")) cropId = "wheat";
  else if (qLow.includes("भात") || qLow.includes("rice") || qLow.includes("धान") || qLow.includes("blast")) cropId = "rice";
  else if (qLow.includes("मिरची") || qLow.includes("chilli") || qLow.includes("मिर्च") || qLow.includes("चुरडा")) cropId = "chilli";
  else if (qLow.includes("कांदा") || qLow.includes("onion") || qLow.includes("प्याज") || qLow.includes("purple")) cropId = "onion";
  else if (qLow.includes("वांगी") || qLow.includes("brinjal") || qLow.includes("बैंगन")) cropId = "brinjal";
  else if (qLow.includes("केळी") || qLow.includes("banana") || qLow.includes("केला") || qLow.includes("sigatoka")) cropId = "banana";
  else if (qLow.includes("मका") || qLow.includes("maize") || qLow.includes("corn") || qLow.includes("फॉल आर्मी")) cropId = "maize";
  else if (qLow.includes("भुईमूग") || qLow.includes("groundnut") || qLow.includes("peanut") || qLow.includes("मूंगफली")) cropId = "groundnut";
  else if (qLow.includes("आले") || qLow.includes("ginger") || qLow.includes("अदरक")) cropId = "ginger";
  else if (qLow.includes("हळद") || qLow.includes("turmeric") || qLow.includes("हल्दी")) cropId = "turmeric";
  else if (qLow.includes("लसूण") || qLow.includes("garlic") || qLow.includes("लहसुन")) cropId = "garlic";
  else if (qLow.includes("आंबा") || qLow.includes("mango") || qLow.includes("आम")) cropId = "mango";
  else if (qLow.includes("सीताफळ") || qLow.includes("custard") || qLow.includes("annona")) cropId = "custard_apple";
  else if (qLow.includes("संत्रा") || qLow.includes("citrus") || qLow.includes("orange") || qLow.includes("मोसंबी")) cropId = "citrus";
  else if (qLow.includes("ज्वारी") || qLow.includes("sorghum") || qLow.includes("jowar")) cropId = "sorghum";
  else if (qLow.includes("बाजरी") || qLow.includes("bajra") || qLow.includes("pearl millet")) cropId = "bajra";
  else if (qLow.includes("मोहरी") || qLow.includes("mustard") || qLow.includes("सरसों")) cropId = "mustard";
  else if (qLow.includes("बटाटा") || qLow.includes("potato") || qLow.includes("आलू")) cropId = "potato";
  else if (qLow.includes("हरभरा") || qLow.includes("gram") || qLow.includes("chickpea") || qLow.includes("चना")) cropId = "gram";
  else if (qLow.includes("तूर") || qLow.includes("tur") || qLow.includes("pigeonpea") || qLow.includes("अरहर")) cropId = "tur";
  else if (qLow.includes("कापूस") || qLow.includes("cotton") || qLow.includes("कपास") || qLow.includes("बोंड")) cropId = "cotton";
  // else stays as "general" (initialized) — image-only asks for crop name, not fake cotton

  const kb = (DISEASE_METADATA as any)[cropId] || DISEASE_METADATA.general;
  const refImages = (VISION_REFERENCE_IMAGES as any)[cropId] || VISION_REFERENCE_IMAGES.general;

  const hasScan = Boolean(clientScan && typeof clientScan.vegetation_ratio === "number");
  const qualityFlags = hasScan && Array.isArray(clientScan?.quality_flags) ? clientScan!.quality_flags : [];
  const measuredSev = hasScan && clientScan?.is_plant && clientScan?.lesion_coverage_pct != null
    ? Number(Number(clientScan.lesion_coverage_pct).toFixed(1))
    : null;
  const unknownWord = lang === "hi" ? "अज्ञात" : lang === "en" ? "unknown" : "अज्ञात";
  const severityDisplay = measuredSev != null ? `~${measuredSev}%` : unknownWord;
  const scoreBasis = hasScan
    ? (lang === "hi" ? "क्लाइंट कैनवास पिक्सेल स्कैन (सर्वर पुष्टि बाकी)" : lang === "en" ? "client canvas pixel scan (server verification needed)" : "क्लायंट कॅनव्हास पिक्सेल स्कॅन (सर्व्हर पडताळणी बाकी)")
    : (lang === "hi" ? "फोटो मापा नहीं गया" : lang === "en" ? "photo was not measured" : "फोटो मोजलेला नाही");

  const cropName = lang === "hi" ? kb.name_hi : lang === "en" ? kb.name_en : kb.name_mr;
  const diseaseName = lang === "hi" ? kb.disease_hi : lang === "en" ? kb.disease_en : kb.disease_mr;
  const risk = lang === "hi" ? kb.risk_hi : lang === "en" ? kb.risk_en : kb.risk_mr;
  const urgency = lang === "hi" ? kb.urgency_hi : lang === "en" ? kb.urgency_en : kb.urgency_mr;
  const symptoms = lang === "hi" ? kb.symptoms_hi : lang === "en" ? kb.symptoms_en : kb.symptoms_mr;
  const ipm = lang === "hi" ? kb.ipm_hi : lang === "en" ? kb.ipm_en : kb.ipm_mr;
  const chemical = lang === "hi" ? kb.chemical_hi : lang === "en" ? kb.chemical_en : kb.chemical_mr;
  const safety = lang === "hi" ? kb.safety_hi : lang === "en" ? kb.safety_en : kb.safety_mr;

  const scanMetricLine = hasScan
    ? (lang === "hi"
        ? ` (वनस्पति ${Math.round((clientScan!.vegetation_ratio || 0) * 100)}%, प्रभावित भाग ${severityDisplay})`
        : lang === "en"
        ? ` (foliage ${Math.round((clientScan!.vegetation_ratio || 0) * 100)}%, affected area ${severityDisplay})`
        : ` (हिरवा भाग ${Math.round((clientScan!.vegetation_ratio || 0) * 100)}%, बाधित क्षेत्र ${severityDisplay})`)
    : "";

  const directAnswer = hasScan
    ? (lang === "hi"
        ? `🔬 **ऑफलाइन कैनवास फोटो स्कैन${scanMetricLine}:** सर्वर अनुपलब्ध है — कैनवास पिक्सेल जांच के साथ **${cropName}** पर संभावित **${diseaseName}** जानकारी दिखाई गई है (${scoreBasis})। सटीक सत्यापित निदान के लिए नेटवर्क आने पर पुनः भेजें।`
        : lang === "en"
        ? `🔬 **Offline canvas pixel scan${scanMetricLine}:** Server unavailable — client canvas metrics paired with **${cropName}** reference advisory (${diseaseName}). Retry when online for full VLM/KVK verification.`
        : `🔬 **ऑफलाइन कॅनव्हास फोटो स्कॅन${scanMetricLine}:** सर्व्हर उपलब्ध नसल्याने स्थानिक पिक्सेल तपासणीसह **${cropName}** साठी संभाव्य **${diseaseName}** मार्गदर्शन दिले आहे (${scoreBasis}). अचूक पडताळणीसाठी नेटवर्क आल्यावर पुन्हा प्रयत्न करा.`)
    : (lang === "hi"
        ? `🔬 **ऑफलाइन फोटो विश्लेषण (सर्वर से सत्यापन नहीं — फोटो का विश्लेषण नहीं हुआ):** आपके प्रश्न में **${cropName}** का उल्लेख है, इसलिए **${diseaseName}** की सामान्य जानकारी नीचे दी गई है। (विश्वास स्तर और तीव्रता: ${unknownWord}; ${scoreBasis} — कृपया बेहतर निदान हेतु सर्वर पर मूल फोटो पुनः भेजें)। नीचे IPM सामान्य सुझाव देखें।`
        : lang === "en"
        ? `🔬 **Offline photo scan (not server-verified — photo NOT analyzed):** Your query mentions **${cropName}**, so general info on **${diseaseName}** is shown below. (confidence and severity ${unknownWord}; ${scoreBasis} — please retry upload for server-verified diagnosis). See IPM guidance below.`
        : `🔬 **ऑफलाइन फोटो स्कॅन (सर्व्हर-सत्यापित नाही — फोटोचे विश्लेषण झालेले नाही):** तुमच्या प्रश्नात **${cropName}** चा उल्लेख आहे, म्हणून **${diseaseName}** ची सामान्य माहिती खाली दिली आहे. (विश्वास पातळी व तीव्रता ${unknownWord}; ${scoreBasis} — अचूक निदानासाठी फोटो पुन्हा अपलोड करा). खालील IPM सूचना पहा.`);

  const needsMorePhotosContent = lang === "hi"
    ? `• **3 फ़ोटो भेजें:** पूरा पौधा, प्रभावित पत्ती क्लोज़-अप, पत्ती की निचली सतह\n• साफ़ एक पत्ती, अच्छी रोशनी, फोकस — धुंधली/अंधेरी फ़ोटो से बचें\n• **रासायनिक डोस अभी नहीं** — मॉडल पुष्टि + फसल अवस्था के बाद ही लेबल-सत्यापित डोस\n• जिला KVK से संपर्क करें`
    : lang === "en"
    ? `• **Send 3 photos:** whole plant, affected close-up, leaf underside\n• One leaf, good light, in focus — avoid blurry/dark shots\n• **No chemical dose yet** — verified dose after model + stage + label check\n• Contact district KVK`
    : `• **3 फोटो पाठवा:** संपूर्ण झाड, बाधित पानाचा क्लोज-अप, पानाची खालची बाजू\n• एक पान, चांगला प्रकाश — अंधुक फोटो टाळा\n• **रासायनिक डोस सध्या नाही** — पडताळणीनंतरच लेबल-सत्यापित डोस\n• जिल्हा KVK शी संपर्क साधा`;

  const sections = [
    {
      title: lang === "hi" ? "🔬 हीउरिस्टिक स्कैन — अस्थायी अनुमान" : lang === "en" ? "🔬 Heuristic Scan — Provisional" : "🔬 हीउरिस्टिक स्कॅन — तात्पुरता अंदाज",
      icon: "🔬",
      color: "amber",
      content: lang === "hi"
        ? `• **संभावित रोग:** ${diseaseName}\n• **लक्षित फसल:** ${cropName}\n• **विश्वास स्तर:** **${unknownWord}** (${scoreBasis})\n• **अनुमानित तीव्रता:** **${severityDisplay}**\n• **जोखिम:** **${risk}**\n• **कार्यवाही:** **${urgency}** — पहले 3 फ़ोटो से पुष्टि लें`
        : lang === "en"
        ? `• **Possible condition:** ${diseaseName}\n• **Target crop:** ${cropName}\n• **Confidence:** **${unknownWord}** (${scoreBasis})\n• **Est. severity:** **${severityDisplay}**\n• **Risk:** **${risk}**\n• **Action:** **${urgency}** — verify with 3 photos`
        : `• **संभाव्य रोग:** ${diseaseName}\n• **लक्षित पीक:** ${cropName}\n• **विश्वास पातळी:** **${unknownWord}** (${scoreBasis})\n• **अंदाजित तीव्रता:** **${severityDisplay}**\n• **धोका:** **${risk}**\n• **कृती:** **${urgency}** — आधी 3 फोटोंनी पडताळा`
    },
    {
      title: lang === "hi" ? "🌿 संभावित लक्षण (हीउरिस्टिक)" : lang === "en" ? "🌿 Possible Symptoms (heuristic)" : "🌿 संभाव्य लक्षणे (हीउरिस्टिक)",
      icon: "🌿",
      color: "lime",
      content: symptoms + (lang === "hi" ? "\n\n> सामान्य फसल जानकारी, फोटो की सीधी माप नहीं।" : lang === "en" ? "\n\n> General crop info, not a direct photo measurement." : "\n\n> सामान्य माहिती, थेट फोटो मोजणी नाही.")
    },
    {
      title: lang === "hi" ? "🛡️ जैविक/सांस्कृतिक IPM — बिना रसायन" : lang === "en" ? "🛡️ Cultural/Biological IPM — no chemical yet" : "🛡️ जैविक/सांस्कृतिक IPM — रसायनाशिवाय",
      icon: "🛡️",
      color: "blue",
      content: ipm
    },
    {
      title: lang === "hi" ? "📸 अगला कदम — 3 फ़ोटो और सत्यापन" : lang === "en" ? "📸 Next steps — 3 photos & verification" : "📸 पुढील पाऊल — 3 फोटो व पडताळणी",
      icon: "📸",
      color: "purple",
      content: needsMorePhotosContent
    },
    {
      title: lang === "hi" ? "⚠️ सावधानी व विशेषज्ञ सलाह" : lang === "en" ? "⚠️ Safety & Expert Referral" : "⚠️ काळजी व तज्ञ सल्ला",
      icon: "⚠️",
      color: "amber",
      content: safety + (lang === "hi" ? "\n\n• **रासायनिक डोस हीउरिस्टिक से नहीं दिया गया** — पुष्टि के बाद ही लेबल+PHI/REI।" : lang === "en" ? "\n\n• **No chemical dose from heuristic** — verified dose with label+PHI/REI only after confirmation." : "\n\n• **हीउरिस्टिकमधून डोस नाही** — पडताळणीनंतरच लेबल+PHI/REI।")
    }
  ];

  const fullMarkdownAnswer = `## ${sections[0].title}\n${sections[0].content}\n\n` +
    `### ${sections[1].icon} ${sections[1].title}\n${sections[1].content}\n\n` +
    `### ${sections[2].icon} ${sections[2].title}\n${sections[2].content}\n\n` +
    `### ${sections[3].icon} ${sections[3].title}\n${sections[3].content}\n\n` +
    `### ${sections[4].icon} ${sections[4].title}\n${sections[4].content}\n\n` +
    `📌 *संदर्भ (हीउरिस्टिक): ICAR सामान्य IPM — निश्चित निदानासाठी 3 फोटो व KVK पडताळणी आवश्यक.*`;

  return {
    schema_version: "2.0",
    response_id: `resp_vis_${Date.now()}`,
    status: "needs_more_photos",
    kind: "crop_disease",
    language: lang,
    answer: `${directAnswer}\n\n${fullMarkdownAnswer}`,
    answer_clean: directAnswer,
    images: refImages as any,
    is_vision_diagnosis: true,
    is_neural_cv: false,
    is_heuristic: true,
    needs_more_photos: true,
    crop_id: cropId,
    disease_id: kb.disease_id,
    severity_percentage: measuredSev,
    severity_measured: hasScan,
    lesion_spots: hasScan ? (clientScan?.lesion_spot_count ?? null) : null,
    organ_detected: hasScan ? (clientScan?.organ_type ?? null) : null,
    organ_bbox: hasScan ? (clientScan?.organ_bbox ?? null) : null,
    visual_syndrome: hasScan ? (clientScan?.visual_syndrome ?? null) : null,
    route_taken: hasScan ? "client_canvas_offline_fallback" : "offline_heuristic",
    photo_quality: hasScan ? (qualityFlags.length ? "poor" : "ok") : undefined,
    quality_flags: qualityFlags,
    vision_features: hasScan ? clientScan! : null,
    offline_fallback: true,
    premium: {
      title: lang === "hi" ? `🔬 हीउरिस्टिक स्कैन — ${cropName} (पुष्टि शेष)` : lang === "en" ? `🔬 Heuristic Scan — ${cropName} (needs verification)` : `🔬 हीउरिस्टिक स्कॅन — ${cropName} (पडताळणी बाकी)`,
      direct_answer: directAnswer,
      type: "agri",
      sections: sections,
      images: refImages as any,
      reference: "KrushiVerse Offline Fallback — Illustrative only, not ICAR field diagnosis. Please retry upload for server-verified result.",
      raw_clean: fullMarkdownAnswer,
      meta: {
        intent: "vision_heuristic",
        confidence: null,
        evidence_mode: hasScan ? "client_canvas_offline" : "offline_heuristic_illustration",
        latency_ms: Math.round((typeof performance !== "undefined" ? performance.now() : Date.now()) - startedAt),
        latency_class: "local",
        cache_hit: false,
        device: hasScan ? "client-canvas-scanner" : "client-offline-fallback",
        mode: "vision_heuristic_needs_photos",
        neural: false,
        model_name: hasScan ? "KrushiVision-ClientCanvas-v1" : "KrushiVision-Offline-Heuristic",
        gateway_version: "2.0.0",
        diagnosed_crop: cropId,
        diagnosed_disease: kb.disease_id,
        severity_pct: measuredSev,
        severity_measured: hasScan,
        lesion_spots: hasScan ? (clientScan?.lesion_spot_count ?? null) : null,
        needs_more_photos: true,
      } as any,
    },
    summary: {
      title: lang === "hi" ? `🔬 ऑफलाइन फोटो स्कॅन — ${cropName}` : lang === "en" ? `🔬 Offline Photo Scan — ${cropName}` : `🔬 ऑफलाइन फोटो स्कॅन — ${cropName}`,
      answer: directAnswer,
      confidence: {
        level: "low",
        score: null,
        basis: hasScan ? "client_canvas_prescan" : "photo_not_analyzed"
      },
      urgency: "inspect_promptly"
    },
    latency_ms: Math.round((typeof performance !== "undefined" ? performance.now() : Date.now()) - startedAt),
    mode: "vision_heuristic_needs_photos",
    neural_used: false,
    gateway_version: "2.0.0",
  } as unknown as ChatResponse;
}

export async function performClientVisionAnalysisAsync(
  imageBase64: string,
  query: string,
  lang: "mr" | "hi" | "en" = "mr",
  precomputedScan?: VisionFeaturesTelemetry | null
): Promise<ChatResponse> {
  const scan = precomputedScan ?? (await scanImageBase64InBrowser(imageBase64).catch(() => null));
  return performClientVisionAnalysis(imageBase64, query, lang, scan);
}
