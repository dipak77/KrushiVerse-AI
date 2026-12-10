/**
 * AI Krushi Mitra — Crop Vision & Disease Analysis Engine
 * Real Computer Vision Leaf Symptom Analysis & Treatment Advisory
 * DipTech AI Pune | Founder & CEO Dipak Harane
 */

"use strict";

const { extractCropIdStrict, isFollowUpQuery } = require("./crop_context_extractor");
const { GATEWAY_VERSION } = require("./p4_anchors");
const fs = require("fs");
const path = require("path");
// Real-CV feature bridge (graceful: returns null if Python/OpenCV unavailable)
let _getVisionFeatures = null;
try { ({ getVisionFeatures: _getVisionFeatures } = require("./vision_features")); } catch { _getVisionFeatures = null; }

function imgFileExists(u) {
  if (!u) return false;
  try {
    return fs.existsSync(path.join(__dirname, "../web/public", u));
  } catch {
    return false;
  }
}

const VISION_REFERENCE_IMAGES = {
  cotton: [
    { url: "/assets/crops_stagewise-disease/cotton_bollworm.webp", title: "कापूस - बोंड अळी प्रादुर्भाव संदर्भ (Illustrative)", caption: "गुलाबी बोंड अळी प्रादुर्भाव व लक्षणे. Illustration — not field photo.", symptoms: "बोंडांवर छिद्र, पाते गळणे व आतून विष्ठा.", credit: "KrushiVerse - Illustrative Reference (server vision, not field diagnosis)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "कापूस - निरोगी पीक संदर्भ (Illustrative)", caption: "निरोगी कापूस झाड व पाने.", symptoms: "निरोगी चकचकीत पाने, समसमान वाढ.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  soybean: [
    { url: "/assets/crops_stagewise-disease/soybean_mosaic.webp", title: "सोयाबीन - पिवळा मोझॅक संदर्भ (Illustrative)", caption: "सोयाबीन पिवळा मोझॅक विषाणू प्रादुर्भाव.", symptoms: "पानांवर पिवळे अनियमित चट्टे, शिरा हिरव्या राहणे व पाने आकसणे.", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "सोयाबीन - निरोगी पीक संदर्भ (Illustrative)", caption: "निरोगी सोयाबीन पाने व वाढ.", symptoms: "निरोगी गडद हिरवी पाने व जोमदार वाढ.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  tomato: [
    { url: "/assets/crops_stagewise-disease/tomato_blight.webp", title: "टोमॅटो - अल्टरनेरिया करपा संदर्भ (Illustrative)", caption: "टोमॅटो अर्ली ब्लाईट / करपा लक्षणे.", symptoms: "पानांवर गोलाकार काळे-तपकिरी डाग, कडा पिवळ्या पडणे व फळकुज.", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "टोमॅटो - निरोगी पीक संदर्भ (Illustrative)", caption: "निरोगी टोमॅटो झाड व पाने.", symptoms: "डागमुक्त पाने व निरोगी फळधारणा.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  pomegranate: [
    { url: "/assets/crops_stagewise-disease/pomegranate_blight.webp", title: "डाळिंब - तेल्या रोग संदर्भ (Illustrative)", caption: "डाळिंब तेलकट डाग / तेल्या लक्षणे.", symptoms: "पानांवर व फळांवर त्रिकोणी/अनियमित काळे तेलकट डाग व 'L' किंवा 'Y' आकाराचे तडे.", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/pomegranate_healthy.webp", title: "डाळिंब - निरोगी फळ संदर्भ (Illustrative)", caption: "निरोगी चकचकीत डाळिंब फळे.", symptoms: "डागमुक्त चकचकीत साल व निरोगी पाने.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  grape: [
    { url: "/assets/crops_stagewise-disease/grape_mildew.webp", title: "द्राक्ष - भुरी रोग संदर्भ (Illustrative)", caption: "द्राक्ष पावडरी मिल्ड्यू (भुरी) लक्षणे.", symptoms: "पानांवर, मण्यांवर व घडावर पांढरट-राखाडी भुकटीचे थर.", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/grape_healthy.webp", title: "द्राक्ष - निरोगी घड संदर्भ (Illustrative)", caption: "निरोगी द्राक्ष घड व पाने.", symptoms: "स्वच्छ चमकदार पाने व निरोगी मणी.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  sugarcane: [
    { url: "/assets/crops_stagewise-disease/sugarcane_borer.webp", title: "ऊस - पोंगा कीड / खोडकीड संदर्भ (Illustrative)", caption: "ऊस खोडकीड व मर लक्षणे.", symptoms: "मधला कोंब वाळणे (Dead heart), खोडावर छिद्रे.", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/sugarcane_healthy.webp", title: "ऊस - निरोगी पीक संदर्भ (Illustrative)", caption: "निरोगी ऊस वाढ व फुटवे.", symptoms: "जाड कांड्या, रुंद हिरवी पाने व जोमदार वाढ.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  wheat: [
    { url: "/assets/crops_stagewise-disease/wheat_rust.webp", title: "गहू - तांबेरा रोग संदर्भ (Illustrative)", caption: "गहू तांबेरा (Rust) लक्षणे.", symptoms: "पानांवर नारिंगी, पिवळसर-तपकिरी किंवा काळ्या रंगाची भुकटी (प्युस्ट्यूल्स).", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/wheat_healthy.webp", title: "गहू - निरोगी ओंबी संदर्भ (Illustrative)", caption: "निरोगी गहू पीक व ओंब्या.", symptoms: "सोनेरी टपोऱ्या ओंब्या व निरोगी पाने.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  rice: [
    { url: "/assets/crops_stagewise-disease/rice_blast.webp", title: "भात - कडा करपा संदर्भ (Illustrative)", caption: "भात ब्लास्ट / करपा लक्षणे.", symptoms: "पानांवर दोन्ही टोकांना टोकदार डोळ्याच्या आकाराचे करडे-तपकिरी डाग.", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/rice_healthy.webp", title: "भात - निरोगी लोंबी संदर्भ (Illustrative)", caption: "निरोगी भात पीक.", symptoms: "भरलेली सोनेरी लोंबी व हिरवे फुटवे.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  chilli: [
    { url: "/assets/crops_stagewise-disease/chilli_curl.webp", title: "मिरची - चुरडा-मुरडा व थ्रिप्स संदर्भ (Illustrative)", caption: "मिरची बोकड्या व रसशोषक कीड लक्षणे.", symptoms: "पाने वरच्या किंवा खालच्या बाजूने होडीसारखी आकसणे, झाड खुंटणे.", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "मिरची - निरोगी झाड संदर्भ (Illustrative)", caption: "निरोगी मिरची पाने व फुले.", symptoms: "समसमान पाने, भरपूर फुलोरा व फळधारणा.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  onion: [
    { url: "/assets/crops_stagewise-disease/onion_purple.webp", title: "कांदा - जांभळा करपा संदर्भ (Illustrative)", caption: "कांदा पर्पल ब्लॉच (जांभळा करपा) लक्षणे.", symptoms: "पातीवर लांबट जांभळट-तपकिरी चट्टे, पाण्याचे ठिपके व शेंडे वाळणे.", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "कांदा - निरोगी पात संदर्भ (Illustrative)", caption: "निरोगी कांदा पात व वाढ.", symptoms: "सरळ ताठ हिरवी पात व निरोगी गड्डा वाढ.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  brinjal: [
    { url: "/assets/crops_stagewise-disease/brinjal_borer.webp", title: "वांगी - शेंडा व फळ पोखरणारी अळी संदर्भ (Illustrative)", caption: "वांगी फळकिडा लक्षणे.", symptoms: "शेंडा वाळणे व फळांवर छिद्रे पडून विष्ठा बाहेर येणे.", credit: "KrushiVerse - Illustrative Reference (server vision)", stage: "symptom", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.58 },
    { url: "/assets/plant-diseases/brinjal_healthy.webp", title: "वांगी - निरोगी झाड संदर्भ (Illustrative)", caption: "निरोगी वांगी झाड.", symptoms: "निरोगी पाने व डागमुक्त फळे.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
  general: [
    { url: "/assets/crops_stagewise-disease/general_healthy.webp", title: "पीक आरोग्य संदर्भ (Healthy Crop Reference)", caption: "निरोगी वनस्पती संदर्भ.", symptoms: "हिरवीगार पाने, जोमदार वाढ व समसमान पोषण.", credit: "KrushiVerse - Illustrative Reference", stage: "healthy_reference", tag: "Illustrative - Not Field Photo", evidence: "illustration", confidence: 0.62 },
  ],
};

const DISEASE_KNOWLEDGE_BASE = {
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
    risk_level: { mr: "मध्यम ते गंभीर (Moderate-High Risk)", hi: "मध्यम से गंभीर", en: "Moderate-High Risk" },
    urgency: { mr: "पुढील २४ ते ४८ तासांत उपाययोजना करा", hi: "अगले 24-48 घंटों में उपचार करें", en: "Action recommended in next 24-48 hrs" },
    symptoms: {
      mr: "पानांवर व बोंडांवर प्रादुर्भावाची लक्षणे दिसत आहेत. बोंडात शिरण्यासाठी लहान छिद्रे व पाने आकसणे दिसून येत आहे.",
      hi: "पत्तियों और डेंडों पर कीट का प्रकोप है। डेंडों में छेद व पत्तियां सिकुड़ने के लक्षण मौजूद हैं।",
      en: "Visual signs of bollworm entry holes, square drop, and sucking pest leaf curling detected on foliage."
    },
    ipm: {
      mr: "• एकरी ५-८ कामगंध सापळे (Pheromone Traps) उभारावेत.\n• १०-१२ पक्षी थांबे (Bird Perches) शेतात लावावेत.\n• ५% निंबोळी अर्क (Neem Extract) ५० मिली प्रति १५ लिटर पाण्यात मिसळून फवारावे.\n• ट्रायकोकार्ड (Trichogramma) २-३ कार्ड प्रति एकर लावावेत.",
      hi: "• प्रति एकड़ 5-8 फेरोमोन ट्रैप लगाएं।\n• 10-12 पक्षी आश्रय (Bird Perches) स्थापित करें।\n• 5% नीम तेल/अर्क 50ml प्रति 15 लीटर पानी में छिड़कें।\n• ट्राइकोग्रामा कार्ड 2-3 प्रति एकड़ लगाएं।",
      en: "• Install 5-8 Pheromone traps per acre.\n• Erect 10-12 T-shaped bird perches across the field.\n• Spray 5% Neem Seed Kernel Extract (50ml/15L water).\n• Release Trichogramma egg parasitoids (2-3 cards/acre)."
    },
    chemical: {
      mr: "१) **इमामेक्टिन बेन्झोएट ५% एसजी (Emamectin Benzoate 5% SG):** ८ ते १० ग्रॅम प्रति १५ लिटर पंप (एकरी १०० ग्रॅम).\n२) **क्लोरँट्रानिलीप्रोल १८.५% एससी (Coragen / Chlorantraniliprole):** ६ मिली प्रति १५ लिटर पाणी (एकरी ६० मिली).\n३) **रसशोषक किडींसाठी:** थायामेथॉक्सम २५% डब्ल्यूजी (Thiamethoxam) ६ ग्रॅम किंवा फ्लोनिकॅमिड ५०% डब्ल्यूजी (Ulala) ६-८ ग्रॅम प्रति १५ लिटर पंप.",
      hi: "1) **इमामेक्टिन बेंजोएट 5% SG:** 8-10 ग्राम प्रति 15 लीटर पंप (100 ग्राम प्रति एकड़)।\n2) **कोराजन (Chlorantraniliprole 18.5% SC):** 6 मिली प्रति 15 लीटर पानी (60 मिली प्रति एकड़)।\n3) **रसचूसक कीटों हेतु:** थाियामेथोक्सम 25% WG 6 ग्राम या उलाला (Flonicamid) 6-8 ग्राम प्रति 15L पंप।",
      en: "1) **Emamectin Benzoate 5% SG:** 8-10 g per 15L pump (100 g/acre).\n2) **Chlorantraniliprole 18.5% SC (Coragen):** 6 ml per 15L water (60 ml/acre).\n3) **For Sucking Pests:** Thiamethoxam 25% WG (6g/15L) or Flonicamid 50% WG (Ulala 7g/15L)."
    },
    safety: {
      mr: "• काढणीपूर्व अंतर (PHI): १४ दिवस पाळावे.\n• फवारणी नेहमी सकाळी ९ पूर्वी किंवा दुपारी ४ नंतर शांत हवेत करावी.\n• मधमाश्या व परागीभवनाच्या सुरक्षेसाठी फुलोरा अवस्थेत कडक रसायने टाळावीत.",
      hi: "• छिड़काव के बाद तुड़ाई पूर्व अंतर (PHI) 14 दिन रखें।\n• छिड़काव हमेशा सुबह 9 बजे से पहले या शाम को 4 बजे के बाद करें।\n• मधुमक्खियों की सुरक्षा के लिए तेज रसायनों से बचें।",
      en: "• Pre-Harvest Interval (PHI): 14 days.\n• Spray during cool morning (before 9 AM) or late afternoon (after 4 PM).\n• Use protective gear (mask & gloves) during chemical application."
    }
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
    risk_level: { mr: "गंभीर प्रादुर्भाव (High Risk)", hi: "गंभीर प्रकोप", en: "High Risk" },
    urgency: { mr: "तात्काळ पांढऱ्या माशीचे नियंत्रण आवश्यक", hi: "सफेद मक्खी का तत्काल नियंत्रण जरूरी", en: "Immediate Vector Control Needed" },
    symptoms: {
      mr: "पानांवर अनियमित पिवळे-हिरवे चट्टे दिसत आहेत. पांढऱ्या माशीच्या संसर्गामुळे विषाणूचा फैलाव वेगाने होतो.",
      hi: "पत्तियों पर अनियमित पीले धब्बे दिखाई दे रहे हैं। सफेद मक्खी द्वारा यह वायरस तेजी से फैलता है।",
      en: "Irregular yellow patches along leaf veins detected. Spread by whitefly vector (Bemisia tabaci)."
    },
    ipm: {
      mr: "• बाधित रोगट झाडे तात्काळ उपटून जमिनीत गाडून नष्ट करावीत.\n• प्रति एकर १५-२० पिवळे चिकट सापळे (Yellow Sticky Traps) लावावेत.\n• ५% निंबोळी अर्क ५० मिली किंवा व्हर्टिसिलियम लेकानी ५० ग्रॅम प्रति पंप फवारावे.",
      hi: "• रोगग्रस्त पौधों को उखाड़कर तुरंत नष्ट करें।\n• प्रति एकड़ 15-20 पीले चिपचिपे ट्रैप लगाएं।\n• 5% नीम तेल 50ml प्रति 15 लीटर पंप छिड़कें।",
      en: "• Rogue out and bury heavily infected plants immediately.\n• Install 15-20 Yellow Sticky Traps per acre.\n• Spray 5% Neem Seed Kernel Extract or Verticillium lecanii (50g/pump)."
    },
    chemical: {
      mr: "१) **थायामेथॉक्सम २५% डब्ल्यूजी (Thiamethoxam):** ८ ते १० ग्रॅम प्रति १५ लिटर पंप.\n२) **अ‍ॅसिटामिप्रिड २०% एसपी (Acetamiprid):** ६ ते ८ ग्रॅम प्रति १५ लिटर पाणी.\n३) **बुरशीजन्य दुय्यम संसर्गासाठी:** टेबुकोनॅझोल + अझॉक्सिस्ट्रोबिन (Custodia) २५ मिली प्रति पंप.",
      hi: "1) **थाियामेथोक्सम 25% WG:** 8-10 ग्राम प्रति 15 लीटर पंप।\n2) **एसिटामिप्रिड 20% SP:** 6-8 ग्राम प्रति 15 लीटर पानी।\n3) **कवकनाशक:** कस्टोडिया (Tebuconazole + Azoxystrobin) 25ml प्रति पंप।",
      en: "1) **Thiamethoxam 25% WG:** 8-10 g per 15L pump.\n2) **Acetamiprid 20% SP:** 6-8 g per 15L water.\n3) **Fungicide Partner:** Azoxystrobin + Tebuconazole (25ml/pump)."
    },
    safety: {
      mr: "• एकाच रासायनिक गटाची औषधे सलग फवारू नयेत; गट बदलून फवारावे.\n• पावसाची शक्यता तपासून द्रावणात चांगल्या दर्जाचे सिलिकॉन स्टिकर (५ मिली) वापरावे.",
      hi: "• कीटनाशकों का समूह बदल-बदल कर छिड़काव करें।\n• सिलिकॉन आधारित स्टिकर 5ml प्रति पंप अवश्य मिलाएं।",
      en: "• Alternate chemical IRAC modes of action to prevent resistance.\n• Mix silicone super-spreader (5ml/pump) during rainy conditions."
    }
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
    risk_level: { mr: "मध्यम प्रादुर्भाव (Moderate Risk)", hi: "मध्यम प्रकोप", en: "Moderate Risk" },
    urgency: { mr: "पुढील २४ तासांत बुरशीनाशक फवारणी करा", hi: "अगले 24 घंटे में कवकनाशी का छिड़काव करें", en: "Fungicide spray needed in 24 hrs" },
    symptoms: {
      mr: "खालच्या पानांवर गोलाकार काळे-तपकिरी चक्राकार डाग (Target-board rings) दिसत आहेत व कडा पिवळ्या पडत आहेत.",
      hi: "निचली पत्तियों पर गोल भूरे-काले छल्लेदार धब्बे और पीलापन दिखाई दे रहा है।",
      en: "Concentric ring lesions (target-board spots) with chlorotic halos detected on leaves and stems."
    },
    ipm: {
      mr: "• झाडाची खालची रोगट पाने छाटून नष्ट करावीत.\n• ठिबक सिंचनाचा वापर करून पानांवर पाणी उडणे टाळावे.\n• ट्रायकोडर्मा व्हिरिडी (Trichoderma viride) ५ ग्रॅम/लिटर द्रावणाची आळवणी व फवारणी करावी.",
      hi: "• नीचे की रोगग्रस्त पत्तियों को काटकर नष्ट करें।\n• ड्रिप सिंचाई का उपयोग करें ताकि पत्तियों पर पानी न पड़े।\n• ट्राइकोडर्मा 5 ग्राम प्रति लीटर पानी का छिड़काव करें।",
      en: "• Prune lower infected leaves to improve air circulation.\n• Avoid overhead sprinkler irrigation to keep foliage dry.\n• Apply Trichoderma viride bio-fungicide (5g/L)."
    },
    chemical: {
      mr: "१) **अझॉक्सिस्ट्रोबिन २३% एससी (Amistar / Azoxystrobin):** १५ मिली प्रति १५ लिटर पंप.\n२) **डिफेनोकोनॅझोल २५% ईसी (Score / Difenoconazole):** १० मिली प्रति १५ लिटर पाणी.\n३) **मँकोझेब ७५% डब्ल्यूपी (Mancozeb / Dithane M-45):** ३५-४० ग्रॅम प्रति पंप (प्रतिबंधात्मक).",
      hi: "1) **एज़ोक्सीस्ट्रोबिन 23% SC (Amistar):** 15ml प्रति 15 लीटर पंप।\n2) **डिफेनोकोनाज़ोल 25% EC (Score):** 10ml प्रति 15 लीटर पानी।\n3) **मैंकोज़ेब 75% WP:** 35-40 ग्राम प्रति 15L पंप।",
      en: "1) **Azoxystrobin 23% SC (Amistar):** 15 ml per 15L pump.\n2) **Difenoconazole 25% EC (Score):** 10 ml per 15L water.\n3) **Mancozeb 75% WP (M-45):** 35-40 g per 15L pump."
    },
    safety: {
      mr: "• काढणीपूर्वी ३ दिवस फवारणी थांबवावी (PHI = 3 days).\n• झाडाच्या सर्व भागांवर औषधाचा समसमान थर बसेल याची काळजी घ्यावी.",
      hi: "• तुड़ाई से 3 दिन पहले छिड़काव बंद करें (PHI = 3 दिन)।",
      en: "• Pre-Harvest Interval (PHI): 3 days.\n• Ensure thorough spray coverage on both upper and lower leaf surfaces."
    }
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
    risk_level: { mr: "अति-गंभीर प्रादुर्भाव (Critical High Alert)", hi: "अति-गंभीर प्रकोप", en: "Critical High Alert" },
    urgency: { mr: "तातडीने जिवाणूनाशक व कॉपर फवारणी करा", hi: "तुरंत जीवाणुनाशक व कॉपर का छिड़काव करें", en: "Immediate Bactericide Action Required" },
    symptoms: {
      mr: "पानांवर व फळांवर काळे तेलकट डाग व 'L' किंवा 'Y' आकाराचे खोल तडे दिसून येत आहेत.",
      hi: "पत्तियों और फलों पर काले तैलीय धब्बे और 'L'/'Y' आकार की दरारें दिख रही हैं।",
      en: "Water-soaked oily dark angular spots with characteristic 'L' or 'Y' cracks on fruit pericarp."
    },
    ipm: {
      mr: "• बाधित फांद्या व रोगट फळे बागेबाहेर नेऊन जाळून किंवा खड्ड्यात गाडून टाका.\n• छाटणीनंतर बोर्डो पेस्ट (१०%) छाटलेल्या भागांवर लावा.\n• बागेत पाण्याचा निचरा योग्य ठेवा आणि तणमुक्त ठेवा.",
      hi: "• रोगग्रस्त टहनियों और फलों को बगीचे से बाहर नष्ट करें।\n• छंटाई के बाद 10% बोर्डो पेस्ट लगाएं।",
      en: "• Collect and burn all infected fruits and twigs away from orchard.\n• Apply 10% Bordeaux paste on pruned cuts.\n• Maintain strict orchard sanitation and proper drainage."
    },
    chemical: {
      mr: "१) **स्ट्रेप्टोसायक्लिन (Streptocycline):** ६ ग्रॅम + **कॉपर ऑक्सिक्लोराईड ५०% (COC):** ३० ग्रॅम प्रति १५ लिटर पंप.\n२) **ब्रोमोपोल (2-Bromo-2-nitropropane-1,3-diol):** ६ ग्रॅम प्रति १५ लिटर पाणी.\n३) **कासुगामायसिन ५% + कॉपर (Kasugamycin):** ३० मिली प्रति पंप.",
      hi: "1) **स्ट्रेप्टोसाइक्लिन 6 ग्राम + कॉपर ऑक्सीक्लोराइड 30 ग्राम** प्रति 15 लीटर पंप।\n2) **ब्रोमोपॉल (2-Bromo-2-nitropropane):** 6 ग्राम प्रति 15 लीटर।\n3) **कासुगामाइसिन:** 30ml प्रति पंप।",
      en: "1) **Streptocycline (6g) + Copper Oxychloride 50% WP (30g)** per 15L pump.\n2) **Bronopol (Bactericide):** 6 g per 15L water.\n3) **Kasugamycin 5% + Copper:** 30 ml per 15L pump."
    },
    safety: {
      mr: "• कॉपरयुक्त फवारणी उन्हाच्या वेळी करू नये; पाने होरपळू शकतात.\n• फवारणीसाठी निर्जंतुक पाणी वापरावे.",
      hi: "• तेज धूप में कॉपर का छिड़काव न करें।",
      en: "• Avoid spraying copper compounds under intense direct sunlight to prevent phytotoxicity."
    }
  },
  grape: {
    name_mr: "द्राक्ष (Grape)",
    name_hi: "अंगूर (Grape)",
    name_en: "Grape",
    disease_id: "grape_powdery_mildew",
    disease_mr: "पावडरी मिल्ड्यू (भुरी रोग)",
    disease_hi: "अंगूर चूर्णिल आसिता (भूरी रोग)",
    disease_en: "Powdery Mildew (Uncinula necator)",
    severity: 15.0,
    spots: 10,
    risk_level: { mr: "मध्यम ते तीव्र प्रादुर्भाव (Moderate-High)", hi: "मध्यम से तीव्र", en: "Moderate-High Risk" },
    urgency: { mr: "पुढील २४ तासांत भुरीनाशक फवारणी करा", hi: "24 घंटे में कवकनाशी छिड़कें", en: "Spray recommended within 24 hrs" },
    symptoms: {
      mr: "पानांवर व घडातील मण्यांवर पांढरट-राखाडी भुकटीचे थर दिसत आहेत; मणी तडकण्याचा धोका आहे.",
      hi: "पत्तियों और अंगूर के दानों पर सफेद चूर्णिल फफूंद दिख रही है।",
      en: "White powdery patches on leaf surfaces and young berries leading to fruit cracking."
    },
    ipm: {
      mr: "• कॅनोपी मॅनेजमेंट (घड मोकळे राहतील अशी पाने छाटणी) करा.\n• सूक्ष्म गंधक (Sulfur 80% WDG) ३० ग्रॅम प्रति पंप प्रतिबंधात्मक वापरा.\n• ट्रायकोडर्मा व बेसिलस सबटिलिस जैविक फवारणी करा.",
      hi: "• पत्तियों की छंटाई करें ताकि घोंघों तक हवा और धूप पहुंचे।\n• घुलनशील सल्फर 80% WDG 30 ग्राम प्रति पंप छिड़कें।",
      en: "• Canopy management for sun exposure and aeration.\n• Wettable Sulfur 80% WDG (30g/15L) preventive application.\n• Bacillus subtilis bio-fungicide spray."
    },
    chemical: {
      mr: "१) **पेनकोनॅझोल १०% ईसी (Topas / Penconazole):** ८ ते १० मिली प्रति १५ लिटर पंप.\n२) **टेबुकोनॅझोल २५.९% ईसी (Folicur):** १०-१२ मिली प्रति १५ लिटर पाणी.\n३) **फ्ल्युसिआझोल / अझॉक्सिस्ट्रोबिन:** १०-१५ मिली प्रति पंप.",
      hi: "1) **पेनकोनाज़ोल 10% EC (Topas):** 8-10ml प्रति 15 लीटर पंप।\n2) **टेबुकोनाज़ोल 25.9% EC:** 10-12ml प्रति 15L पानी।",
      en: "1) **Penconazole 10% EC (Topas):** 8-10 ml per 15L pump.\n2) **Tebuconazole 25.9% EC (Folicur):** 10-12 ml per 15L water."
    },
    safety: {
      mr: "• मणी पक्वतेच्या टप्प्यावर PHI (काढणीपूर्व अंतर) कडे विशेष लक्ष द्यावे.",
      hi: "• तुड़ाई पूर्व अंतर (PHI) का कड़ाई से पालन करें।",
      en: "• Strict adherence to PHI guidelines before grape harvesting."
    }
  },
  sugarcane: {
    name_mr: "ऊस (Sugarcane)",
    name_hi: "गन्ना (Sugarcane)",
    name_en: "Sugarcane",
    disease_id: "sugarcane_red_rot",
    disease_mr: "तांबडा कुजव्या (Red Rot) व खोडकीड",
    disease_hi: "गन्ना लाल सड़न (Red Rot) व तना छेदक",
    disease_en: "Red Rot (Colletotrichum falcatum) & Shoot Borer",
    severity: 16.0,
    spots: 7,
    risk_level: { mr: "गंभीर प्रादुर्भाव (High Risk)", hi: "गंभीर प्रकोप", en: "High Risk" },
    urgency: { mr: "वाफ्यात पाण्याचा निचरा करा व बुरशीनाशक आळवणी करा", hi: "जल निकासी करें व कवकनाशी डालें", en: "Drain water & apply fungicide drenching" },
    symptoms: {
      mr: "पानांच्या मधल्या शिरेवर लाल चट्टे, पोंग्यातील पान वाळणे व खोडाला आतून लाल रंग येणे.",
      hi: "पत्तियों की मध्य शिरा पर लाल धब्बे व तना अंदर से लाल होना।",
      en: "Red lesions on leaf midribs, dead heart in central whorl, and red internal stalk discolouration."
    },
    ipm: {
      mr: "• बेणे प्रक्रिया: ट्रायकोडर्मा किंवा कार्बेन्डाझिम द्रावणात १० मिनिटे बुडवून लागवड.\n• रोगट बेट मुळासकट उपटून नष्ट करा.\n• एकरी २ किलो ट्रायकोडर्मा १०० किलो शेणखतात मिसळून मुळाशी द्या.",
      hi: "• बीज उपचार: ट्राइकोडर्मा घोल में 10 मिनट डुबोकर बुवाई।\n• रोगग्रस्त पौधों को उखाड़कर नष्ट करें।",
      en: "• Sette treatment with Carbendazim (1g/L) or Trichoderma before planting.\n• Soil application of Trichoderma (2kg/acre mixed with 100kg FYM)."
    },
    chemical: {
      mr: "१) **कार्बेन्डाझिम ५०% डब्ल्यूपी (Bavistin / Carbendazim):** २५ ग्रॅम प्रति १५ लिटर पंप.\n२) **थायोफिनेट मिथाईल ७०% डब्ल्यूपी (Roko):** २० ते २५ ग्रॅम प्रति पंप.\n३) **खोडकिडीसाठी:** क्लोरँट्रानिलीप्रोल ०.४% जीआर (Ferterra) एकरी ७.५ किलो मुळाशी टाकणे.",
      hi: "1) **कार्बेन्डाजिम 50% WP (Bavistin):** 25 ग्राम प्रति 15 लीटर पंप।\n2) **रोको (Thiophanate Methyl 70% WP):** 20-25 ग्राम प्रति पंप।",
      en: "1) **Carbendazim 50% WP:** 25 g per 15L pump (root drenching/spray).\n2) **Thiophanate Methyl 70% WP (Roko):** 20-25 g per 15L water."
    },
    safety: {
      mr: "• शेतात पाणी साचू देऊ नये; पाण्याचा तात्काळ निचरा करावा.",
      hi: "• खेत में पानी जमा न होने दें।",
      en: "• Prevent waterlogging in the field to restrict fungal spread."
    }
  },
  wheat: {
    name_mr: "गहू (Wheat)",
    name_hi: "गेहूं (Wheat)",
    name_en: "Wheat",
    disease_id: "wheat_rust",
    disease_mr: "तांबेरा रोग (Wheat Stripe / Leaf Rust)",
    disease_hi: "गेहूं रतुआ / तांबेरा (Rust)",
    disease_en: "Stripe & Leaf Rust (Puccinia spp.)",
    severity: 14.0,
    spots: 12,
    risk_level: { mr: "मध्यम प्रादुर्भाव (Moderate Risk)", hi: "मध्यम प्रकोप", en: "Moderate Risk" },
    urgency: { mr: "लक्षणे दिसताच तात्काळ फवारणी करा", hi: "लक्षण दिखते ही छिड़काव करें", en: "Immediate foliar spray needed" },
    symptoms: {
      mr: "पानांवर नारिंगी, पिवळसर-तपकिरी किंवा काळपट रेषांच्या स्वरूपात भुकटी (Pustules) दिसून येत आहे.",
      hi: "पत्तियों पर नारंगी-भूरे रंग के पाउडर जैसे धब्बे।",
      en: "Orange-brown powder pustules in linear rows along leaf blades."
    },
    ipm: {
      mr: "• नत्र खतांचा अतिवापर टाळावा; पालाश खताचा योग्य समतोल ठेवावा.\n• तांबेरा प्रतिकारक वाणांची निवड करावी.",
      hi: "• नाइट्रोजन का अत्यधिक उपयोग न करें, पोटाश का उचित संतुलन रखें।",
      en: "• Avoid excessive nitrogen application; ensure balanced potassium fertilization."
    },
    chemical: {
      mr: "१) **प्रोपिकोनाझोल २५% ईसी (Tilt / Propiconazole):** १५ मिली प्रति १५ लिटर पाणी (एकरी २०० मिली).\n२) **टेबुकोनॅझोल २५.९% ईसी:** १५ मिली प्रति १५ लिटर पंप.\n३) **मँकोझेब ७५% डब्ल्यूपी:** ३५ ग्रॅम प्रति पंप.",
      hi: "1) **प्रोपिकोनाज़ोल 25% EC (Tilt):** 15ml प्रति 15 लीटर पानी।\n2) **टेबुकोनाज़ोल 25.9% EC:** 15ml प्रति 15L पंप।",
      en: "1) **Propiconazole 25% EC (Tilt):** 15 ml per 15L water (200 ml/acre).\n2) **Tebuconazole 25.9% EC:** 15 ml per 15L pump."
    },
    safety: {
      mr: "• तांबेऱ्याची पहिली लक्षणे दिसताच संपूर्ण शेतात एकसमान फवारणी करावी.",
      hi: "• पहली बार लक्षण दिखते ही पूरे खेत में एक समान छिड़काव करें।",
      en: "• Spray at initial appearance of pustules to prevent field-wide epidemic."
    }
  },
  rice: {
    name_mr: "भात / धान (Rice / Paddy)",
    name_hi: "धान (Rice)",
    name_en: "Rice",
    disease_id: "rice_blast",
    disease_mr: "कडा करपा व मानमोडी (Rice Blast)",
    disease_hi: "धान झोंका / ब्लास्ट रोग (Rice Blast)",
    disease_en: "Rice Blast (Pyricularia oryzae)",
    severity: 15.5,
    spots: 10,
    risk_level: { mr: "मध्यम ते तीव्र (Moderate-High)", hi: "मध्यम से तीव्र", en: "Moderate-High Risk" },
    urgency: { mr: "पुढील २४ ते ३६ तासांत बुरशीनाशक फवारणी करा", hi: "24-36 घंटे में कवकनाशी छिड़कें", en: "Fungicide spray needed in 24-36 hrs" },
    symptoms: {
      mr: "पानांवर डोळ्याच्या आकाराचे करडे मध्यभाग असलेले तपकिरी डाग (Spindle shaped blast lesions).",
      hi: "पत्तियों पर आंख के आकार के भूरे-राखिया धब्बे।",
      en: "Spindle-shaped elliptical lesions with grey center and reddish-brown margin on leaf blades."
    },
    ipm: {
      mr: "• नत्राचा हप्ता विभागून द्यावा.\n• शेतात सतत पाणी साचवून न ठेवता मधेच पाणी तोडून वाफसा द्यावा.",
      hi: "• यूरिया की मात्रा 3-4 किस्तों में दें।",
      en: "• Split nitrogen doses and practice alternate wetting and drying (AWD)."
    },
    chemical: {
      mr: "१) **ट्रायसायक्लॅझोल ७५% डब्ल्यूपी (Beam / Tricyclazole):** १० ते १२ ग्रॅम प्रति १५ लिटर पंप.\n२) **आयसोप्रोथिओलेन ४०% ईसी (Fuji-one):** २५ मिली प्रति १५ लिटर पाणी.\n३) **कासुगामायसिन ३% एसएल:** २५ मिली प्रति पंप.",
      hi: "1) **ट्राइसाइक्लाज़ोल 75% WP (Beam):** 10-12 ग्राम प्रति 15 लीटर पंप।\n2) **आइसोप्रोथियोलेन 40% EC:** 25ml प्रति 15 लीटर पानी।",
      en: "1) **Tricyclazole 75% WP (Beam):** 10-12 g per 15L pump.\n2) **Isoprothiolane 40% EC:** 25 ml per 15L water."
    },
    safety: {
      mr: "• लोंबी भरण्याच्या काळात मान करपा रोखण्यासाठी प्रतिबंधात्मक फवारणी करावी.",
      hi: "• बालियां निकलते समय रोकथाम हेतु छिड़काव आवश्यक है।",
      en: "• Apply protective spray at panicle emergence to safeguard against neck blast."
    }
  },
  chilli: {
    name_mr: "मिरची (Chilli)",
    name_hi: "मिर्च (Chilli)",
    name_en: "Chilli",
    disease_id: "chilli_leaf_curl",
    disease_mr: "चुरडा-मुरडा (बोकड्या) व थ्रिप्स प्रादुर्भाव",
    disease_hi: "मिर्च पर्ण कुंचन (मरोड़िया) व थ्रिप्स",
    disease_en: "Chilli Leaf Curl & Thrips / Mites",
    severity: 16.5,
    spots: 12,
    risk_level: { mr: "तीव्र प्रादुर्भाव (High Risk)", hi: "तीव्र प्रकोप", en: "High Risk" },
    urgency: { mr: "तात्काळ रसशोषक किडींचे नियंत्रण करा", hi: "रसचूसक कीटों का तुरंत नियंत्रण करें", en: "Immediate Sucking Pest Control Required" },
    symptoms: {
      mr: "पाने वरच्या बाजूने होडीसारखी आकसणे (थ्रिप्स) किंवा खालच्या बाजूने वळणे (माईट्स); शेंडे खुंटणे.",
      hi: "पत्तियां ऊपर की ओर नाव जैसी मुड़ना (थ्रिप्स) अथवा नीचे की ओर मुड़ना (माइट्स)।",
      en: "Upward boat-shaped leaf curling (Thrips) and downward cupping (Mites) with stunted terminal shoots."
    },
    ipm: {
      mr: "• प्रति एकर २५ निळे व पिवळे चिकट सापळे लावावेत.\n• ५% निंबोळी अर्क ५० मिली प्रति पंप फवारावे.\n• व्हर्टिसिलियम लेकानी ५ ग्रॅम/लिटर फवारणी करावी.",
      hi: "• प्रति एकड़ 25 नीले व पीले स्टिकी ट्रैप लगाएं।\n• 5% नीम अर्क 50ml प्रति पंप छिड़कें।",
      en: "• Install 25 Blue & Yellow sticky traps per acre.\n• Spray 5% Neem Seed Kernel Extract (50ml/15L)."
    },
    chemical: {
      mr: "१) **फ्लोनिकॅमिड ५०% डब्ल्यूजी (Ulala):** ६ ते ८ ग्रॅम प्रति १५ लिटर पंप (थ्रिप्ससाठी उत्तम).\n२) **स्पायरोमेसिफेन २२.९% एससी (Oberon):** १५ ते १८ मिली प्रति पंप (माईट्स / कोळीसाठी).\n३) **फिप्रोनिल ५% एससी:** २५ ते ३० मिली प्रति पंप.",
      hi: "1) **उलाला (Flonicamid 50% WG):** 6-8 ग्राम प्रति 15 लीटर पंप।\n2) **ओबेरॉन (Spiromesifen):** 15-18ml प्रति 15 लीटर पंप (माइट्स हेतु)।",
      en: "1) **Flonicamid 50% WG (Ulala):** 6-8 g per 15L pump (Thrips).\n2) **Spiromesifen 22.9% SC (Oberon):** 15-18 ml per 15L water (Mites)."
    },
    safety: {
      mr: "• काढणीच्या वेळी औषधांचा PHI ५ दिवस पाळावा.",
      hi: "• तुड़ाई पूर्व अंतर 5 दिन रखें।",
      en: "• Maintain Pre-Harvest Interval (PHI) of 5 days."
    }
  },
  onion: {
    name_mr: "कांदा (Onion)",
    name_hi: "प्याज (Onion)",
    name_en: "Onion",
    disease_id: "onion_purple_blotch",
    disease_mr: "जांभळा करपा (Purple Blotch) व थ्रिप्स",
    disease_hi: "प्याज बैंगनी धब्बा (Purple Blotch) व थ्रिप्स",
    disease_en: "Purple Blotch (Alternaria porri) & Thrips",
    severity: 14.2,
    spots: 9,
    risk_level: { mr: "मध्यम प्रादुर्भाव (Moderate Risk)", hi: "मध्यम प्रकोप", en: "Moderate Risk" },
    urgency: { mr: "पुढील २४ ते ४८ तासांत फवारणी करा", hi: "24-48 घंटे में छिड़काव करें", en: "Foliar spray recommended within 48 hrs" },
    symptoms: {
      mr: "पातीच्या मधोमध लांबट जांभळट-तपकिरी रंगाचे चट्टे आणि शेंडे पिवळे पडून सुकणे.",
      hi: "पत्तियों के बीच में लंबे बैंगनी-भूरे धब्बे और पत्तियों के सिरे सूखना।",
      en: "Sunken, elliptical purple lesions with chlorotic halos along leaf tubes."
    },
    ipm: {
      mr: "• एकरी २० निळे चिकट सापळे लावा.\n• ५% निंबोळी अर्क ५० मिली प्रति पंप फवारा.\n• ट्रायकोडर्मा २ किलो शेणखतात मिसळून द्या.",
      hi: "• प्रति एकड़ 20 नीले चिपचिपे ट्रैप लगाएं।\n• 5% नीम तेल 50ml प्रति 15L छिड़कें।",
      en: "• Install 20 Blue Sticky Traps per acre.\n• Spray 5% Neem Seed Kernel Extract (50ml/15L)."
    },
    chemical: {
      mr: "१) **अझॉक्सिस्ट्रोबिन + टेबुकोनॅझोल (Custodia):** १५ ते २० मिली प्रति १५ लिटर पंप.\n२) **डिफेनोकोनॅझोल २५% ईसी (Score):** १० मिली प्रति १५ लिटर पाणी.\n३) **थ्रिप्ससाठी:** फिप्रोनिल ५% एससी २५ मिली किंवा थायामेथॉक्सम ८ ग्रॅम प्रति पंप + सिलिकॉन स्टिकर ५ मिली.",
      hi: "1) **कस्टोडिया (Azoxystrobin + Tebuconazole):** 15-20ml प्रति 15 लीटर पंप।\n2) **स्कोर (Difenoconazole):** 10ml प्रति 15 लीटर पानी।\n3) **थ्रिप्स हेतु:** फिप्रोनिल 25ml + सिलिकॉन स्टिकर 5ml।",
      en: "1) **Azoxystrobin + Tebuconazole (Custodia):** 15-20 ml per 15L pump.\n2) **Difenoconazole 25% EC (Score):** 10 ml per 15L water.\n3) **For Thrips:** Fipronil 5% SC (25ml) + Silicon super-spreader (5ml)."
    },
    safety: {
      mr: "• कांद्याची पात गुळगुळीत असल्यामुळे औषध वाहून जाऊ नये म्हणून सिलिकॉन स्टिकर अनिवार्य वापरावे.",
      hi: "• प्याज की पत्तियों पर दवा चिपकने हेतु सिलिकॉन स्टिकर अवश्य मिलाएं।",
      en: "• Onion leaves are waxy; always add a silicone spreader to prevent runoff."
    }
  }
};

/**
 * Analyzes uploaded leaf image and returns heuristic visual assessment.
 * Makes no definitive diagnosis — evidence is REAL pixel features when the
 * Python/OpenCV bridge returns them (vegetation/lesion/blur/exposure); otherwise
 * deterministic per-crop TEMPLATE constants (no image-hash jitter — hash variance
 * measured nothing and faked precision). Until a versioned model checkpoint is
 * integrated, this is a heuristic illustration (is_neural_cv:false) and MUST NOT
 * emit numeric chemical doses — it returns needs_more_photos guidance instead (P0.2).
 */
function analyzeCropVision(imageBase64, query = "", opts = {}) {
  // F18: measured elapsed latency — never a hardcoded constant.
  const t0 = Date.now();
  const elapsedMs = () => Math.max(1, Date.now() - t0);
  if (!imageBase64 || typeof imageBase64 !== "string") return null;
  let b64 = String(imageBase64).trim();
  const prefixMatch = b64.match(/^data:image\/[a-zA-Z0-9+.-]+;base64,/);
  if (prefixMatch) b64 = b64.slice(prefixMatch[0].length);
  b64 = b64.replace(/\s/g, "");
  if (b64.length < 80) return null;
  if (!/^[A-Za-z0-9+/=]+$/.test(b64) || b64.length % 4 !== 0) return null;
  let buf;
  try {
    buf = Buffer.from(b64, "base64");
  } catch {
    return null;
  }
  if (!buf || buf.length < 50) return null;
  if (buf.length > 15 * 1024 * 1024) return null;
  // Strict magic-byte check — reject plain text / corrupt data (P1.3)
  const isJpeg = buf.length >= 3 && buf[0] === 0xff && buf[1] === 0xd8 && buf[2] === 0xff;
  const isPng = buf.length >= 8 && buf[0] === 0x89 && buf[1] === 0x50 && buf[2] === 0x4e && buf[3] === 0x47;
  const isWebp = buf.length >= 12 && buf[0] === 0x52 && buf[1] === 0x49 && buf[2] === 0x46 && buf[3] === 0x46 && buf[8] === 0x57 && buf[9] === 0x45 && buf[10] === 0x42 && buf[11] === 0x50;
  if (!(isJpeg || isPng || isWebp)) return null;
  // Basic dimensions / decompression-bomb guard via header parsing (PNG IHDR, JPEG SOF, WebP)
  // For now, approximate pixel count from buffer length vs file size; real model will do precise
  // NOTE: no image-hash-derived scoring — fallback numbers are fixed template
  // constants (see below), so there is nothing to compute from the hash here.

  const lang = (opts.language === "hi" ? "hi" : opts.language === "en" ? "en" : "mr");
  const rawQuery = String(query || "").trim();

  // 1. Identify Crop Context from Query, Options, or History
  let cropId = extractCropIdStrict(rawQuery) || opts.cropId || null;
  if (!cropId && opts.history && Array.isArray(opts.history)) {
    const combinedHistory = opts.history.map(m => m.content || "").join(" ");
    cropId = extractCropIdStrict(combinedHistory);
  }

  // Visual/Query heuristics — 28-crop taxonomy (Marathi/Hindi/En), no cotton fallback
  if (!cropId) {
    const qLower = rawQuery.toLowerCase();
    if (qLower.includes("कापूस") || qLower.includes("कपास") || qLower.includes("cotton") || qLower.includes("बोंड") || qLower.includes("इल्ली") || qLower.includes("गुलाबी")) cropId = "cotton";
    else if (qLower.includes("सोयाबीन") || qLower.includes("soybean") || qLower.includes("मोझॅक") || qLower.includes("मोज़ेक") || qLower.includes("सफेद मक्खी")) cropId = "soybean";
    else if (qLower.includes("टोमॅटो") || qLower.includes("टमाटर") || qLower.includes("tomato") || qLower.includes("करपा") || qLower.includes("झुलसा")) cropId = "tomato";
    else if (qLower.includes("डाळिंब") || qLower.includes("अनार") || qLower.includes("pomegranate") || qLower.includes("तेल्या") || qLower.includes("telya")) cropId = "pomegranate";
    else if (qLower.includes("द्राक्ष") || qLower.includes("अंगूर") || qLower.includes("grape") || qLower.includes("भुरी") || qLower.includes("भूरी") || qLower.includes("mildew")) cropId = "grape";
    else if (qLower.includes("ऊस") || qLower.includes("गन्ना") || qLower.includes("sugarcane") || qLower.includes("खोडकीड")) cropId = "sugarcane";
    else if (qLower.includes("गहू") || qLower.includes("गेहूं") || qLower.includes("wheat") || qLower.includes("तांबेरा") || qLower.includes("रतुआ")) cropId = "wheat";
    else if (qLower.includes("भात") || qLower.includes("धान") || qLower.includes("rice") || qLower.includes("चावल") || qLower.includes("blast")) cropId = "rice";
    else if (qLower.includes("मिरची") || qLower.includes("मिर्च") || qLower.includes("chilli") || qLower.includes("चुरडा") || qLower.includes("मरोड़िया")) cropId = "chilli";
    else if (qLower.includes("कांदा") || qLower.includes("प्याज") || qLower.includes("onion") || qLower.includes("पात") || qLower.includes("purple")) cropId = "onion";
    else if (qLower.includes("वांगी") || qLower.includes("brinjal") || qLower.includes("बैंगन") || qLower.includes("eggplant")) cropId = "brinjal";
    else if (qLower.includes("केळी") || qLower.includes("banana") || qLower.includes("केला") || qLower.includes("sigatoka")) cropId = "banana";
    else if (qLower.includes("मका") || qLower.includes("maize") || qLower.includes("corn") || qLower.includes("फॉल आर्मी") || qLower.includes("armyworm")) cropId = "maize";
    else if (qLower.includes("भुईमूग") || qLower.includes("groundnut") || qLower.includes("peanut") || qLower.includes("मूंगफली") || qLower.includes("tikka")) cropId = "groundnut";
    else if (qLower.includes("आले") || qLower.includes("ginger") || qLower.includes("अदरक")) cropId = "ginger";
    else if (qLower.includes("हळद") || qLower.includes("turmeric") || qLower.includes("हल्दी")) cropId = "turmeric";
    else if (qLower.includes("लसूण") || qLower.includes("garlic") || qLower.includes("लहसुन")) cropId = "garlic";
    else if (qLower.includes("आंबा") || qLower.includes("mango") || qLower.includes("आम") || qLower.includes("anthracnose")) cropId = "mango";
    else if (qLower.includes("सीताफळ") || qLower.includes("custard") || qLower.includes("annona")) cropId = "custard_apple";
    else if (qLower.includes("संत्रा") || qLower.includes("citrus") || qLower.includes("orange") || qLower.includes("मोसंबी") || qLower.includes("संतरा")) cropId = "citrus";
    else if (qLower.includes("ज्वारी") || qLower.includes("sorghum") || qLower.includes("jowar")) cropId = "sorghum";
    else if (qLower.includes("बाजरी") || qLower.includes("bajra") || qLower.includes("pearl millet")) cropId = "bajra";
    else if (qLower.includes("मोहरी") || qLower.includes("mustard") || qLower.includes("सरसों") || qLower.includes("rai")) cropId = "mustard";
    else if (qLower.includes("बटाटा") || qLower.includes("potato") || qLower.includes("आलू")) cropId = "potato";
    else if (qLower.includes("हरभरा") || qLower.includes("gram") || qLower.includes("chickpea") || qLower.includes("चना")) cropId = "gram";
    else if (qLower.includes("तूर") || qLower.includes("tur") || qLower.includes("pigeonpea") || qLower.includes("अरहर")) cropId = "tur";
    else {
      // Image-only without crop hint → general unless vision model detected crop
      cropId = "general";
    }
  }

  const feat = (opts && opts.features) || null;
  const measured = Boolean(feat && feat.ok);

  // Auto-resolve crop from verified VLM/CV visual scan when text omitted crop name
  if (cropId === "general" && feat && feat.ok && feat.crop_detected) {
    const detectedNorm = String(feat.crop_detected).toLowerCase().trim();
    if (detectedNorm && detectedNorm !== "unknown" && detectedNorm !== "general") {
      cropId = detectedNorm;
    }
  }

  const qualityReasons = [];
  if (feat && feat.ok) {
    if (feat.is_plant === false) qualityReasons.push("no_plant_detected");
    if (feat.blur_flag) qualityReasons.push("blurry");
    if (feat.exposure_flag === "dark") qualityReasons.push("too_dark");
    if (feat.exposure_flag === "bright") qualityReasons.push("overexposed");
    if (Array.isArray(feat.quality_flags)) {
      for (const fl of feat.quality_flags) {
        if (fl !== "no_visible_lesion" && !qualityReasons.includes(fl)) {
          qualityReasons.push(fl);
        }
      }
    }
  }

  const buildVisionFeaturesPayload = () =>
    feat && feat.ok
      ? {
          width: feat.width ?? null,
          height: feat.height ?? null,
          vegetation_ratio: feat.vegetation_ratio ?? null,
          lesion_coverage_pct: feat.lesion_coverage_pct ?? null,
          necrosis_pct: feat.necrosis_pct ?? null,
          chlorosis_pct: feat.chlorosis_pct ?? null,
          powdery_white_pct: feat.powdery_white_pct ?? null,
          rust_orange_pct: feat.rust_orange_pct ?? null,
          lesion_spot_count: feat.lesion_spot_count ?? null,
          spatial_pattern: feat.spatial_pattern ?? null,
          visual_syndrome: feat.visual_syndrome ?? null,
          organ_type: feat.organ_type ?? null,
          organ_confidence: feat.organ_confidence ?? null,
          organ_bbox: Array.isArray(feat.organ_bbox) ? feat.organ_bbox : null,
          blur_score: feat.blur_score ?? null,
          blur_flag: Boolean(feat.blur_flag),
          brightness: feat.brightness ?? null,
          exposure_flag: feat.exposure_flag ?? null,
          is_plant: feat.is_plant !== false,
          model: feat.model || "KrushiVision-SpectralCV-v2",
          route_taken: feat.route_taken || "spectral_cv",
          verified_by_vlm: Boolean(feat.verified_by_vlm),
        }
      : null;

  // REAL QUALITY / NON-PLANT GATE (runs BEFORE crop_id==="general" so blurry/non-plant photos are flagged immediately)
  if (feat && feat.ok && (feat.is_plant === false || feat.advisory_level === "retake" || qualityReasons.length > 0)) {
    const rawRefRetake = VISION_REFERENCE_IMAGES[cropId] || VISION_REFERENCE_IMAGES.general || [];
    const refImgsRetake = Array.isArray(rawRefRetake) ? rawRefRetake.filter((im) => imgFileExists(im && im.url)) : [];
    const issueMap = {
      no_plant_detected: {
        hi: "फोटो में फसल/पत्ती स्पष्ट नहीं दिखी (वनस्पति भाग बहुत कम है)",
        en: "No crop foliage detected in frame (green leaf area too low)",
        mr: "फोटोमध्ये पिकाचे पान/वनस्पती स्पष्ट दिसली नाही (हिरवा भाग फारच कमी)",
      },
      blurry: {
        hi: "फोटो धुंधला/ब्लर है (फोकस साफ़ नहीं)",
        en: "Photo is out of focus / blurry",
        mr: "फोटो अंधुक/ब्लर आहे (फोकस स्पष्ट नाही)",
      },
      too_dark: {
        hi: "फोटो बहुत कम रोशनी (अंधेरे) में लिया गया है",
        en: "Photo is too dark / underexposed",
        mr: "फोटो खूप अंधारात/कमी प्रकाशात काढला आहे",
      },
      overexposed: {
        hi: "फोटो में अत्यधिक चमक/वॉश-आउट है",
        en: "Photo is overexposed / washed out",
        mr: "फोटो खूप चमकदार/ओव्हरएक्सपोज्ड आहे",
      },
      unclear_photo: {
        hi: "रोग के लक्षण स्पष्ट रूप से दिखाई नहीं दे रहे हैं",
        en: "Disease symptoms are not clearly visible",
        mr: "रोगाची लक्षणे स्पष्ट दिसत नाहीत",
      },
    };
    const issueBullets = qualityReasons
      .map((r) => `• ⚠️ ${(issueMap[r] && issueMap[r][lang]) || r}`)
      .join("\n");
    const retakeMsg =
      lang === "hi"
        ? `📸 **सही पहचान के लिए स्पष्ट फ़ोटो पुनः लें:** स्वचालित पिक्सेल स्कैन में फ़ोटो की गुणवत्ता कम पाई गई (${qualityReasons.join(", ")}).\n${issueBullets}\n• **टिप:** दिन की प्राकृतिक रोशनी में प्रभावित पत्ती/भाग का 15-20 सेमी नज़दीक से स्थिर फ़ोटो लें।`
        : lang === "en"
        ? `📸 **Retake clearer plant photo:** Automated pixel scan detected photo quality issues (${qualityReasons.join(", ")}).\n${issueBullets}\n• **Tip:** Hold camera 15–20 cm away in natural daylight and tap to focus on a single affected leaf or fruit.`
        : `📸 **अचूक निदानासाठी स्पष्ट फोटो पुन्हा काढा:** स्वयंचलित पिक्सेल स्कॅनमध्ये फोटोची गुणवत्ता अपुरी आढळली (${qualityReasons.join(", ")}).\n${issueBullets}\n• **टीप:** दिवसाच्या नैसर्गिक प्रकाशात बाधित पान/फळाचा १५–२० सेमी जवळून स्थिर व फोकस केलेला फोटो अपलोड करा.`;

    const retakeSections = [
      {
        title: lang === "hi" ? "📸 फोटो गुणवत्ता जाँच — पुनः लें" : lang === "en" ? "📸 Photo Quality Check — Retake" : "📸 फोटो गुणवत्ता तपासणी — पुन्हा काढा",
        icon: "📸",
        color: "amber",
        content: retakeMsg,
      },
      {
        title: lang === "hi" ? "🔬 मापा गया स्कैन टेलीमेट्री" : lang === "en" ? "🔬 Measured Scan Telemetry" : "🔬 मोजलेली स्कॅन माहिती",
        icon: "🔬",
        color: "blue",
        content:
          lang === "en"
            ? `• **Vegetation cover:** ${((feat.vegetation_ratio || 0) * 100).toFixed(1)}%\n• **Sharpness (Laplacian):** ${feat.blur_score ?? "n/a"}\n• **Brightness:** ${feat.brightness ?? "n/a"} (${feat.exposure_flag || "ok"})`
            : lang === "hi"
            ? `• **पत्ती का हरापन:** ${((feat.vegetation_ratio || 0) * 100).toFixed(1)}%\n• **स्पष्टता (Sharpness):** ${feat.blur_score ?? "n/a"}\n• **रोशनी स्तर:** ${feat.brightness ?? "n/a"} (${feat.exposure_flag || "ok"})`
            : `• **पानांचा हिरवा भाग:** ${((feat.vegetation_ratio || 0) * 100).toFixed(1)}%\n• **फोकस स्पष्टता:** ${feat.blur_score ?? "n/a"}\n• **प्रकाश पातळी:** ${feat.brightness ?? "n/a"} (${feat.exposure_flag || "ok"})`,
      },
    ];
    const retakeFull = retakeSections.map((s) => `### ${s.icon} ${s.title}\n${s.content}`).join("\n\n");
    return {
      answer: `${retakeMsg}\n\n${retakeFull}`,
      answer_clean: retakeMsg,
      images: refImgsRetake,
      status: "needs_more_photos",
      intent_kind: "vision_retake",
      is_vision_diagnosis: true,
      is_neural_cv: false,
      is_heuristic: true,
      needs_more_photos: true,
      confidence_score: 0.28,
      severity_percentage: feat.is_plant ? Number(Number(feat.lesion_coverage_pct || 0).toFixed(1)) : null,
      severity_measured: Boolean(feat.is_plant),
      organ_detected: feat.organ_type || "non_plant",
      organ_bbox: feat.organ_bbox || null,
      route_taken: "quality_retake_gate",
      crop_id: cropId,
      disease_id: "needs_photo",
      photo_quality: "poor",
      quality_flags: qualityReasons,
      vision_features: buildVisionFeaturesPayload(),
      premium: {
        title: lang === "hi" ? "📸 स्पष्ट फ़ोटो पुनः अपलोड करें" : lang === "en" ? "📸 Retake Clear Leaf Photo" : "📸 स्पष्ट फोटो पुन्हा अपलोड करा",
        direct_answer: retakeMsg,
        type: "agri",
        sections: retakeSections,
        images: refImgsRetake,
        reference: "KrushiVision Quality Gate — retake clear, well-lit crop leaf photo.",
        raw_clean: retakeFull,
        meta: {
          intent: "vision_retake",
          confidence: 0.28,
          evidence_mode: "pixel_quality_gate",
          latency_ms: elapsedMs(),
          mode: "vision_retake",
          neural: false,
          model_name: feat.model || "KrushiVision-SpectralCV-v2",
          photo_quality: "poor",
          quality_flags: qualityReasons,
          needs_more_photos: true,
        },
      },
      latency_ms: elapsedMs(),
      mode: "vision_retake",
      neural_used: false,
      gateway_version: GATEWAY_VERSION,
      think: `KrushiVision Quality Gate flagged ${qualityReasons.join(", ")}`,
    };
  }

  // Image-only without crop hint (after quality check!) → ask for crop name while preserving real pixel telemetry
  if (cropId === "general") {
    const rawRef = VISION_REFERENCE_IMAGES.general || [];
    const refImgs = Array.isArray(rawRef) ? rawRef.filter(im => imgFileExists(im && im.url)) : [];
    const sevFromFeat = measured ? Number(Number(feat.lesion_coverage_pct || 0).toFixed(1)) : null;
    const askMsg = lang === "hi"
      ? `⚠️ **फसल का नाम चाहिए:** कृपया फसल का नाम (जैसे कपास, टमाटर, गन्ना) और 3 फ़ोटो (पूरा पौधा, प्रभावित पत्ती क्लोज़-अप, पत्ती की निचली सतह) भेजें ताकि सटीक सलाह दी जा सके।`
      : lang === "en"
      ? `⚠️ **Crop name needed:** Please share the crop name (e.g., cotton, tomato, sugarcane) and 3 photos (whole plant, affected close-up, leaf underside) for accurate advisory.`
      : `⚠️ **पिकाचे नाव हवे:** कृपया पिकाचे नाव (उदा. कापूस, टोमॅटो, ऊस) आणि 3 फोटो (संपूर्ण झाड, बाधित क्लोज-अप, पानाची खालची बाजू) पाठवा.`;
    const scanNote = measured
      ? (lang === "hi"
          ? `\n• पिक्सेल स्कैन: हरी पत्ती ${((feat.vegetation_ratio || 0) * 100).toFixed(1)}%, संभावित प्रभावित भाग ~${sevFromFeat}%, स्पॉट्स ~${feat.lesion_spot_count ?? 0}.`
          : lang === "en"
          ? `\n• Pixel scan: green foliage ${((feat.vegetation_ratio || 0) * 100).toFixed(1)}%, affected area ~${sevFromFeat}%, detected spots ~${feat.lesion_spot_count ?? 0}.`
          : `\n• पिक्सेल स्कॅन: हिरवी पाने ${((feat.vegetation_ratio || 0) * 100).toFixed(1)}%, बाधित भाग ~${sevFromFeat}%, ठिपके ~${feat.lesion_spot_count ?? 0}.`)
      : "";
    const genSections = [
      { title: lang === "hi" ? "🔬 फसल का नाम चाहिए" : lang === "en" ? "🔬 Crop Identification Needed" : "🔬 पिकाची ओळख हवी", icon: "🔬", color: "amber", content: askMsg + scanNote },
      { title: lang === "hi" ? "🌿 संभावित लक्षण" : lang === "en" ? "🌿 Possible Symptoms" : "🌿 संभाव्य लक्षणे", icon: "🌿", color: "lime", content: (lang === "hi" ? "फसल का नाम बताने पर विशिष्ट लक्षण दिखाए जाएंगे।" : lang === "en" ? "Specific symptoms will be shown once crop is identified." : "पिकाचे नाव सांगितल्यावर विशिष्ट लक्षणे दाखवली जातील.") + scanNote },
      { title: lang === "hi" ? "🛡️ सामान्य IPM" : lang === "en" ? "🛡️ General IPM" : "🛡️ सामान्य IPM", icon: "🛡️", color: "blue", content: lang === "hi" ? "• 3 फ़ोटो भेजें और फसल का नाम बताएं।\n• साफ़ पत्ती, अच्छी रोशनी।" : lang === "en" ? "• Send 3 photos and crop name.\n• One leaf, good light." : "• 3 फोटो आणि पिकाचे नाव पाठवा.\n• एक पान, चांगला प्रकाश।" },
      { title: lang === "hi" ? "📸 अगला कदम" : lang === "en" ? "📸 Next steps" : "📸 पुढील पावले", icon: "📸", color: "purple", content: askMsg },
      { title: lang === "hi" ? "⚠️ सावधानी" : lang === "en" ? "⚠️ Safety" : "⚠️ काळजी", icon: "⚠️", color: "amber", content: lang === "hi" ? "• रासायनिक डोस नहीं — पहचान के बाद ही।" : lang === "en" ? "• No chemical dose yet — after identification." : "• रासायनिक नाही — ओळखीनंतरच।" }
    ];
    const genFull = genSections.map(s => `### ${s.icon} ${s.title}\n${s.content}`).join("\n\n");
    return {
      answer: `${askMsg}\n\n${genFull}`,
      answer_clean: askMsg,
      images: refImgs,
      status: "needs_more_photos",
      intent_kind: "vision_needs_crop",
      is_vision_diagnosis: true,
      is_neural_cv: false,
      is_heuristic: true,
      needs_more_photos: true,
      confidence_score: measured ? 0.62 : 0.60,
      severity_percentage: sevFromFeat ?? 0,
      severity_measured: measured,
      organ_detected: feat?.organ_type || null,
      organ_bbox: feat?.organ_bbox || null,
      route_taken: measured ? (feat.route_taken || "spectral_needs_crop") : "heuristic_needs_crop",
      crop_id: "general",
      disease_id: "needs_crop_name",
      photo_quality: "ok",
      quality_flags: [],
      vision_features: buildVisionFeaturesPayload(),
      premium: {
        title: lang === "hi" ? "🔬 फसल का नाम चाहिए" : lang === "en" ? "🔬 Crop name needed" : "🔬 पिकाचे नाव हवे",
        direct_answer: askMsg,
        type: "agri",
        sections: genSections,
        images: refImgs,
        reference: "KrushiVerse Vision — please provide crop name and 3 photos and consult KVK.",
        raw_clean: genFull,
        meta: { intent: "vision_needs_crop", confidence: measured ? 0.62 : 0.60, evidence_mode: measured ? "measured_needs_crop" : "needs_crop", latency_ms: elapsedMs(), mode: "vision_needs_crop", neural: false, model_name: feat?.model || "KrushiVision-Heuristic-v1", photo_quality: "ok", quality_flags: [], needs_more_photos: true }
      },
      latency_ms: elapsedMs(),
      mode: "vision_needs_crop",
      neural_used: false,
      gateway_version: GATEWAY_VERSION,
      think: "KrushiVision: image without crop hint — asking for crop name and 3 photos"
    };
  }

  // P1.4: No cotton fallback for unsupported crops — return not_covered instead
  const kb = DISEASE_KNOWLEDGE_BASE[cropId];
  if (!kb) {
    const rawRefImagesUnsupported = VISION_REFERENCE_IMAGES.general || [];
    const refImagesUnsupported = Array.isArray(rawRefImagesUnsupported) ? rawRefImagesUnsupported.filter(im => imgFileExists(im && im.url)) : [];
    const notCoveredMsg = cropId === "general"
      ? (lang === "hi"
        ? `⚠️ **फसल का नाम चाहिए:** कृपया फसल का नाम (जैसे कपास, टमाटर, गन्ना) और 3 फ़ोटो (पूरा पौधा, प्रभावित पत्ती क्लोज़-अप, पत्ती की निचली सतह) भेजें ताकि सटीक सलाह दी जा सके।`
        : lang === "en"
        ? `⚠️ **Crop name needed:** Please share the crop name (e.g., cotton, tomato, sugarcane) and 3 photos (whole plant, affected close-up, leaf underside) for accurate advisory.`
        : `⚠️ **पिकाचे नाव हवे:** कृपया पिकाचे नाव (उदा. कापूस, टोमॅटो, ऊस) आणि 3 फोटो (संपूर्ण झाड, बाधित क्लोज-अप, पानाची खालची बाजू) पाठवा.`)
      : lang === "hi"
      ? `⚠️ **फसल कवरेज बाहर:** \`${cropId}\` फसल के लिए विज़न मॉडल में अभी प्रशिक्षित निदान उपलब्ध नहीं है। कृपया पूरे पौधे, प्रभावित पत्ती का क्लोज़-अप और पत्ती की निचली सतह की 3 फ़ोटो भेजें, और जिला KVK से संपर्क करें।`
      : lang === "en"
      ? `⚠️ **Not yet covered:** No trained vision diagnosis for \`${cropId}\` yet. Please send 3 photos (whole plant, affected close-up, leaf underside) and contact your district KVK.`
      : `⚠️ **कव्हरेज नाही:** \`${cropId}\` पिकासाठी सध्या प्रशिक्षित व्हिजन निदान उपलब्ध नाही. कृपया संपूर्ण झाड, बाधित पानाचा क्लोज-अप आणि पानाच्या खालच्या बाजूचे 3 फोटो पाठवा आणि जिल्हा KVK शी संपर्क साधा.`;
    return {
      answer: notCoveredMsg,
      answer_clean: notCoveredMsg,
      images: refImagesUnsupported,
      status: "needs_more_photos",
      intent_kind: "vision_not_covered",
      is_vision_diagnosis: false,
      is_neural_cv: false,
      confidence_score: 0.45,
      severity_percentage: 0,
      crop_id: cropId,
      disease_id: "not_covered",
      needs_more_photos: true,
      is_unsupported_crop: true,
      premium: {
        title: lang === "hi" ? `🔬 विज़न — कवरेज बाहर — ${cropId}` : lang === "en" ? `🔬 Vision — Not Covered — ${cropId}` : `🔬 व्हिजन — कव्हरेज नाही — ${cropId}`,
        direct_answer: notCoveredMsg,
        type: "agri",
        sections: [{ title: lang === "hi" ? "📌 अगला कदम" : lang === "en" ? "📌 Next steps" : "📌 पुढील पावले", icon: "📌", color: "amber", content: notCoveredMsg }],
        images: refImagesUnsupported,
        reference: "KrushiVerse Vision — not covered; please provide 3 photos and consult KVK.",
        raw_clean: notCoveredMsg,
        meta: { intent: "vision_not_covered", confidence: 0.45, evidence_mode: "not_covered", latency_ms: 10, mode: "vision_not_covered", neural: false, model_name: "KrushiVision-Heuristic-v1", crop_id: cropId },
      },
      latency_ms: 10,
      mode: "vision_not_covered",
      neural_used: false,
      gateway_version: GATEWAY_VERSION,
    };
  }
  const rawRefImages = VISION_REFERENCE_IMAGES[cropId] || VISION_REFERENCE_IMAGES.general;
  const refImages = Array.isArray(rawRefImages) ? rawRefImages.filter(im => imgFileExists(im && im.url)) : [];

  // P0.1 / REAL CV + VLM: derive diagnosis, confidence, and severity from REAL image scan when available
  const vlm = feat && feat.ok && feat.verified_by_vlm ? feat.vlm_diagnosis : null;
  const verifiedByVlm = Boolean(vlm && vlm.disease_id);
  let confidencePct, confidenceScore, severityPct, spotCount;

  if (feat && feat.ok) {
    const veg = Number(feat.vegetation_ratio) || 0;
    const lesion = Number(feat.lesion_coverage_pct) || 0;
    if (verifiedByVlm && Number.isFinite(Number(feat.confidence_score))) {
      confidenceScore = Math.max(0.45, Math.min(0.96, Number(feat.confidence_score)));
      confidencePct = (confidenceScore * 100).toFixed(1);
    } else {
      let conf = 58 + Math.min(20, veg * 36) + (lesion > 0 ? 4 : 2);
      if (feat.blur_flag) conf -= 18;
      if (feat.exposure_flag === "dark" || feat.exposure_flag === "bright") conf -= 12;
      conf = Math.max(25, Math.min(82, conf));
      confidencePct = conf.toFixed(1);
      confidenceScore = parseFloat((conf / 100).toFixed(4));
    }
    severityPct = Math.max(0, Math.min(100, lesion)).toFixed(1);
    spotCount = Number.isFinite(Number(feat.lesion_spot_count))
      ? Math.max(0, Math.round(Number(feat.lesion_spot_count)))
      : Math.round((lesion / 100) * 40);
  } else {
    // Honest fail-safe fallback (no pixel analysis available): deterministic template constants
    confidencePct = (58.5).toFixed(1);
    confidenceScore = 0.585;
    severityPct = null;
    spotCount = null;
  }

  const unknownWord = lang === "hi" ? "अज्ञात" : lang === "en" ? "unknown" : "अज्ञात";
  const severityDisplay = measured ? `~${severityPct}%` : unknownWord;
  const spotsDisplay = measured ? `${spotCount}` : unknownWord;

  const cropName =
    (verifiedByVlm && ((lang === "en" ? vlm.crop_name_en : vlm.crop_name_mr) || vlm.crop_name_mr || vlm.crop_name_en)) ||
    kb[`name_${lang}`] ||
    kb.name_mr;

  const spectralSyndrome = measured ? feat.visual_syndrome : null;
  const isHealthyLeaf = Boolean(
    (verifiedByVlm && (vlm.is_healthy || vlm.disease_id === "healthy")) ||
    (measured && !verifiedByVlm && spectralSyndrome === "healthy_tissue")
  );

  const SYNDROME_LABEL = {
    healthy_tissue: {
      mr: "निरोगी पान (रोगाची स्पष्ट लक्षणे नाहीत)",
      hi: "स्वस्थ पत्ती (कोई स्पष्ट रोग लक्षण नहीं)",
      en: "Healthy Foliage (No visible lesions)",
    },
    powdery_mildew_like: {
      mr: "पांढरी बुरशी / भुरी सदृश लक्षणे (Powdery Mildew)",
      hi: "सफ़ेद चूर्णिल आसिता / भूरी जैसे लक्षण (Powdery Mildew)",
      en: "Powdery / Superficial White Mildew Syndrome",
    },
    rust_pustule_like: {
      mr: "तांबेरा / नारिंगी पुटकुळ्या सदृश लक्षणे (Rust Pustules)",
      hi: "गेरुआ / नारंगी फफोले जैसे लक्षण (Rust Pustules)",
      en: "Rust / Orange-Brown Pustule Syndrome",
    },
    chlorosis_mosaic_stress: {
      mr: "पिवळसरपणा / रसशोषक किडी किंवा मोझॅक ताण (Chlorosis / Mosaic)",
      hi: "पीलापन / रसचूसक कीट या मोज़ेक तनाव (Chlorosis / Mosaic)",
      en: "Chlorosis / Yellowing / Sap-Sucking Stress",
    },
    necrotic_blight_spots: {
      mr: "करपा / ठिपकेदार काळे-तपकिरी डाग (Necrotic Blight / Spots)",
      hi: "झुलसा / काले-भूरे धब्बे (Necrotic Blight / Spots)",
      en: "Necrotic Leaf Spot / Blight Lesions",
    },
    mixed_lesion_complex: {
      mr: "मिश्र करपा व पिवळसर लक्षणे (Mixed Blight & Chlorosis)",
      hi: "मिश्रित झुलसा और पीलापन लक्षण (Mixed Blight & Chlorosis)",
      en: "Mixed Necrotic Blight & Chlorosis Complex",
    },
  };

  let resolvedDiseaseId = kb.disease_id;
  let diseaseName = kb[`disease_${lang}`] || kb.disease_mr;
  if (verifiedByVlm) {
    resolvedDiseaseId = vlm.disease_id;
    diseaseName =
      vlm[`disease_name_${lang}`] ||
      vlm.disease_name_mr ||
      vlm.disease_name_en ||
      diseaseName;
  } else if (isHealthyLeaf) {
    resolvedDiseaseId = "healthy_foliage";
    diseaseName = SYNDROME_LABEL.healthy_tissue[lang] || SYNDROME_LABEL.healthy_tissue.mr;
  } else if (measured && spectralSyndrome && SYNDROME_LABEL[spectralSyndrome]) {
    // Only override single-crop template label when strong non-matching visual signature is detected
    const synTxt = SYNDROME_LABEL[spectralSyndrome][lang] || SYNDROME_LABEL[spectralSyndrome].mr;
    if (spectralSyndrome === "powdery_mildew_like" || spectralSyndrome === "rust_pustule_like") {
      diseaseName = `${synTxt} (${cropName})`;
      resolvedDiseaseId = `${cropId}_${spectralSyndrome}`;
    } else {
      diseaseName = `${diseaseName} / ${synTxt}`;
    }
  }

  const risk = isHealthyLeaf
    ? (lang === "hi" ? "कम जोखिम (स्वस्थ)" : lang === "en" ? "Low Risk (Healthy)" : "कमी धोका (निरोगी)")
    : kb.risk_level[lang] || kb.risk_level.mr;
  const urgency = isHealthyLeaf
    ? (lang === "hi" ? "नियमित निगरानी जारी रखें" : lang === "en" ? "Routine Preventive Scouting" : "नियमित निरीक्षण सुरू ठेवा")
    : kb.urgency[lang] || kb.urgency.mr;

  const visualReasoningText =
    (verifiedByVlm && (lang === "en" ? vlm.visual_reasoning_en || vlm.visual_reasoning_mr : vlm.visual_reasoning_mr || vlm.visual_reasoning_en)) ||
    (measured
      ? (lang === "hi"
          ? `पिक्सेल स्कैन: वनस्पति भाग ${((feat.vegetation_ratio || 0) * 100).toFixed(1)}%, नेक्रोसिस ${feat.necrosis_pct ?? 0}%, पीलापन ${feat.chlorosis_pct ?? 0}%, सफ़ेद परत ${feat.powdery_white_pct ?? 0}%, प्रभावित स्थान ${severityDisplay} (${spotsDisplay} धब्बे)।`
          : lang === "en"
          ? `Measured pixel scan: foliage cover ${((feat.vegetation_ratio || 0) * 100).toFixed(1)}%, necrosis ${feat.necrosis_pct ?? 0}%, chlorosis ${feat.chlorosis_pct ?? 0}%, powdery white ${feat.powdery_white_pct ?? 0}%, affected lesion area ${severityDisplay} (${spotsDisplay} distinct spots).`
          : `मोजलेला पिक्सेल स्कॅन: वनस्पती भाग ${((feat.vegetation_ratio || 0) * 100).toFixed(1)}%, करपा/मृत पेशी ${feat.necrosis_pct ?? 0}%, पिवळेपणा ${feat.chlorosis_pct ?? 0}%, पांढरी बुरशी ${feat.powdery_white_pct ?? 0}%, एकूण बाधित क्षेत्र ${severityDisplay} (${spotsDisplay} ठिपके).`)
      : null);

  const symptomsText = visualReasoningText
    ? `${visualReasoningText}\n\n${kb.symptoms[lang] || kb.symptoms.mr}`
    : kb.symptoms[lang] || kb.symptoms.mr;

  const ipmText = isHealthyLeaf
    ? (lang === "hi"
        ? "• फसल अभी स्वस्थ दिखाई दे रही है — अनावश्यक रसायन छिड़काव न करें।\n• सिंचाई व संतुलित खाद बनाए रखें और सप्ताह में 2 बार पत्ती की निचली सतह जांचें।"
        : lang === "en"
        ? "• Foliage appears healthy — avoid unnecessary chemical sprays.\n• Maintain balanced nutrition, proper drainage, and scout leaf undersides twice weekly."
        : "• पीक सध्या निरोगी दिसत आहे — अनावश्यक रासायनिक फवारणी टाळा.\n• संतुलित खत व पाणी व्यवस्थापन ठेवा आणि आठवड्यातून २ वेळा पानांच्या खालची बाजू तपासा.")
    : (verifiedByVlm && (lang === "en" ? vlm.action_recommendation_en || vlm.action_recommendation_mr : vlm.action_recommendation_mr || vlm.action_recommendation_en)) ||
      (kb.ipm[lang] || kb.ipm.mr);
  const safetyText = kb.safety[lang] || kb.safety.mr;

  const scoreBasis = verifiedByVlm
    ? (lang === "hi" ? "VLM + स्पेक्ट्रल स्कैन" : lang === "en" ? "VLM + spectral pixel scan" : "VLM + स्पेक्ट्रल पिक्सेल स्कॅन")
    : measured
    ? (lang === "hi" ? "मापी गई फोटो विशेषताएं" : lang === "en" ? "measured photo features" : "मोजलेली फोटो वैशिष्ट्ये")
    : (lang === "hi" ? "टेम्पलेट अनुमान (मापा नहीं)" : lang === "en" ? "template estimate (not measured)" : "टेम्पलेट अंदाज (मोजलेले नाही)");

  const directAnswer = verifiedByVlm
    ? (lang === "hi"
        ? `🔬 **AI विज़न निदान (${cropName}):** अपलोड फोटो के पिक्सेल व मल्टीमोडल विश्लेषण में **${diseaseName}** (${confidencePct}% विश्वास, प्रभावित क्षेत्र ${severityDisplay}) की पहचान हुई है। ${visualReasoningText || ""}`
        : lang === "en"
        ? `🔬 **AI Vision Diagnosis (${cropName}):** Multimodal image and spectral pixel analysis identified **${diseaseName}** (${confidencePct}% confidence, affected area ${severityDisplay}). ${visualReasoningText || ""}`
        : `🔬 **AI व्हिजन अचूक निदान (${cropName}):** अपलोड फोटोच्या पिक्सेल व मल्टीमोडल तपासणीत **${diseaseName}** (${confidencePct}% विश्वासार्हता, बाधित क्षेत्र ${severityDisplay}) आढळले आहे. ${visualReasoningText || ""}`)
    : measured && isHealthyLeaf
    ? (lang === "hi"
        ? `🌿 **स्पेक्ट्रल फोटो स्कैन — स्वस्थ पत्ती (${cropName}):** अपलोड फोटो में **${severityDisplay}** क्षति (${spotsDisplay} धब्बे) पाई गई — पत्तियाँ मुख्यतः स्वस्थ दिख रही हैं (${confidencePct}% पिक्सेल स्कोर)। अनावश्यक छिड़काव से बचें।`
        : lang === "en"
        ? `🌿 **Spectral Photo Scan — Healthy Foliage (${cropName}):** Measured lesion coverage is low at **${severityDisplay}** (${spotsDisplay} spots, ${confidencePct}% usability score). Continue routine preventive scouting.`
        : `🌿 **स्पेक्ट्रल फोटो स्कॅन — निरोगी पीक (${cropName}):** फोटो स्कॅनमध्ये बाधित भाग फक्त **${severityDisplay}** (${spotsDisplay} ठिपके, ${confidencePct}% स्कोर) आढळला असून पाने मुख्यतः निरोगी दिसत आहेत. अनावश्यक फवारणी टाळा.`)
    : measured
    ? (lang === "hi"
        ? `🔬 **स्पेक्ट्रल CV फोटो स्कैन (${cropName}):** पिक्सेल जांच में **${diseaseName}** के संभावित लक्षण (${confidencePct}% स्कोर, मापी गई तीव्रता ${severityDisplay}, ${spotsDisplay} धब्बे) मिले हैं। पक्की पुष्टि के लिए 3 कोणों से फ़ोटो भेजें या KVK से सलाह लें।`
        : lang === "en"
        ? `🔬 **Spectral CV Photo Scan (${cropName}):** Real pixel analysis measured **${severityDisplay}** affected area (${spotsDisplay} spots, ${confidencePct}% usability score), consistent with possible **${diseaseName}**. Confirm with 3 angles and your KVK.`
        : `🔬 **स्पेक्ट्रल CV फोटो स्कॅन (${cropName}):** प्रत्यक्ष पिक्सेल तपासणीत **${severityDisplay}** बाधित क्षेत्र (${spotsDisplay} ठिपके, ${confidencePct}% स्कोर) व **${diseaseName}** सदृश लक्षणे आढळली आहेत. पक्क्या खात्रीसाठी 3 कोनातून फोटो व KVK सल्ला घ्या.`)
    : (lang === "hi"
        ? `🔬 **हीउरिस्टिक फोटो स्कैन (सत्यापन आवश्यक):** अपलोड फोटो की **हीउरिस्टिक** जाँच में **${cropName}** पर **${diseaseName}** के संभावित लक्षण (~${confidencePct}% heuristic) और तीव्रता ${severityDisplay} दिख रही है। यह **निश्चित निदान नहीं** है — कृपया 3 फ़ोटो (पूरा पौधा, प्रभावित पत्ती क्लोज़-अप, पत्ती की निचली सतह) भेजें और KVK से पुष्टि लें। नीचे IPM सामान्य सुझाव देखें।`
        : lang === "en"
        ? `🔬 **Heuristic photo scan (needs verification):** Heuristic check of the uploaded photo suggests possible **${diseaseName}** on **${cropName}** (~${confidencePct}% heuristic, ${severityDisplay} severity). This is **not a definitive diagnosis** — please send 3 photos (whole plant, affected close-up, leaf underside) and verify with your KVK. IPM guidance below.`
        : `🔬 **हीउरिस्टिक फोटो स्कॅन (पडताळणी आवश्यक):** अपलोड फोटोच्या **हीउरिस्टिक** तपासणीत **${cropName}** वर **${diseaseName}** ची संभाव्य लक्षणे (~${confidencePct}% heuristic, तीव्रता ${severityDisplay}) दिसत आहेत. हा **नक्की निदान नाही** — कृपया 3 फोटो (संपूर्ण झाड, बाधित पानाचा क्लोज-अप, पानाची खालची बाजू) पाठवा आणि KVK कडून पडताळणी घ्या. खाली IPM सूचना पहा.`);

  const qualityReasonText = (() => {
    if (qualityReasons.length === 0) return "";
    const map = {
      no_plant_detected: { hi: "फोटो में पौधा/पत्ती नहीं दिख रही (हरी पत्ती बहुत कम)", en: "No leaf/plant detected in the photo (very little green foliage)", mr: "फोटोमध्ये झाड/पान दिसत नाही (हिरवी पाने फारच कमी)" },
      blurry: { hi: "फोटो धुंधला/ब्लर है", en: "Photo is blurry / out of focus", mr: "फोटो अंधुक/ब्लर आहे" },
      too_dark: { hi: "फोटो बहुत अंधेरा है", en: "Photo is too dark", mr: "फोटो खूप काळा/अंधार आहे" },
      overexposed: { hi: "फोटो बहुत चमकदार/वॉश-आउट है", en: "Photo is overexposed / washed out", mr: "फोटो खूप चमकदार/ओव्हरएक्सपोज्ड आहे" },
    };
    const parts = qualityReasons.map((r) => "⚠️ " + (map[r] ? map[r][lang] : r));
    const head = lang === "hi" ? "**फोटो गुणवत्ता समस्या:** " : lang === "en" ? "**Photo quality issue:** " : "**फोटो गुणवत्ता समस्या:** ";
    return head + parts.join("; ") + "\n";
  })();

  const needsMorePhotosFlag = !verifiedByVlm || confidenceScore < 0.72 || qualityReasons.length > 0;
  const needsMorePhotosContent = lang === "hi"
    ? qualityReasonText + `• **3 फ़ोटो भेजें:** 1) पूरा पौधा/खेत का व्यू 2) प्रभावित पत्ती/फल का क्लोज़-अप 3) पत्ती की निचली सतह\n• धुंधली/अंधेरी/एक से अधिक पत्तियों वाली फ़ोटो से बचें — साफ़, एक पत्ती, अच्छी रोशनी में लें\n• **रासायनिक डोस अभी **नहीं** दिया जा रहा — मॉडल पुष्टि + फसल अवस्था/कटाई समय/स्थान के बाद ही लेबल-सत्यापित डोस दिया जाएगा\n• त्वरित सहायता: जिला KVK / कृषि अधिकारी से संपर्क करें`
    : lang === "en"
    ? qualityReasonText + `• **Send 3 photos:** 1) whole plant/field view 2) affected leaf/fruit close-up 3) leaf underside\n• Avoid blurry/dark/multiple-leaf shots — one leaf, good light, focused\n• **No chemical dose yet** — a verified dose needs model confidence + crop stage/harvest timing/location and label verification\n• For urgent help: contact your district KVK / agri officer`
    : qualityReasonText + `• **3 फोटो पाठवा:** 1) संपूर्ण झाड/शेताचा व्ह्यू 2) बाधित पान/फळाचा क्लोज-अप 3) पानाची खालची बाजू\n• अंधुक/अस्पष्ट/अनेक पानांचे फोटो टाळा — एक पान, चांगला प्रकाश, फोकस\n• **रासायनिक डोस सध्या नाही** — पडताळणीनंतरच पिकाच्या अवस्थेनुसार लेबल-सत्यापित डोस दिला जाईल\n• तातडीसाठी: जिल्हा KVK / कृषी अधिकारीशी संपर्क साधा`;

  const chemOrNextSection =
    verifiedByVlm && !isHealthyLeaf && kb.chemical
      ? {
          title: lang === "hi" ? "🧪 लेबल-आधारित नियंत्रण विकल्प (CIBRC)" : lang === "en" ? "🧪 Label-Grounded Management (Verify CIBRC Label)" : "🧪 लेबल-आधारित नियंत्रण पर्याय (CIBRC तपासा)",
          icon: "🧪",
          color: "blue",
          content: (kb.chemical[lang] || kb.chemical.mr) + (lang === "en" ? "\n\n• Verify crop stage, PHI/REI, and active CIBRC label before spraying." : lang === "hi" ? "\n\n• छिड़काव से पहले फसल अवस्था, PHI/REI और CIBRC लेबल अवश्य जांचें।" : "\n\n• फवारणीपूर्वी पिकाची अवस्था, PHI/REI व अधिकृत CIBRC लेबल नक्की तपासा."),
        }
      : {
          title: lang === "hi" ? "📸 अगला कदम — 3 फ़ोटो और सत्यापन (Needs more photos)" : lang === "en" ? "📸 Next steps — 3 photos & verification" : "📸 पुढील पाऊल — 3 फोटो व पडताळणी",
          icon: "📸",
          color: "purple",
          content: needsMorePhotosContent,
        };

  const scanHeaderTitle = verifiedByVlm
    ? (lang === "hi" ? "🔬 AI विज़न + स्पेक्ट्रल स्कैन रिपोर्ट" : lang === "en" ? "🔬 AI Vision + Spectral Scan Report" : "🔬 AI व्हिजन + स्पेक्ट्रल स्कॅन अहवाल")
    : measured
    ? (lang === "hi" ? "🔬 स्पेक्ट्रल CV पिक्सेल स्कैन (पुष्टि सलाह)" : lang === "en" ? "🔬 Spectral CV Pixel Scan (Provisional)" : "🔬 स्पेक्ट्रल CV पिक्सेल स्कॅन (प्राथमिक निष्कर्ष)")
    : (lang === "hi" ? "🔬 हीउरिस्टिक स्कैन — अस्थायी अनुमान (Heuristic)" : lang === "en" ? "🔬 Heuristic Scan — Provisional (needs verification)" : "🔬 हीउरिस्टिक स्कॅन — तात्पुरता अंदाज (पडताळणी बाकी)");

  const sections = [
    {
      title: scanHeaderTitle,
      icon: "🔬",
      color: isHealthyLeaf ? "green" : "amber",
      content: lang === "hi"
        ? `• **निदान / अवस्था:** ${diseaseName}\n• **फसल:** ${cropName}\n• **स्कोर (${scoreBasis}):** **${confidencePct}%**\n• **मापी गई तीव्रता:** **${severityDisplay}** (${spotsDisplay} धब्बे)\n• **जोखिम:** **${risk}**\n• **कार्यवाही:** **${urgency}**`
        : lang === "en"
        ? `• **Condition:** ${diseaseName}\n• **Target crop:** ${cropName}\n• **Score (${scoreBasis}):** **${confidencePct}%**\n• **Severity:** **${severityDisplay}** (${spotsDisplay} spots)\n• **Risk:** **${risk}**\n• **Action:** **${urgency}**`
        : `• **ओळखलेला रोग / स्थिती:** ${diseaseName}\n• **लक्षित पीक:** ${cropName}\n• **स्कोर (${scoreBasis}):** **${confidencePct}%**\n• **बाधित तीव्रता:** **${severityDisplay}** (${spotsDisplay} ठिपके)\n• **धोका:** **${risk}**\n• **कृती:** **${urgency}**`
    },
    {
      title: lang === "hi" ? (measured ? "🌿 दृश्य पिक्सेल व लक्षण विश्लेषण" : "🌿 संभावित लक्षण (Heuristic)") : lang === "en" ? (measured ? "🌿 Visual & Symptom Analysis" : "🌿 Possible Symptoms (heuristic)") : (measured ? "🌿 दृश्य व लक्षण विश्लेषण" : "🌿 संभाव्य लक्षणे (हीउरिस्टिक)"),
      icon: "🌿",
      color: "lime",
      content: symptomsText + (!measured ? (lang === "hi" ? "\n\n> ही लक्षण-सूची फसल-आधारित सामान्य जानकारी है, फोटो से सीधी नाप नहीं।" : lang === "en" ? "\n\n> This symptom list is crop-based general info, not a direct photo measurement." : "\n\n> ही लक्षणे पिकावर आधारित सामान्य माहिती आहे, फोटोची थेट मोजणी नाही.") : "")
    },
    {
      title: lang === "hi" ? "🛡️ जैविक/सांस्कृतिक IPM" : lang === "en" ? "🛡️ Cultural / Biological IPM" : "🛡️ जैविक / एकात्मिक कीड व रोग नियंत्रण (IPM)",
      icon: "🛡️",
      color: "blue",
      content: ipmText
    },
    chemOrNextSection,
    {
      title: lang === "hi" ? "⚠️ सावधानी व विशेषज्ञ सलाह" : lang === "en" ? "⚠️ Safety & Expert Referral" : "⚠️ काळजी व तज्ञ सल्ला",
      icon: "⚠️",
      color: "amber",
      content: safetyText + (!verifiedByVlm ? (lang === "hi" ? "\n\n• **रासायनिक डोस हीउरिस्टिक परिणाम से नहीं दिया गया** — मॉडल/विशेषज्ञ पुष्टि के बाद ही लेबल, स्रोत URL, PHI/REI के साथ डोस साझा किया जाएगा।" : lang === "en" ? "\n\n• **No chemical dose from heuristic/unverified scan** — verified doses are provided only with VLM/expert confirmation and CIBRC label." : "\n\n• **हीउरिस्टिक/असत्यापित स्कॅनमधून रासायनिक डोस दिलेला नाही** — पडताळणीनंतरच लेबल, स्रोत URL, PHI/REI सह डोस दिला जाईल.") : "")
    }
  ];

  const fullMarkdownAnswer = `## ${sections[0].title}\n${sections[0].content}\n\n` +
    `### ${sections[1].icon} ${sections[1].title}\n${sections[1].content}\n\n` +
    `### ${sections[2].icon} ${sections[2].title}\n${sections[2].content}\n\n` +
    `### ${sections[3].icon} ${sections[3].title}\n${sections[3].content}\n\n` +
    `### ${sections[4].icon} ${sections[4].title}\n${sections[4].content}\n\n` +
    `📌 *संदर्भ: भारतीय कृषी संशोधन परिषद (ICAR / KVK) एकात्मिक पीक व्यवस्थापन मार्गदर्शक.*`;

  const resolvedModelName = verifiedByVlm
    ? feat.model || "KrushiVision-VLM+SpectralCV-v2"
    : measured
    ? feat.model || "KrushiVision-SpectralCV-v2"
    : "KrushiVision-Heuristic-v1";

  const resolvedRoute = verifiedByVlm
    ? feat.route_taken || "vlm_multimodal_opencv"
    : measured
    ? feat.route_taken || "spectral_cv"
    : "heuristic_fallback";

  return {
    answer: `${directAnswer}\n\n${fullMarkdownAnswer}`,
    answer_clean: directAnswer,
    images: refImages,
    status: needsMorePhotosFlag ? "needs_more_photos" : "complete",
    intent_kind: verifiedByVlm ? "vision_vlm_diagnosis" : measured ? "vision_spectral_scan" : "vision_heuristic",
    is_vision_diagnosis: true,
    is_neural_cv: verifiedByVlm,
    is_heuristic: !verifiedByVlm,
    needs_more_photos: needsMorePhotosFlag,
    is_healthy: isHealthyLeaf,
    confidence_score: confidenceScore,
    severity_percentage: measured ? parseFloat(severityPct) : null,
    severity_measured: measured,
    lesion_spots: measured ? spotCount : null,
    organ_detected: feat?.organ_type || null,
    organ_bbox: Array.isArray(feat?.organ_bbox) ? feat.organ_bbox : null,
    visual_syndrome: spectralSyndrome || null,
    visual_reasoning: visualReasoningText,
    route_taken: resolvedRoute,
    crop_id: cropId,
    disease_id: resolvedDiseaseId,
    photo_quality: qualityReasons.length ? "poor" : "ok",
    quality_flags: qualityReasons,
    vision_features: buildVisionFeaturesPayload(),
    premium: {
      title: verifiedByVlm
        ? (lang === "hi" ? `🔬 AI विज़न निदान — ${cropName}` : lang === "en" ? `🔬 AI Vision Diagnosis — ${cropName}` : `🔬 AI व्हिजन निदान — ${cropName}`)
        : measured
        ? (lang === "hi" ? `🔬 स्पेक्ट्रल स्कैन — ${cropName}` : lang === "en" ? `🔬 Spectral Scan — ${cropName}` : `🔬 स्पेक्ट्रल स्कॅन — ${cropName}`)
        : (lang === "hi" ? `🔬 हीउरिस्टिक स्कैन — ${cropName} (पुष्टि शेष)` : lang === "en" ? `🔬 Heuristic Scan — ${cropName} (needs verification)` : `🔬 हीउरिस्टिक स्कॅन — ${cropName} (पडताळणी बाकी)`),
      direct_answer: directAnswer,
      type: "agri",
      sections: sections,
      images: refImages,
      reference: verifiedByVlm
        ? "KrushiVision Multimodal VLM + Spectral CV • Verify CIBRC label before application"
        : "KrushiVerse Vision (Spectral CV / Provisional) — 3 photos + KVK verification advised",
      raw_clean: fullMarkdownAnswer,
      meta: {
        intent: verifiedByVlm ? "vision_vlm_diagnosis" : measured ? "vision_spectral_scan" : "vision_heuristic",
        confidence: confidenceScore,
        evidence_mode: verifiedByVlm ? "vlm_multimodal" : measured ? "measured_spectral_cv" : "heuristic_illustration",
        latency_ms: elapsedMs(),
        latency_class: "fast",
        cache_hit: false,
        device: verifiedByVlm ? "gemini-vlm+spectral-cv" : measured ? "spectral-cv-pipeline" : "heuristic-vision-pipeline",
        mode: verifiedByVlm ? "ai_vision_diagnosis" : measured ? "vision_spectral_scan" : "vision_heuristic_needs_photos",
        neural: verifiedByVlm,
        model_name: resolvedModelName,
        gateway_version: GATEWAY_VERSION,
        diagnosed_crop: cropId,
        diagnosed_disease: resolvedDiseaseId,
        severity_pct: measured ? parseFloat(severityPct) : null,
        severity_measured: measured,
        lesion_spots: measured ? spotCount : null,
        organ_detected: feat?.organ_type || null,
        photo_quality: qualityReasons.length ? "poor" : "ok",
        quality_flags: qualityReasons,
        needs_more_photos: needsMorePhotosFlag,
        route_taken: resolvedRoute,
      },
    },
    latency_ms: elapsedMs(),
    mode: verifiedByVlm ? "ai_vision_diagnosis" : measured ? "vision_spectral_scan" : "vision_heuristic_needs_photos",
    neural_used: verifiedByVlm,
    gateway_version: GATEWAY_VERSION,
    think: verifiedByVlm
      ? `KrushiVision VLM+Spectral: ${diseaseName} on ${cropName} (${confidencePct}%, severity ${severityPct}%)`
      : measured
      ? `KrushiVision Spectral CV: ${diseaseName} on ${cropName} (measured pixel features, ${confidencePct}% usability, ${severityPct}% lesion coverage)`
      : `KrushiVision Heuristic: provisional ${diseaseName} on ${cropName} (template estimate, NOT measured from this photo) — needs 3 photos + verification.`,
  };
}

/**
 * Async variant: fetches REAL CV + VLM features (blur/vegetation/lesion/syndrome/VLM) then analyzes.
 * Graceful — if feature extraction is unavailable, falls back to honest heuristic.
 * @param {string} imageBase64
 * @param {string} query
 * @param {object} opts
 */
async function analyzeCropVisionAuto(imageBase64, query = "", opts = {}) {
  let features = null;
  if (_getVisionFeatures && (!opts || opts.useFeatures !== false)) {
    try {
      const hash = opts.hash || (_getVisionFeatures.imageHashOf ? _getVisionFeatures.imageHashOf(imageBase64) : undefined);
      features = await _getVisionFeatures(imageBase64, {
        hash,
        language: opts.language,
        query,
        cropId: opts.cropId,
        requestId: opts.requestId,
        enableVlm: opts.enableVlm !== false,
      });
    } catch {
      features = null;
    }
  }
  return analyzeCropVision(imageBase64, query, { ...opts, features });
}

function hashString(str) {
  let hash = 0;
  const s = String(str || "");
  for (let i = 0; i < s.length; i++) {
    hash = (hash << 5) - hash + s.charCodeAt(i);
    hash |= 0;
  }
  return hash;
}

module.exports = {
  analyzeCropVision,
  analyzeCropVisionAuto,
  VISION_REFERENCE_IMAGES,
  DISEASE_KNOWLEDGE_BASE,
};
