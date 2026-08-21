const fs=require('fs');
const p='C:/Users/haran/source/repos/KrushiVerse-AI/products/chat/lib/p4_anchors.js';
let s=fs.readFileSync(p,'utf8');
const start=s.indexOf('const CROP_DISEASE_IMAGES = {');
const end=s.indexOf('\nfunction calculateConfidence', start);
let newMap=`const CROP_DISEASE_IMAGES = {
`;
const crops=[
  ["cotton","bollworm","Cotton Bollworm"],["soybean","mosaic","Soybean Mosaic"],["tomato","blight","Tomato Blight"],["chilli","curl","Chilli Curl"],["onion","purple","Onion Purple"],["sugarcane","borer","Sugarcane Borer"],["rice","blast","Rice Blast"],["wheat","rust","Wheat Rust"],["maize","faw","Maize FAW"],["brinjal","borer","Brinjal Borer"],["pomegranate","blight","Pomegranate Blight"],["grape","mildew","Grape Mildew"],["banana","sigatoka","Banana Sigatoka"],["gram","borer","Gram Borer"],["tur","wilt","Tur Wilt"],["groundnut","tikka","Groundnut Tikka"],["ginger","rot","Ginger Rot"],["turmeric","spot","Turmeric Spot"],["garlic","blotch","Garlic Blotch"],["mango","anthracnose","Mango Anthracnose"],["custard_apple","mealybug","Custard Mealybug"],["citrus","canker","Citrus Canker"],["pulses","borer","Pulses Borer"],["vegetable","general","Vegetable"]]
;
const cropMr={
  cotton:"कापूस बोंडअळी",soybean:"सोयाबीन मोझॅक",tomato:"टोमॅटो करपा",chilli:"मिरची चुरडा",onion:"कांदा जांभळा करपा",sugarcane:"ऊस खोडकिडा",rice:"भात करपा",wheat:"गहू तांबेरा",maize:"मका लष्करी अळी",brinjal:"वांगी शेंडा अळी",pomegranate:"डाळिंब तेल्या",grape:"द्राक्ष भुरी",banana:"केळी सिगाटोका",gram:"हरभरा घाटेअळी",tur:"तूर मर",groundnut:"भुईमूग टिक्का",ginger:"आले कंदकुज",turmeric:"हळद ठिपका",garlic:"लसूण करपा",mango:"आंबा करपा",custard_apple:"सीताफळ पिठ्या ढेकूण",citrus:"संत्रा कॅन्कर",pulses:"कडधान्य अळी",vegetable:"भाजीपाला रोग"
};
for(const [id,slug] of crops){
  const mr=cropMr[id]||id;
  newMap+=`  ${id}: [\n`;
  // healthy - realistic field reference (from generate_realistic_healthy.py)
  newMap+=`    {\n`;
  newMap+=`      url: "/assets/crops_stagewise-disease/${id}_${slug}_healthy.webp",\n`;
  newMap+=`      title: "निरोगी ${mr} पीक (निरोगी संदर्भ • Healthy Reference)",\n`;
  newMap+=`      caption: "निरोगी ${mr} पिकातील डागमुक्त पाने व जोमदार वाढ — realistic field reference.",\n`;
  newMap+=`      symptoms: "समसमान वाढ, डागमुक्त पाने, जोमदार हिरवटपणा.",\n`;
  newMap+=`      credit: "KrushiVerse — Illustrative Reference - AI Generated, Not Field Diagnosis (Realistic Field Style)",\n`;
  newMap+=`      stage: "healthy_reference",\n`;
  newMap+=`      tag: "Illustrative - Not ICAR Field Photo • Realistic Healthy",\n`;
  newMap+=`      evidence: "illustration",\n`;
  newMap+=`      confidence: 0.62\n`;
  newMap+=`    },\n`;
  // polygon draw base stages (fallback illustrative)
  for(const [stage, label, mrLabel] of [["initial","Initial 5-10%","सुरुवात"],["moderate","Moderate 20-40%","मध्यम"],["severe","Severe >60%","तीव्र"]]){
    // polygon version
    newMap+=`    {\n`;
    newMap+=`      url: "/assets/crops_stagewise-disease/${id}_${slug}_${stage}.webp",\n`;
    newMap+=`      title: "${mr} — ${mrLabel} (${label}) [Polygon Base]",\n`;
    newMap+=`      caption: "Polygon draw base illustrative for ${stage} stage — not field photo.",\n`;
    newMap+=`      symptoms: "${label} stage polygon illustration",\n`;
    newMap+=`      credit: "KrushiVerse — Polygon Draw Base Illustrative - Not Field Photo",\n`;
    newMap+=`      stage: "${stage}",\n`;
    newMap+=`      tag: "Polygon Illustrative",\n`;
    newMap+=`      evidence: "illustration",\n`;
    newMap+=`      confidence: ${stage==="initial"?0.55:stage==="moderate"?0.58:0.52}\n`;
    newMap+=`    },\n`;
    // muse realistic version (preferred for display, more realistic)
    newMap+=`    {\n`;
    newMap+=`      url: "/assets/muse_realistic/${id}_${slug}_${stage}_muse_realistic.webp",\n`;
    newMap+=`      title: "${mr} — ${mrLabel} (${label}) [Muse Realistic]",\n`;
    newMap+=`      caption: "Muse Realistic field photo with reference search — ${stage} lesions, photorealistic, Maharashtra field.",\n`;
    newMap+=`      symptoms: "Realistic ${stage} lesions via Muse image API with field reference — illustrative, not ICAR verified.",\n`;
    newMap+=`      credit: "Muse Realistic - AI Generated with Field Reference (Not ICAR Verified) — via Muse Spark image API",\n`;
    newMap+=`      stage: "${stage}",\n`;
    newMap+=`      tag: "Muse Realistic • Not ICAR Verified",\n`;
    newMap+=`      evidence: "illustration",\n`;
    newMap+=`      confidence: ${stage==="initial"?0.60:stage==="moderate"?0.68:0.55}\n`;
    newMap+=`    },\n`;
  }
  // legacy base for backward compat (polygon)
  newMap+=`    {\n`;
  newMap+=`      url: "/assets/crops_stagewise-disease/${id}_${slug}.webp",\n`;
  newMap+=`      title: "${mr} — मध्यम (Moderate) [Legacy Polygon Base]",\n`;
  newMap+=`      caption: "Legacy polygon base moderate stage.",\n`;
  newMap+=`      symptoms: "Moderate stage polygon",\n`;
  newMap+=`      credit: "KrushiVerse — Polygon Draw Base",\n`;
  newMap+=`      stage: "moderate",\n`;
  newMap+=`      tag: "Legacy Polygon",\n`;
  newMap+=`      evidence: "illustration",\n`;
  newMap+=`      confidence: 0.58\n`;
  newMap+=`    }\n`;
  newMap+=`  ],\n`;
}
newMap+=`  general: [\n`;
newMap+=`    { url: "/assets/crops_stagewise-disease/vegetable_general_healthy.webp", title: "निरोगी पिकाची पेशी रचना", caption: "निरोगी वनस्पती पेशी.", symptoms: "समसमान वाढ.", credit: "KrushiVerse — Illustrative Reference - AI Generated, Not Field Diagnosis", stage: "healthy_reference", tag: "Illustrative - Not ICAR Field Photo", evidence: "illustration", confidence: 0.60 },\n`;
newMap+=`    { url: "/assets/crops_stagewise-disease/vegetable_general_initial.webp", title: "सुरुवातीची लक्षणे [Polygon]", caption: "Polygon base.", symptoms: "Polygon", credit: "KrushiVerse — Polygon Draw Base", stage: "initial", tag: "Polygon Illustrative", evidence: "illustration", confidence: 0.55 },\n`;
newMap+=`    { url: "/assets/muse_realistic/vegetable_general_initial_muse_realistic.webp", title: "सुरुवातीची लक्षणे [Muse Realistic]", caption: "Muse realistic.", symptoms: "Muse realistic", credit: "Muse Realistic - AI Generated with Field Reference", stage: "initial", tag: "Muse Realistic", evidence: "illustration", confidence: 0.60 },\n`;
newMap+=`  ]\n`;
newMap+=`};\n`;
const before=s.slice(0,start);
const after=s.slice(end);
fs.writeFileSync(p, before+newMap+after);
console.log('updated CROP_DISEASE_IMAGES with realistic + polygon + muse');
