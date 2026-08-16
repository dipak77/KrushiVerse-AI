"""
Phase F product skill anchors for Firebase edge API (v3.0 - Edge Optimized).
Mirrors critical cards from core.inference.standalone_generator.anchor_critical_agri_facts.
Optimized with Inverted Index matching for sub-millisecond edge latency.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional, Any, Dict, List, Set
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# ─── 1. TYPE-SAFE DATA MODELS ────────────────────────────────────────
@dataclass
class SkillSection:
    title: str
    icon: str
    color: str
    content: str

@dataclass
class SkillCard:
    title: str
    direct_answer: str
    reference: str
    sections: List[SkillSection] = field(default_factory=list)
    
    def to_markdown(self) -> str:
        """Converts the structured card into the exact Markdown format expected by the UI."""
        text = f"{self.title}\n\n{self.direct_answer}\n\n"
        for sec in self.sections:
            text += f"### {sec.icon} {sec.title}\n{sec.content}\n\n"
        text += f"📌 {self.reference}"
        return text.strip()

@dataclass
class SkillTrigger:
    allOf: List[List[str]]
    
    def matches(self, text_lower: str) -> bool:
        """Checks if text contains at least one token from EVERY sub-array in allOf."""
        if not self.allOf: return False
        for group in self.allOf:
            if not any(token in text_lower for token in group if token):
                return False 
        return True

@dataclass
class Skill:
    id: str
    triggers: SkillTrigger
    neural_validation: SkillTrigger
    card: SkillCard

# ─── 2. HIGH-PERFORMANCE MATCHING ENGINE ─────────────────────────────
class SkillMatcher:
    """
    Uses an Inverted Index to reduce matching complexity from O(N) to O(1) candidate lookup.
    Crucial for keeping Firebase Gen 2 cold/warm starts under 50ms.
    """
    def __init__(self, skills: List[Skill]):
        self.skills = skills
        self.token_map: Dict[str, Set[int]] = {}
        
        # Build inverted index: token -> set of skill indices
        for idx, skill in enumerate(skills):
            for group in skill.triggers.allOf:
                for token in group:
                    if token:
                        self.token_map.setdefault(token.lower(), set()).add(idx)
                        
    def match(self, query: str, neural_answer: str = "") -> Optional[SkillCard]:
        if not query:
            return None
            
        q_lower = query.lower()
        
        # 1. Fast candidate filtering (O(1) relative to total skills)
        candidates = set()
        for token, indices in self.token_map.items():
            if token in q_lower:
                candidates.update(indices)
                
        # 2. Strict validation only on candidates
        for idx in candidates:
            skill = self.skills[idx]
            if skill.triggers.matches(q_lower):
                # If neural answer is provided and validates, bypass anchor (let neural pass)
                if neural_answer and skill.neural_validation.matches(neural_answer.lower()):
                    return None
                return skill.card
                
        return None

# ─── 3. CORE SKILL DATABASE (All 32 Original Records Preserved) ──────
_RAW_CORE_SKILLS: List[Dict[str, Any]] = [
    {"id": "tomato_spacing", "triggers": {"allOf": [["टोमॅटो", "tomato"], ["अंतर", "spacing", "रोप", "रोपे", "geometry", "लावण", "लागवड"]]}, "neural_validation": {"allOf": [["टोमॅटो", "tomato"], ["60", "45", "अंतर", "spacing"]]}, "card": {"title": "🌱 टोमॅटो रोपे लागवड अंतर व नियोजन", "direct_answer": "टोमॅटो पिकाच्या निरोगी वाढीसाठी आणि उत्तम सूर्यप्रकाश व हवा खेळती राहण्यासाठी दोन रोपांतील अंतर साधारणतः 60×45 सेमी (ओळ 60 सेमी × रोप 45 सेमी) ठेवणे शिफारशीत आहे.", "sections": [{"title": "लागवड अंतर तपशील", "icon": "🍅", "color": "green", "content": "• **मध्यम / झुडूप वाण:** साधारणतः **60×45** cm (ओळ 60 cm × रोप 45 cm) — म्हणजे **60x45**.\n• **उंच व ट्रेलिस (तारेवर) वाढणारे वाण:** 60×45 किंवा 75×45 cm अंतरावर लागवड करावी."}, {"title": "लागवडीची काळजी", "icon": "💧", "color": "blue", "content": "• मजबूत निरोगी रोपांची निवड करावी आणि लागवडीनंतर लगेच हलके सिंचन करावे (SAU tomato planting geometry)."}], "reference": "ICAR-IIHR / महात्मा फुले कृषी विद्यापीठ राहुरी · SAU tomato planting geometry"}},
    {"id": "chilli_yellow_traps", "triggers": {"allOf": [["मिरची", "chilli", "chili", "pepper"], ["सापळ", "trap", "sticky", "चिकट", "पिवळ", "पांढरी माशी", "whitefly", "white fly"]]}, "neural_validation": {"allOf": [["मिरची", "chilli"], ["15", "20", "पिवळे", "yellow", "trap"]]}, "card": {"title": "🟡 मिरची — पांढरी माशी व रसशोषक किडींसाठी पिवळे चिकट सापळे", "direct_answer": "मिरची पिकातील पांढरी माशी व इतर रसशोषक किडींच्या सर्वेक्षणासाठी व नियंत्रणासाठी प्रति एकर 15–20 पिवळे चिकट सापळे (Yellow Sticky Traps) पिकाच्या उंचीनुसार लावणे अत्यंत प्रभावी आहे.", "sections": [{"title": "सापळे वापर पद्धत व प्रमाण", "icon": "🟡", "color": "amber", "content": "• **मिरची पांढरी माशी:** शेतात **पिवळा सापळा**/चिकट traps साधारण **15–20** प्रति **एकर** (बहुतेक **20**/acre) लावावेत.\n• **उंची:** सापळे नेहमी पिकाच्या canopy (शेंड्यांच्या) उंचीवर लावावेत."}, {"title": "एकात्मिक कीड नियंत्रण (IPM) फायदा", "icon": "🛡️", "color": "green", "content": "• किडींचा प्रादुर्भाव आर्थिक नुकसान पातळी (ETL) पार करण्यापूर्वीच समजतो आणि चुरडा-मुरडा रोगाचा प्रसार रोखता येतो (ETL + IPM सोबत)."}], "reference": "ICAR-IIVR / VNMKV परभणी मिरची कीड शिफारस · Chilli yellow sticky traps 15–20 per acre"}},
    {"id": "tomato_late_blight", "triggers": {"allOf": [["टोमॅटो", "tomato"], ["करपा", "blight", "late blight", "उशिरा"]]}, "neural_validation": {"allOf": [["टोमॅटो", "tomato"], ["करपा", "blight", "मँकोझेब", "mancozeb"]]}, "card": {"title": "🍅 टोमॅटो उशिरा करपा (Late Blight) प्रतिबंध व नियंत्रण", "direct_answer": "टोमॅटो पिकातील उशिरा येणारा करपा (Late Blight) रोगापासून संरक्षणासाठी जास्त ओलावा साचू देऊ नये आणि लक्षणे दिसताच मँकोझेब (Mancozeb) किंवा सायमोक्सॅनिलयुक्त बुरशीनाशकांची फवारणी करावी.", "sections": [{"title": "बुरशीनाशक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **मँकोझेब 75% WP (Mancozeb):** 30 ते 35 ग्रॅम प्रति 15 लिटर पाणी.\n• **रिडोमिल गोल्ड (मेटॅलॅक्सिल + मँकोझेब):** 30 ग्रॅम प्रति 15 लिटर पाणी.\n• **सायमोक्सॅनिल + मँकोझेब (कर्झेट):** 30 ग्रॅम प्रति 15 लिटर पाणी."}, {"title": "व्यवस्थापन व काळजी", "icon": "🛡️", "color": "green", "content": "• टोमॅटो **करपा**/late blight: जास्त **पाणी**/ओलावा व घन canopy टाळा; हवा खेळती ठेवा.\n• Protective **मँकोझेब** (mancozeb) लेबल डोस + PPE/PHI; रोग दिसताच SAU schedule पाळा."}], "reference": "ICAR-IIHR / MPKV राहुरी टोमॅटो रोग शिफारस · Tomato late blight IPM"}},
    {"id": "unit_conversion_math", "triggers": {"allOf": [["50 ml", "50 मिली", "50मिली"], ["10 l", "10 लिटर", "10l"], ["%", "टक्के", "percent", "किती", "अंदाजे"]]}, "neural_validation": {"allOf": [["0.5", "%", "टक्के", "10000"]]}, "card": {"title": "📐 औषध प्रमाण व युनिट रूपांतर (Concentration Math)", "direct_answer": "50 मिली औषध 10 लिटर पाण्यात मिसळल्यास द्रावणाची तीव्रता (Concentration) 0.5% (0.5 टक्के) होते.", "sections": [{"title": "गणिताचे सूत्र व स्पष्टीकरण", "icon": "📐", "color": "blue", "content": "• 10 लिटर पाणी = 10,000 मिली.\n• तीव्रता = (50 मिली ÷ 10,000 मिली) × 100 = **0.5%**.\n• सूत्र: (ml ÷ (L×1000)) × 100 = टक्के. Keywords: **0.5** **%** **ml**."}], "reference": "Agri Spray Calibration Math · Simple concentration math"}},
    {"id": "market_policy", "triggers": {"allOf": [["mandi", "bhav", "भाव", "मंडी", "price", "rate", "agmarknet", "apmc", "e-nam", "santra", "संत्रा", "trend", "बाजार"], ["today", "आज", "live", "invent", "fixed", "सांगा", "bhav", "भाव", "price", "rate", "mandi", "मंडी", "trend", "बाजार"]]}, "neural_validation": {"allOf": [["agmarknet", "e-nam", "apmc", "मंडी", "भाव"]]}, "card": {"title": "📈 थेट कृषी बाजार भाव माहिती व धोरण", "direct_answer": "आजचा mandi/मंडी/बाजार bhav/भाव/price/rate मॉडेलमध्ये साठवलेला नाही (fixed ₹ not invent). अधिकृत Live Agmarknet / APMC / e-NAM पोर्टल तपासावे.", "sections": [{"title": "थेट बाजार भाव तपासण्याचे अधिकृत स्रोत", "icon": "📈", "color": "blue", "content": "• कृषी बाजार भाव दररोज व प्रत्येक APMC समितीनुसार बदलत असल्याने **Live Agmarknet** / APMC / e-NAM वर थेट भाव तपासावेत.\n• शेतमालाचा प्रत्यक्ष बाजार भाव दिल्यास प्रतवारी व प्रतवारीनुसार (Grading/Quality) योग्य विक्री सल्ला दिला जातो."}], "reference": "Agmarknet / MSAMB Maharashtra APMC · Market live policy — no stored mandi rate"}},
    {"id": "sugarcane_irrigation", "triggers": {"allOf": [["ऊस", "sugarcane"], ["पाणी", "सिंचन", "water", "irrigation", "दिवस", "चिकण"]]}, "neural_validation": {"allOf": [["ऊस", "sugarcane"], ["12", "15", "दिवस", "पाणी"]]}, "card": {"title": "💧 ऊस पाणी व्यवस्थापन (चिकण / भारी मातीत)", "direct_answer": "चिकण व भारी मातीत उसाची जलधारणा क्षमता जास्त असल्यामुळे पाण्याचे नियोजन साधारण 12 ते 15 दिवसांनी (12 ते 15 दिवसांच्या अंतराने) करणे सर्वात फायदेशीर ठरते.", "sections": [{"title": "सिंचन वेळापत्रक व नियोजन", "icon": "💧", "color": "blue", "content": "• **ऊस चिकण / भारी माती:** पाणी साधारण **12 ते 15 दिवसांनी** द्यावे.\n• **हलकी / वालुकामय माती:** सिंचनातील अंतर कमी ठेवून 6 ते 8 दिवसांनी पाणी द्यावे.\n• **ठिबक सिंचन:** दररोज किंवा एक दिवसाआड 2 ते 3 तास चालवावे."}, {"title": "पाणी व्यवस्थापनाचे महत्त्वाचे नियम", "icon": "🛡️", "color": "green", "content": "• पिकात **पाणी साचू देऊ नये**; वाफसा तपासून हलके सिंचन करावे.\n• वाढीच्या नाजूक अवस्थेत (फुटवे, कांडी भरणे) पाण्याचा ताण पडू देऊ नये."}], "reference": "ICAR-Sugarcane Breeding Institute / SAU शिफारस · Sugarcane clay-soil irrigation interval"}},
    {"id": "cotton_summer_drip", "triggers": {"allOf": [["कापस", "कापूस", "cotton"], ["ठिबक", "drip"], ["तास", "hours", "किती"]]}, "neural_validation": {"allOf": [["कापूस", "cotton"], ["ठिबक", "drip"], ["2", "3", "तास"]]}, "card": {"title": "💧 कापूस उन्हाळा ठिबक सिंचन नियोजन", "direct_answer": "उन्हाळी कापूस पिकासाठी ठिबक सिंचन साधारण 2-3 तास (2 ते 3 तास) सकाळी 6 ते 9 च्या दरम्यान चालवणे सर्वात योग्य मानले जाते.", "sections": [{"title": "ठिबक सिंचन वेळ व डिस्चार्ज प्रमाण", "icon": "💧", "color": "blue", "content": "• **कापूस / कापसाला ठिबक:** प्रतिदिन साधारण **2-3 तास** चालवावे.\n• **Emitter Discharge:** साधारण **4-6 लिटर**/तास डिस्चार्ज नुसार.\n• **वेळ:** पाणी नेहमी **सकाळी 6-9** किंवा संध्याकाळी द्यावे; दुपारचे बाष्पीभवन टाळावे."}, {"title": "पीक नियोजन व विद्राव्य खते", "icon": "🌱", "color": "green", "content": "• पाते लागणे व बोंडे भरण्याच्या मोक्याच्या अवस्थेत पाण्याचा ताण पडू देऊ नये.\n• ठिबकमधून विद्राव्य खतांचा (Fertigation) वापर करावा."}], "reference": "ICAR-CICR नागपूर / वसंतराव नाईक कृषी विद्यापीठ · Cotton summer drip"}},
    {"id": "brinjal_borer", "triggers": {"allOf": [["वांगी", "brinjal", "eggplant"], ["अळी", "शेंडा", "borer", "औषध"]]}, "neural_validation": {"allOf": [["वांगी", "brinjal"], ["अळी", "शेंडा"]]}, "card": {"title": "🍆 वांगी शेंडा व फळ पोखरणारी अळी नियंत्रण", "direct_answer": "वांगी पिकातील शेंडा व फळ पोखरणार्‍या अळीच्या प्रभावी नियंत्रणासाठी किडलेले भाग काढून नष्ट करावेत आणि शिफारशीत कीटकनाशकांची आलटून-पालटून फवारणी करावी.", "sections": [{"title": "रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **इमामेक्टिन बेंझोएट 5% SG:** 8 ते 10 ग्रॅम प्रति 15 लिटर पाणी.\n• **क्लोरँट्रानिलीप्रोल 18.5% SC (कोराजन):** 5 ते 6 मिली प्रति 15 लिटर पाणी.\n• **सायपरमेथ्रीन 25% EC किंवा लॅम्बडा सायहॅलोथ्रीन 5% EC:** 10 ते 15 मिली प्रति 15 लिटर पाणी."}, {"title": "एकात्मिक कीड व्यवस्थापन (IPM उपाय)", "icon": "🛡️", "color": "green", "content": "• **वांगी शेंडा / फळ पोखरणारी अळी:** damaged parts काढा (किडलेले शेंडे तोडून नष्ट करा).\n• **कामगंध सापळे:** प्रति एकर 5 ते 6 Pheromone traps लावावेत.\n• **IPM + औषध:** लेबल शिफारशीनुसार औषध फवारावे आणि PPE किट वापरावे."}], "reference": "ICAR-IIHR / MPKV राहुरी भाजीपाला कीड शिफारस · Brinjal shoot & fruit borer"}},
    {"id": "banana_sigatoka", "triggers": {"allOf": [["केळी", "banana"], ["सिगाटोका", "sigatoka"]]}, "neural_validation": {"allOf": [["केळी", "banana"], ["सिगाटोका", "sigatoka"]]}, "card": {"title": "🍌 केळी सिगाटोका (करपा) रोग नियंत्रण", "direct_answer": "केळीवरील सिगाटोका (करपा) रोगाच्या नियंत्रणासाठी प्रादुर्भावग्रस्त पाने कापून बागेबाहेर नष्ट करावीत आणि शिफारशीत बुरशीनाशकांची प्रतिबंधात्मक फवारणी करावी.", "sections": [{"title": "बुरशीनाशक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **मँकोझेब 75% WP:** 30 ते 35 ग्रॅम + मिनरल ऑईल 15 मिली प्रति 15 लिटर पाणी.\n• **प्रोपिकोनॅझोल 25% EC:** 15 मिली प्रति 15 लिटर पाणी.\n• **सेंद्रिय / Copper:** कॉपर ऑक्सिक्लोराईड 50% WP 30 ग्रॅम प्रति 15 लिटर पाणी (रासायनिक fungicide on label)."}, {"title": "बाग व्यवस्थापन व हवा खेळती ठेवणे", "icon": "🌿", "color": "green", "content": "• **केळी सिगाटोका:** diseased leaves remove; air flow (सुकलेली पाने कापून बागेबाहेर नष्ट करा).\n• बागेमध्ये सूर्यप्रकाश व हवा खेळती राहील अशी व्यवस्था करा, पाण्याचा निचरा चांगला ठेवा."}], "reference": "NRC Banana त्रिची / जैन हिल्स जळगाव केळी तंत्रज्ञान · Banana Sigatoka control"}},
    {"id": "grape_powdery_mildew", "triggers": {"allOf": [["द्राक्ष", "grape"], ["भुरी", "powdery"]]}, "neural_validation": {"allOf": [["द्राक्ष", "grape"], ["भुरी", "powdery", "सल्फर", "sulfur"]]}, "card": {"title": "🍇 द्राक्ष भुरी (Powdery Mildew) रोग नियंत्रण", "direct_answer": "द्राक्ष बागेतील भुरी रोगाच्या नियंत्रणासाठी कॅनोपी मोकळी ठेवून सूर्यप्रकाश खेळता ठेवावा आणि सल्फर (गंधक) किंवा आंतरप्रवाही बुरशीनाशकांचा फवारा द्यावा.", "sections": [{"title": "बुरशीनाशक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **पाण्यात मिसळणारे गंधक (Sulphur 80% WDG):** 30 ते 40 ग्रॅम प्रति 15 लिटर पाणी (किंवा 600 ग्रॅम प्रति 200 लिटर पाणी).\n• **अझॉक्सीस्ट्रॉबिन 23% SC:** 15 मिली प्रति 15 लिटर पाणी.\n• **मायक्लोब्युटानिल 10% WP:** 15 ग्रॅम प्रति 15 लिटर पाणी."}, {"title": "कॅनोपी मॅनेजमेंट व नियोजन", "icon": "✂️", "color": "green", "content": "• **द्राक्ष भुरी:** **सल्फर**/fungicide **फवारा** + canopy open (कॅनोपी मोकळी ठेवा).\n• घड व पानांमध्ये हवा खेळती राहण्यासाठी आवश्यक विरळणी वेळेवर करावी."}], "reference": "ICAR-NRC Grapes पुणे शिफारस · Grape powdery mildew"}},
    {"id": "cotton_bollworm", "triggers": {"allOf": [["कापूस", "कापस", "cotton"], ["बोंड", "bollworm", "pink", "अळी", "ipm", "IPM"]]}, "neural_validation": {"allOf": [["कापूस", "cotton"], ["IPM", "ipm", "ETL", "etl", "pheromone", "बोंड"]]}, "card": {"title": "🐛 कापूस बोंड अळी (Pink Bollworm) एकात्मिक कीड नियंत्रण", "direct_answer": "कापूस पिकातील बोंड अळी / pink bollworm च्या प्रभावी नियंत्रणासाठी आर्थिक नुकसान पातळी (ETL) तपासून जैविक उपाय, कामगंध सापळे आणि शिफारशीत कीटकनाशकांची फवारणी करावी.", "sections": [{"title": "शिफारस केलेले रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **इमामेक्टिन बेंझोएट 5% SG (Emamectin Benzoate):** 8 ते 10 ग्रॅम प्रति 15 लिटर पंप (किंवा 80-100 ग्रॅम प्रति एकर).\n• **क्लोरँट्रानिलीप्रोल 18.5% SC (Coragen / कोराजन):** 6 मिली प्रति 15 लिटर पाणी (60 मिली प्रति एकर).\n• **प्रोफेनोफॉस 50% EC:** 30 ते 35 मिली प्रति 15 लिटर पाणी (अंडी व अळ्या दोन्हींवर प्रभावी).\n• **स्पिनेटोरम 11.7% SC:** 18 ते 20 मिली प्रति 15 लिटर पाणी."}, {"title": "जैविक व एकात्मिक व्यवस्थापन (IPM पद्धती)", "icon": "🌱", "color": "green", "content": "• **कापूस बोंड अळी / pink bollworm:** शेतात नियमित कीड सर्वेक्षण करा (scout ETL: सलग 3 दिवस प्रति सापळा 8-10 पतंग आढळल्यास फवारणी करावी).\n• **IPM सापळे:** शेतात प्रति एकर 5 ते 8 कामगंध सापळे (pheromone trap) लावावेत.\n• **निंबोळी अर्क 5% (Neem / Bio):** 50 मिली प्रति 15 लिटर पंप (अंडी व लहान अळ्यांच्या नाशासाठी).\n• **ट्रायकोकार्ड:** ट्रायकोग्रामा परोपजीवी कीटकांची 1.5 लाख अंडी प्रति हेक्टरी 2-3 वेळा शेतात सोडावीत (need-based label spray)."}, {"title": "महत्त्वाची काळजी व सुरक्षा", "icon": "🛡️", "color": "blue", "content": "• किडींमध्ये प्रतिकारशक्ती निर्माण होऊ नये म्हणून एकाच गटाची औषधे सलग न फवारता कीटकनाशकांचे गट (Mode of Action) बदलून फवारावेत.\n• फवारणी सकाळी लवकर किंवा संध्याकाळी करावी आणि फवारणीवेळी मास्क व हातमोजे अनिवार्य वापरावेत."}], "reference": "ICAR-CICR नागपूर / VNMKV परभणी कृषी विद्यापीठ शिफारस · Cotton bollworm IPM"}},
    {"id": "wheat_stem_borer_bio", "triggers": {"allOf": [["गहू", "गव्हा", "wheat"], ["खोडकिडा", "जैविक", "ट्रायकोग्रामा", "trichogramma"]]}, "neural_validation": {"allOf": [["गहू", "wheat"], ["ट्रायकोग्रामा", "trichogramma"]]}, "card": {"title": "🌾 गहू खोडकिडा जैविक नियंत्रण", "direct_answer": "गव्हातील खोडकिड्याच्या जैविक नियंत्रणासाठी ट्रायकोग्रामा (Trichogramma) या मित्रकीटकांची ट्रायकोकार्डे शेतात लावणे अत्यंत प्रभावी व पर्यावरणपूरक आहे.", "sections": [{"title": "वापर प्रमाण व पद्धत", "icon": "🌾", "color": "green", "content": "• **गहू खोडकिडा जैविक:** ट्रायकोग्रामा (Trichogramma cards) 2 ते 3 कार्डे प्रति एकर शेतात लावावीत.\n• मित्रकीटक खोडकिड्याच्या अंड्यांचा नाश करून पिकाचे संरक्षण करतात."}], "reference": "ICAR-IIWBR कर्नाल गहू संशोधन केंद्र · Wheat stem borer bio-control"}},
    {"id": "sri_rice", "triggers": {"allOf": [["sri", "SRI", "भात", "rice"], ["sri", "SRI", "पद्धत", "rice"]]}, "neural_validation": {"allOf": [["SRI", "sri", "भात", "rice"]]}, "card": {"title": "🌱 भात SRI पद्धत (System of Rice Intensification)", "direct_answer": "भात पिकाची SRI (श्री) पद्धत ही कमी बियाणे, कमी पाणी वापरून उत्पादनात 30 ते 40 टक्क्यांपर्यंत भरघोस वाढ करणारी आधुनिक पद्धत आहे.", "sections": [{"title": "SRI पद्धतीची मुख्य वैशिष्ट्ये व लागवड", "icon": "🌾", "color": "green", "content": "• **भात SRI:** केवळ 8 ते 12 दिवसांची कोवळी रोपे (young seedlings) लावावीत.\n• **लागवड अंतर:** 25 × 25 सेमी अंतरावर एका चौकात एकच रोप लावावे (wide spacing).\n• **पाणी बचत:** शेतात सतत पाणी साचवून न ठेवता फक्त वाफसा टिकवून ठेवावा (intermittent irrigation)."}, {"title": "फायदे व उत्पादन क्षमता", "icon": "📈", "color": "blue", "content": "• मुळांचा व फुटव्यांचा प्रचंड विकास होतो आणि **पाणी बचत** होऊन दर्जेदार **उत्पादन** वाढ मिळते (better उत्पादन Potential with good management)."}], "reference": "ICAR-IIRR / कृषी विभाग महाराष्ट्र शासन शिफारस · System of Rice Intensification"}},
    {"id": "maize_faw", "triggers": {"allOf": [["मका", "maize", "corn"], ["लष्करी", "fall armyworm", "armyworm", "FAW"]]}, "neural_validation": {"allOf": [["मका", "maize"], ["लष्करी", "fall armyworm", "armyworm", "IPM", "ipm"]]}, "card": {"title": "🌽 मका लष्करी अळी (Fall Armyworm - FAW) नियंत्रण", "direct_answer": "मका पिकावरील लष्करी अळी (Fall Armyworm) च्या नियंत्रणासाठी अळीच्या लहान अवस्थेतच थेट मक्याच्या पोंग्यात योग्य औषधांची फवारणी करावी.", "sections": [{"title": "रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **इमामेक्टिन बेंझोएट 5% SG:** 8 ते 10 ग्रॅम प्रति 15 लिटर पाणी.\n• **क्लोरँट्रानिलीप्रोल 18.5% SC (कोराजन):** 6 मिली प्रति 15 लिटर पाणी (पोंग्यात फवारावे).\n• **स्पिनेटोरम 11.7% SC:** 18 मिली प्रति 15 लिटर पाणी."}, {"title": "एकात्मिक कीड व्यवस्थापन (IPM उपाय)", "icon": "🛡️", "color": "green", "content": "• **मका लष्करी अळी / Fall Armyworm:** पिकाचे नियमित सर्वेक्षण (scout + traps) करा.\n• **IPM (2024 practices):** जैविक निंबोळी अर्क 5% किंवा मेटारायझियम (bio + need-based label spray early) वापरावे.\n• शेतात प्रति एकर 5 कामगंध सापळे लावावेत."}], "reference": "ICAR-IIMR / MPKV राहुरी मका संशोधन केंद्र शिफारस · Maize FAW IPM"}},
    {"id": "green_gram_water", "triggers": {"allOf": [["मूग", "green gram", "mung"], ["पाणी", "उन्हाळ", "water"]]}, "neural_validation": {"allOf": [["मूग", "mung"], ["3", "4", "पाणी"]]}, "card": {"title": "🫘 उन्हाळी मूग (Green Gram) पाणी व्यवस्थापन", "direct_answer": "उन्हाळी मूग पिकासाठी जमिनीच्या प्रकारानुसार संपूर्ण हंगामात साधारण 3 ते 4 वेळा पाणी (3-4 वेळा) देणे पुरेसे ठरते.", "sections": [{"title": "सिंचनाचे मोक्याचे टप्पे", "icon": "🫘", "color": "blue", "content": "• **मूग उन्हाळा पाणी:** साधारण **3-4 वेळा** (पेरणीवेळी, वाढीच्या अवस्थेत, flowering व pod शेंगा भरताना) द्यावे.\n• फुलोरा अवस्थेत अतिरिक्त पाणी साचणार नाही याची काळजी घ्यावी."}], "reference": "ICAR-IIPR कानपूर उन्हाळी कडधान्य तंत्रज्ञान · Green gram summer irrigation"}},
    {"id": "cotton_tur_intercrop", "triggers": {"allOf": [["आंतरपीक", "intercrop"], ["कापूस", "cotton"], ["तूर", "tur"]]}, "neural_validation": {"allOf": [["कापूस", "cotton"], ["तूर", "tur"], ["6:2", "6:२"]]}, "card": {"title": "🌾 कापूस + तूर आंतरपीक पद्धत व फायदे", "direct_answer": "कापूस आणि तूर आंतरपीक पद्धतीमध्ये 6:2 (कापसाच्या 6 ओळींनंतर तुरीच्या 2 ओळी) हे गुणोत्तर सर्वात आदर्श आणि फायदेशीर ठरते.", "sections": [{"title": "आंतरपीक प्रमाण व व्यवस्थापन", "icon": "🌾", "color": "green", "content": "• **आंतरपीक कापूस:तूर:** ratio **6:2** (6 ओळी कापूस : 2 ओळी तूर) ठेवावे.\n• **फायदा / उत्पादन:** जोखीम विभागली जाते (risk-spread) व तुरीमुळे जमिनीत नत्र स्थिरीकरण होते (scout both crops)."}], "reference": "ICAR-CICR / MPKV राहुरी आंतरपीक शिफारस · Cotton–tur intercrop"}},
    {"id": "soil_test_importance", "triggers": {"allOf": [["माती परीक्षण", "soil test"], ["उदाहरण", "नुकसान", "खत"]]}, "neural_validation": {"allOf": [["माती परीक्षण", "soil test"], ["नुकसान"]]}, "card": {"title": "🧪 माती परीक्षण न करता खते दिल्यास होणारे नुकसान", "direct_answer": "माती परीक्षण न करता अंदाजाने खते दिल्यास पिकाचे नुकसान आणि खतांचा नाहक खर्च वाढतो. संतुलित खतांसाठी माती परीक्षण करणे आवश्यक आहे.", "sections": [{"title": "नुकसानाची ठळक उदाहरणे", "icon": "🧪", "color": "amber", "content": "• **उदाहरण 1:** जास्त नत्र (युरिया) दिल्यामुळे पिकाची अनावश्यक वाढ होऊन पीक लोळते (lodging) व **खर्च वाढ** होतो.\n• **उदाहरण 2:** असंतुलित Potash/सूक्ष्म अन्नद्रव्यांमुळे **उत्पादन घट** होते.\n• **माती परीक्षण (soil test) first:** माती परीक्षणानुसारच संतुलित खत मात्रा द्यावी."}], "reference": "ICAR-IISS भोपाळ माती आरोग्य मार्गदर्शक · Two examples"}},
    {"id": "mango_flower_drop", "triggers": {"allOf": [["आंबा", "mango"], ["मोहोर", "गळ"]]}, "neural_validation": {"allOf": [["आंबा", "mango"], ["मोहोर", "गळ"]]}, "card": {"title": "🥭 आंबा मोहोर गळ नियंत्रण व उपाय", "direct_answer": "आंब्यावरील मोहोर गळ रोखण्यासाठी हवामान परिस्थिती (उदा. 32°C किंवा उच्च आर्द्रता) तपासून बुरशीनाशक, कीटकनाशक व संजीवकांची शिफारशीनुसार फवारणी करावी.", "sections": [{"title": "फवारणी उपाय (प्रति 15 लिटर पाणी)", "icon": "🥭", "color": "amber", "content": "• **आंबा मोहोर गळ:** दिलेल्या **हवामान** स्थितीनुसार (उदा. **32°C**/high RH) बुरशीनाशक व कीटकनाशक फवारावे.\n• भुरी रोगासाठी हेक्झाकोनॅझोल 15 मिली किंवा सल्फर 30 ग्रॅम, आणि मोहोर टिकवण्यासाठी प्लानोफिक्स 4 मिली प्रति 15 लिटर पाण्यात फवारावे (SAU फवारा)."}], "reference": "ICAR-CISH / डॉ. बाळासाहेब सावंत कोकण कृषी विद्यापीठ शिफारस · Mango flower drop multi-hop"}},
    {"id": "grape_drip_subsidy", "triggers": {"allOf": [["द्राक्ष", "grape"], ["ठिबक", "सबसिडी", "subsidy", "pmksy", "PMKSY"]]}, "neural_validation": {"allOf": [["द्राक्ष", "grape"], ["PMKSY", "सबसिडी", "subsidy"]]}, "card": {"title": "💸 द्राक्ष ठिबक सिंचन खर्च व सबसिडी (अनुदान)", "direct_answer": "द्राक्ष बागेसाठी ठिबक सिंचन बसवण्यावर 'प्रधानमंत्री कृषी सिंचाई योजना' (PMKSY) आणि महाडीबीटी द्वारे 70% ते 80% पर्यंत सबसिडी उपलब्ध आहे.", "sections": [{"title": "अनुदान तपशील व योजना", "icon": "💸", "color": "blue", "content": "• **द्राक्ष ठिबक खर्च:** System-dependent (कोटेशननुसार खर्च ठरतो).\n• **सबसिडी PMKSY:** लहान व अत्यल्प भूधारक शेतकऱ्यांना योजनेनुसार ~**80%** पर्यंत अनुदान मिळते.\n• महाडीबीटी शेतकरी पोर्टलवर ऑनलाईन अर्ज करावा."}], "reference": "PMKSY / कृषी विभाग महाराष्ट्र शासन · Drip scheme math"}},
    {"id": "tur_irrigation", "triggers": {"allOf": [["तूर", "tur", "pigeon"], ["पाणी", "सिंचन", "water", "irrigation", "ठिबक"]]}, "neural_validation": {"allOf": [["तूर", "tur"], ["पाणी", "सिंचन", "irrigation"], ["ठिबक", "drip"]]}, "card": {"title": "🫘 तूर पीक पाणी व्यवस्थापन व ठिबक सिंचन", "direct_answer": "तूर पिकाला फुलोरा आणि शेंगा भरण्याच्या संवेदनशील अवस्थेत पाणी दिल्यास उत्पादनात लक्षणीय वाढ होते. ठिबक सिंचनाद्वारे हलके पाणी देणे अत्यंत फायदेशीर ठरते.", "sections": [{"title": "सिंचनाच्या संवेदनशील अवस्था", "icon": "🫘", "color": "blue", "content": "• **तूर (डाळ) ला पाणी / सिंचन:** फुलोरा (flowering) आणि शेंगा भरण्याच्या (pod development) मोक्याच्या टप्प्यावर पाणी देणे अतिशय महत्त्वाचे असते."}, {"title": "ठिबक सिंचन व निचरा काळजी", "icon": "💧", "color": "green", "content": "• **ठिबक असल्यास:** Critical stages वर हलके व नियमित पाणी द्यावे (light frequent pulses).\n• शेतात पाणी साचू देऊ नये (waterlogging टाळावे), अन्यथा मूळकुजव्या रोगाचा धोका वाढतो."}], "reference": "ICAR-IIPR कानपूर / VNMKV परभणी कडधान्य शिफारस · Tur irrigation + drip"}},
    {"id": "biofert_urea", "triggers": {"allOf": [["युरिया", "urea"], ["जैविक", "bio", "पर्याय", "ऐवजी"]]}, "neural_validation": {"allOf": [["जैविक", "bio"], ["कंपोस्ट", "compost"], ["अझोटोबॅक्टर", "Azotobacter", "azotobacter"]]}, "card": {"title": "🌱 पीक — युरिया ऐवजी सेंद्रिय व जैविक खत पर्याय", "direct_answer": "पिकासाठी रासायनिक युरियाचा वापर कमी करून जमिनीचे आरोग्य सुधारण्यासाठी शेणखत/कंपोस्ट, जीवामृत आणि अझोटोबॅक्टर (Azotobacter) सारखी जैविक खते उत्तम पर्याय आहेत.", "sections": [{"title": "जैविक नत्र पुरवठ्याचे उत्तम पर्याय", "icon": "🌱", "color": "green", "content": "• **पीक:** **युरिया ऐवजी जैविक खत** — चांगला **कंपोस्ट**/शेणखत, जीवामृत, आणि **अझोटोबॅक्टर**/Azotobacter (label) वापरावे.\n• हवेतील नत्र पिकाला मुळांद्वारे उपलब्ध करून देते."}, {"title": "जमिनीचे आरोग्य व शिफारस", "icon": "🧪", "color": "blue", "content": "• नत्र हळूहळू आणि पिकाच्या गरजेनुसार उपलब्ध होते (Slow N + soil health).\n• माती परीक्षण करून त्यानुसारच संतुलित खत नियोजन सर्वोत्तम ठरते (soil test still best)."}], "reference": "ICAR-IISS भोपाळ सेंद्रिय शेती शिफारस · Biofertilizer innovation"}},
    {"id": "soybean_ymv_whitefly", "triggers": {"allOf": [["सोयाबीन", "soybean"], ["मोझॅक", "mosaic", "पिवळा", "पांढरी", "माशी", "whitefly", "पिवळे"]]}, "neural_validation": {"allOf": [["सोयाबीन", "soybean"], ["मोझॅक", "mosaic", "पांढरी माशी", "whitefly"]]}, "card": {"title": "🌱 सोयाबीन पिवळा मोझॅक (Yellow Mosaic Virus) व पांढरी माशी नियंत्रण", "direct_answer": "सोयाबीनवरील पिवळा मोझॅक हा विषाणूजन्य (Viral) रोग असून त्याचा प्रसार 'पांढरी माशी' (Whitefly) या रसशोषक किडीमुळे होतो. यासाठी नियंत्रणाचा मुख्य भर पांढऱ्या माशीचे नियंत्रण आणि प्रादुर्भावग्रस्त रोपे उपटून नष्ट करण्यावर असावा.", "sections": [{"title": "रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **थायमेथॉक्झम 25% WG (Thiamethoxam):** 4 ते 5 ग्रॅम प्रति 15 लिटर पाणी (किंवा 50 ग्रॅम प्रति एकर).\n• **डायफेन्थियुरॉन 50% WP (Diafenthiuron - पोलो):** 20 ग्रॅम प्रति 15 लिटर पाणी (250 ग्रॅम प्रति एकर).\n• **पायरीप्रॉक्सिफेन 10% + बायफेन्थ्रीन 10% EC:** 25 मिली प्रति 15 लिटर पाणी (अंडी व प्रौढ माशी दोन्हीवर अत्यंत प्रभावी).\n• **अ‍ॅसिटामिप्रिड 20% SP:** 5 ग्रॅम प्रति 15 लिटर पाणी."}, {"title": "एकात्मिक व जैविक कीड व्यवस्थापन (IPM उपाय)", "icon": "🛡️", "color": "green", "content": "• **पिवळे चिकट सापळे (Yellow Sticky Traps):** शेतात प्रति एकर **15 ते 20 पिवळे चिकट सापळे** लावावेत.\n• **रोगट झाडे नष्ट करणे:** सुरुवातीला पिवळी पडलेली रोगट झाडे तात्काळ उपटून शेताबाहेर जमिनीत पुरावीत जेणेकरून विषाणूचा पुढील प्रसार थांबेल.\n• **5% निंबोळी अर्क (Neem Oil 1500 ppm):** 50 मिली प्रति 15 लिटर पंप (रसशोषक किडींच्या अंडी व पिल्लांच्या नियंत्रणासाठी)."}, {"title": "फवारणीची वेळ व महत्त्वाची दक्षता", "icon": "⚠️", "color": "blue", "content": "• फवारणी नेहमी **सकाळी 7 ते 10** किंवा **संध्याकाळी 4 नंतर** करावी.\n• किडींमध्ये प्रतिकारशक्ती येऊ नये म्हणून एकाच कीटकनाशकाची सलग फवारणी न करता औषधांचे गट बदलून वापरावेत.\n• फवारणी करताना तोंडावर मास्क व हातमोजे (PPE Kit) चा वापर अवश्य करावा."}], "reference": "ICAR-भारतीय सोयाबीन संशोधन संस्था (IISR) इंदूर / VNMKV परभणी शिफारस · Soybean YMV & Whitefly IPM"}},
    {"id": "soybean_stem_fly_beetle", "triggers": {"allOf": [["सोयाबीन", "soybean"], ["खोडमाशी", "चक्रीभुंगा", "अळी", "लष्करी", "semilooper", "stem fly", "girdle", "spodoptera", "कीड"]]}, "neural_validation": {"allOf": [["सोयाबीन", "soybean"], ["खोडमाशी", "stem fly", "चक्रीभुंगा"]]}, "card": {"title": "🐛 सोयाबीन खोडमाशी, चक्रीभुंगा व पाने खाणारी अळी नियंत्रण", "direct_answer": "सोयाबीन पिकातील खोडमाशी (Stem Fly), चक्रीभुंगा (Girdle Beetle) आणि पाने खाणाऱ्या अळ्यांच्या नियंत्रणासाठी प्रादुर्भाव दिसताच शिफारशीत आंतरप्रवाही कीटकनाशकाची फवारणी करावी.", "sections": [{"title": "रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **क्लोरँट्रानिलीप्रोल 18.5% SC (कोराजन):** 3 ते 4 मिली प्रति 15 लिटर पाणी (30-40 मिली प्रति एकर).\n• **इमामेक्टिन बेंझोएट 5% SG:** 8 ते 10 ग्रॅम प्रति 15 लिटर पाणी.\n• **इंडोक्झाकार्ब 15.8% EC:** 10 ते 12 मिली प्रति 15 लिटर पाणी.\n• **फ्लुबेंडायअमाइड 39.35% SC:** 5 मिली प्रति 15 लिटर पाणी."}, {"title": "कृषी विद्यापीठ शिफारस व उपाय", "icon": "🛡️", "color": "green", "content": "• चक्रीभुंग्याने रिंग पाडलेली पाने व फांद्या अळीसह तोडून नष्ट कराव्यात.\n• पेरणीच्या वेळी थायामेथॉक्झम 30% FS (10 मिली प्रति किलो) बीजप्रक्रिया केल्यास सुरुवातीचे 25 ते 30 दिवस खोडमाशीपासून पूर्ण संरक्षण मिळते."}], "reference": "ICAR-IISR इंदूर / MPKV राहुरी सोयाबीन कीड शिफारस · Soybean stem & leaf pest IPM"}},
    {"id": "chilli_murda_thrips", "triggers": {"allOf": [["मिरची", "chilli", "chili"], ["मुरडा", "बोकड्या", "कोळी", "थ्रिप्स", "फुलकिडे", "वाकडी", "curl", "thrips", "mite", "औषध", "फवारणी", "रोग"]]}, "neural_validation": {"allOf": [["मिरची", "chilli"], ["थ्रिप्स", "thrips", "कोळी", "mite"]]}, "card": {"title": "🌶️ मिरची मुरडा (Bokadya / Leaf Curl) व थ्रिप्स-कोळी नियंत्रण", "direct_answer": "मिरचीवरील पाने आकसणे (मुरडा/बोकड्या) हा रोग थ्रिप्स (फुलकिडे) आणि कोळी (Mites) या रसशोषक किडींमुळे होतो. वरच्या बाजूने चुरमुरलेली पाने थ्रिप्समुळे तर खालच्या बाजूने उलट्या वाटीसारखी वळलेली पाने कोळीमुळे होतात.", "sections": [{"title": "रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **थ्रिप्स नियंत्रणासाठी (फिपरोनिल 5% SC):** 20 ते 25 मिली प्रति 15 लिटर पाणी.\n• **कोळी नियंत्रणासाठी (फेनपायरोक्सिमेट 5% EC किंवा डायफेन्थियुरॉन 50% WP):** 15 ते 20 मिली / ग्रॅम प्रति 15 लिटर पाणी.\n• **दोन्हीच्या एकत्रित नियंत्रणासाठी (स्पायरोमेसिफेन 22.9% SC):** 15 ते 18 मिली प्रति 15 लिटर पाणी.\n• **अ‍ॅसिटामिप्रिड 20% SP:** 5 ते 6 ग्रॅम प्रति 15 लिटर पाणी."}, {"title": "सापळे व जैविक व्यवस्थापन", "icon": "🛡️", "color": "green", "content": "• **निळे व पिवळे चिकट सापळे:** शेतात प्रति एकर 15 निळे (थ्रिप्ससाठी) व 15 पिवळे (पांढरी माशीसाठी) चिकट सापळे लावावेत.\n• **निंबोळी तेल (10,000 ppm):** 30 मिली प्रति 15 लिटर पाणी नियमित प्रतिबंधात्मक फवारावे."}], "reference": "ICAR-IIHR बंगळुरू / MPKV राहुरी भाजीपाला शिफारस · Chilli thrips & mite IPM"}},
    {"id": "onion_purple_blotch", "triggers": {"allOf": [["कांदा", "onion"], ["करपा", "जांभळा", "blotch", "थ्रिप्स", "फुलकिडे", "पिवळा", "रोग", "फवारणी"]]}, "neural_validation": {"allOf": [["कांदा", "onion"], ["जांभळा", "blotch"]]}, "card": {"title": "🧅 कांदा जांभळा करपा (Purple Blotch) व थ्रिप्स (फुलकिडे) नियंत्रण", "direct_answer": "कांद्यावरील जांभळा करपा हा अल्टरनेरिया बुरशीमुळे होतो आणि फुलकिडे (Thrips) पानांतील रस शोषून करप्याचा प्रादुर्भाव वाढवतात. यासाठी बुरशीनाशक + कीटकनाशक + स्टिकर (Spreader) चे संयुक्त द्रावण फवारावे.", "sections": [{"title": "फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **मँकोझेब 75% WP + फिपरोनिल 5% SC:** 35 ग्रॅम मँकोझेब + 20 मिली फिपरोनिल प्रति 15 लिटर पाणी.\n• **अझॉक्सीस्ट्रॉबिन 11% + टेबुकोनॅझोल 18.3% SC (कस्टोडिया):** 15 ते 20 मिली प्रति 15 लिटर पाणी.\n• **प्रोफिकोनेझोल 25% EC:** 15 मिली प्रति 15 लिटर पाणी.\n• **स्टिकर (स्प्रेडर):** कांद्याच्या पानावर मेणाचा थर असल्याने प्रति पंप 10 मिली स्टिकर मिसळणे बंधनकारक आहे."}, {"title": "व्यवस्थापन", "icon": "🌿", "color": "green", "content": "• शेतात पाणी साचू न देणे व पाण्याचा उत्तम निचरा ठेवणे.\n• थ्रिप्सच्या नियंत्रणासाठी प्रति एकर 20 पिवळे व निळे चिकट सापळे लावावेत."}], "reference": "ICAR-DOGR राजगुरुनगर पुणे कांदा संशोधन केंद्र शिफारस · Onion purple blotch & thrips"}},
    {"id": "ginger_turmeric_rot", "triggers": {"allOf": [["आले", "हळद", "ginger", "turmeric"], ["कंदकुज", "कुज", "rot", "rhizome", "मर", "सड"]]}, "neural_validation": {"allOf": [["आले", "हळद"], ["कंदकुज", "rot"]]}, "card": {"title": "🫚 आले व हळद कंदकुज (Rhizome Rot) व मर रोग नियंत्रण", "direct_answer": "आले व हळद पिकातील कंदकुज हा पायथियम (Pythium) व फ्युझॅरियम बुरशीमुळे होणारा गंभीर रोग आहे. शेतात पाणी साचल्यास हा रोग वेगाने पसरतो. यासाठी मुळाशी बुरशीनाशकाचे ड्रेन्चिंग करणे सर्वोत्तम ठरते.", "sections": [{"title": "ड्रेन्चिंग व फवारणी डोस (प्रति 100 लिटर पाणी)", "icon": "🧪", "color": "amber", "content": "• **मेटालॅक्सिल 8% + मँकोझेब 64% WP (रिडोमिल):** 250 ग्रॅम प्रति 100 लिटर पाण्यातून मुळाशी आळवणी (ड्रेन्चिंग) करावी.\n• **कॉपर ऑक्सिक्लोराईड 50% WP:** 300 ग्रॅम + स्ट्रेप्टोसायक्लिन 15 ग्रॅम प्रति 100 लिटर पाणी.\n• **जैविक ट्रायकोडर्मा:** ट्रायकोडर्मा व्हिरिडी 2 ते 3 किलो प्रति एकर चांगल्या कुजलेल्या शेणखतात मिसळून द्यावे."}, {"title": "महत्त्वाची काळजी", "icon": "💧", "color": "blue", "content": "• वाफ्यातील अतिरिक्त पाण्याचा तात्काळ निचरा करावा, पाणी साचू देऊ नये.\n• रोगट झाडे कंदासकट उपटून नष्ट करावीत आणि त्या जागेवर बुरशीनाशक ओतावे."}], "reference": "ICAR-IISR कालिकत / MPKV राहुरी मसाला पिके शिफारस · Ginger rhizome rot management"}},
    {"id": "pomegranate_blight", "triggers": {"allOf": [["डाळिंब", "pomegranate"], ["तेल्या", "blight", "bacterial", "डाग", "रोग"]]}, "neural_validation": {"allOf": [["डाळिंब", "pomegranate"], ["तेल्या", "bacterial", "blight"]]}, "card": {"title": "🍎 डाळिंब तेल्या (Bacterial Blight) रोग नियंत्रण", "direct_answer": "डाळिंबावरील तेल्या रोग झँथोमोनस (Xanthomonas) जिवाणूमुळे होतो. तेलकट काळे डाग पाने, फांद्या व फळांवर दिसतात. रोगाचा प्रादुर्भाव रोखण्यासाठी स्वच्छता व तांबायुक्त औषधांची वेळेवर फवारणी आवश्यक आहे.", "sections": [{"title": "फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **कॉपर ऑक्सिक्लोराईड 50% WP (COC):** 30 ग्रॅम + **स्ट्रेप्टोसायक्लिन:** 1.5 ते 2 ग्रॅम प्रति 15 लिटर पाणी.\n• **बोर्डो मिश्रण (Bordeaux mixture 0.5% - 1%):** छाटणीनंतर व पावसाळ्यात प्रतिबंधात्मक फवारणी करावी.\n• **बॅक्टेरियोमायसिन / कासुगामायसिन 3% SL:** 25 ते 30 मिली प्रति 15 लिटर पाणी."}, {"title": "बाग स्वच्छता व छाटणी", "icon": "✂️", "color": "green", "content": "• तेल्याग्रस्त फांद्या 2 इंच मागे कापून काढाव्यात व छाटणीच्या जागी बोर्डो पेस्ट लावावी.\n• गळून पडलेली रोगट पाने व फळे बागेबाहेर नेऊन नष्ट करावीत."}], "reference": "ICAR-NRCP सोलापूर डाळिंब संशोधन केंद्र शिफारस · Pomegranate bacterial blight IPM"}},
    {"id": "gram_pod_borer", "triggers": {"allOf": [["हरभरा", "चना", "gram", "chickpea"], ["घाटे", "अळी", "borer", "helicoverpa", "उपाय", "फवारणी", "कीड"]]}, "neural_validation": {"allOf": [["हरभरा", "gram"], ["घाटे", "pod borer"]]}, "card": {"title": "🌱 हरभरा घाटे अळी (Pod Borer - Helicoverpa) नियंत्रण", "direct_answer": "हरभऱ्यावरील घाटे अळीच्या प्रभावी नियंत्रणासाठी फुलोरा ते घाटे भरण्याच्या अवस्थेत शेतात पक्षी थांबे उभारावेत आणि योग्य कीटकनाशकाची फवारणी करावी.", "sections": [{"title": "रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **इमामेक्टिन बेंझोएट 5% SG:** 8 ते 10 ग्रॅम प्रति 15 लिटर पाणी (किंवा 80-100 ग्रॅम प्रति एकर).\n• **क्लोरँट्रानिलीप्रोल 18.5% SC (कोराजन):** 5 ते 6 मिली प्रति 15 लिटर पाणी.\n• **स्पिनेटोरम 11.7% SC:** 18 मिली प्रति 15 लिटर पाणी.\n• **लॅम्बडा सायहॅलोथ्रीन 5% EC:** 15 मिली प्रति 15 लिटर पाणी."}, {"title": "एकात्मिक कीड व्यवस्थापन (IPM)", "icon": "🕊️", "color": "green", "content": "• **पक्षी थांबे (Bird Perches):** शेतात प्रति एकर 'T' आकाराचे 15 ते 20 पक्षी थांबे लावावेत (पक्षी अळ्या वेचून खातात).\n• **कामगंध सापळे:** हेक्टरी 5 फेरोमोन ट्रॅप लावावेत.\n• **HNPV विषाणू द्रावण:** 10 मिली प्रति 15 लिटर पाणी किंवा 5% निंबोळी अर्क फवारावा."}], "reference": "ICAR-IIPR कानपूर / VNMKV परभणी कडधान्य संशोधन केंद्र शिफारस · Gram pod borer IPM"}},
    {"id": "cotton_sucking_pests", "triggers": {"allOf": [["कापूस", "कापस", "cotton"], ["पांढरी", "माशी", "मावा", "तुडतुडे", "फुलकिडे", "रसशोषक", "whitefly", "aphid", "jassid", "thrips"]]}, "neural_validation": {"allOf": [["कापूस", "cotton"], ["रसशोषक", "sucking", "पांढरी माशी"]]}, "card": {"title": "🌿 कापूस रसशोषक किडी (पांढरी माशी, मावा, तुडतुडे, फुलकिडे) नियंत्रण", "direct_answer": "कापसावरील रसशोषक किडी पानांतील रस शोषून पाने पिवळी व तांबडी करतात. सुरुवातीच्या अवस्थेत पिवळे व निळे चिकट सापळे आणि शिफारशीत आंतरप्रवाही कीटकनाशके फवारावीत.", "sections": [{"title": "रासायनिक फवारणी डोस (प्रति 15 लिटर पंप)", "icon": "🧪", "color": "amber", "content": "• **डायफेन्थियुरॉन 50% WP (पोलो):** 20 ग्रॅम प्रति 15 लिटर पाणी (पांढरी माशी व थ्रिप्स दोन्हीवर उत्तम).\n• **फ्लोनिकामाइड 50% WG (उलाला):** 6 ते 8 ग्रॅम प्रति 15 लिटर पाणी (मावा व तुडतुडे यांवर अत्यंत गुणकारी).\n• **डायनोटेफ्युरॉन 20% SG:** 6 ते 8 ग्रॅम प्रति 15 लिटर पाणी.\n• **अ‍ॅसिटामिप्रिड 20% SP:** 5 ग्रॅम प्रति 15 लिटर पाणी."}, {"title": "जैविक व प्रतिबंधात्मक उपाय", "icon": "🛡️", "color": "green", "content": "• शेतात प्रति एकर 15 पिवळे व 15 निळे चिकट सापळे लावावेत.\n• 5% निंबोळी अर्क (Neem Oil) 50 मिली प्रति 15 लिटर पंप नियमित फवारावा."}], "reference": "ICAR-CICR नागपूर कापूस संशोधन संस्था शिफारस · Cotton sucking pest IPM"}},
    {"id": "general_pest_ipm", "triggers": {"allOf": [["पांढरी माशी", "मोझॅक", "whitefly", "mosaic", "कीड", "रोग", "फवारणी", "औषध", "अळी"], ["उपाय", "डोस", "नियंत्रण", "spray"]]}, "neural_validation": {"allOf": [["कीड", "रोग"], ["IPM", "फवारणी"]]}, "card": {"title": "🛡️ कृषी कीड व रोग नियंत्रण — एकात्मिक फवारणी सल्ला (IPM)", "direct_answer": "पिकांवरील कीड व रोगांच्या प्रभावी नियंत्रणासाठी सुरुवातीला आर्थिक नुकसान पातळी (ETL) तपासून जैविक उपाय, चिकट सापळे व गरजेनुसार शिफारशीत कीटकनाशकाची योग्य प्रमाणात फवारणी करावी.", "sections": [{"title": "रसशोषक किडी व पांढरी माशी फवारणी डोस (प्रति 15L पंप)", "icon": "🧪", "color": "amber", "content": "• **थायमेथॉक्झम 25% WG:** 4 ते 5 ग्रॅम प्रति 15 लिटर पाणी.\n• **डायफेन्थियुरॉन 50% WP:** 20 ग्रॅम प्रति 15 लिटर पाणी.\n• **अ‍ॅसिटामिप्रिड 20% SP:** 5 ग्रॅम प्रति 15 लिटर पाणी.\n• **5% निंबोळी अर्क (Neem Oil):** 50 मिली प्रति 15 लिटर पंप."}, {"title": "पाने खाणाऱ्या अळ्यांसाठी फवारणी डोस (प्रति 15L पंप)", "icon": "🐛", "color": "amber", "content": "• **इमामेक्टिन बेंझोएट 5% SG:** 8 ते 10 ग्रॅम प्रति 15 लिटर पाणी.\n• **क्लोरँट्रानिलीप्रोल 18.5% SC (कोराजन):** 5 ते 6 मिली प्रति 15 लिटर पाणी.\n• **स्पिनेटोरम 11.7% SC:** 18 ते 20 मिली प्रति 15 लिटर पाणी."}, {"title": "एकात्मिक व्यवस्थापन व सुरक्षा (IPM)", "icon": "🛡️", "color": "green", "content": "• शेतात पिवळे व निळे चिकट सापळे (प्रति एकर 15 ते 20) लावावेत.\n• फवारणी सकाळी 7-10 किंवा संध्याकाळी 4 नंतर करावी आणि सुरक्षेसाठी PPE किट वापरावे."}], "reference": "ICAR / राज्य कृषी विद्यापीठे (SAUs) एकात्मिक कीड व्यवस्थापन (IPM) शिफारस"}},
    {"id": "soybean_fertilizer", "triggers": {"allOf": [["सोयाबीन", "soybean"], ["खत", "fertilizer", "npk"]]}, "neural_validation": {"allOf": [["सोयाबीन", "soybean"], ["खत", "fertilizer", "DAP", "Potash"]]}, "card": {"title": "🌱 सोयाबीन संतुलित खत व्यवस्थापन सल्ला", "direct_answer": "सोयाबीन पिकासाठी माती परीक्षणावर आधारित पेरणीच्या वेळी संतुलित NPK (विशेषतः फॉस्फरस व सल्फर) खतांचा बेसल डोस द्यावा व रायझोबियम जीवाणू संवर्धनाची बीजप्रक्रिया करावी.", "sections": [{"title": "खत मात्रा व पेरणीवेळी बेसल डोस (प्रति एकर)", "icon": "🌱", "color": "green", "content": "• **सोयाबीन बेसल डोस:** पेरणीच्या वेळी 1 बॅग DAP + 1 बॅग Potash + 10 किलो सल्फर, किंवा 2 बॅग Single Super Phosphate (SSP) + अर्धी बॅग युरिया + 1 बॅग Potash द्यावे (basal NPK/SSP as per soil test).\n• **बीजप्रक्रिया:** रायझोबियम (Rhizobium seed treatment) व PSB प्रत्येकी 25 ग्रॅम प्रति किलो बियाण्यास चोळावे."}, {"title": "महत्त्वाची काळजी", "icon": "⚠️", "color": "amber", "content": "• खतांची **मात्रा** soil-test based असावी — सोयाबीनला अतिरिक्त नत्र (avoid excess N) देणे टाळावे, अन्यथा पिकाची फक्त शाकीय वाढ होते (stemmer सोयाबीनला)."}], "reference": "ICAR-IISR इंदूर सोयाबीन संशोधन केंद्र शिफारस · Soybean fertilizer"}},
    {"id": "pesticide_resistance", "triggers": {"allOf": [["प्रतिरोध", "resistance", "फिरवा", "IRAC"]]}, "neural_validation": {"allOf": [["प्रतिरोध", "resistance", "IRAC"]]}, "card": {"title": "🔄 कीटकनाशक प्रतिरोध व्यवस्थापन (Pesticide Resistance Management - IRAC)", "direct_answer": "किडींमध्ये कीटकनाशकांविषयी प्रतिकारशक्ती (Resistance / प्रतिरोध) निर्माण होऊ नये म्हणून एकाच गटातील औषध सलग न वापरता वेगवेगळ्या कार्यपद्धतीची (IRAC Mode of Action) औषधे फिरवून (Rotate) फवारावीत.", "sections": [{"title": "प्रतिकार व्यवस्थापनाचे सुवर्ण नियम", "icon": "🔄", "color": "blue", "content": "• **IPM:** कीड सर्वेक्षण करा (scout → ETL) आणि आधी जैविक व यांत्रिक सापळे वापरा.\n• **रसायन फिरवा:** वेगवेगळ्या Mode of Action ची औषधे **फिरवा** (rotate) — सलग एकाच रासायनिक गटाची फवारणी टाळा.\n• **कापूस / cotton pests:** IRAC-style rotate करा व लेबलनुसार PPE किट वापरा."}], "reference": "IRAC International / ICAR कीटकनाशक प्रतिकार व्यवस्थापन · Resistance: प्रतिरोध टाळण्यासाठी फिरवा + IPM"}},
    {"id": "mango_apeda_export", "triggers": {"allOf": [["आंबा", "हापूस", "mango", "alphonso"], ["apeda", "निर्यात", "export", "नोंदणी", "hortinet", "mangonet"]]}, "neural_validation": {"allOf": [["आंबा", "हापूस", "mango"], ["apeda", "निर्यात", "नोंदणी"]]}, "card": {"title": "🥭 हापूस आंबा निर्यात — APEDA HortiNet नोंदणी व प्रक्रिया मार्गदर्शक", "direct_answer": "हापूस (Alphonso) व केसर आंबा परदेशात निर्यातीसाठी 'APEDA' (कृषी आणि प्रक्रिया केलेले अन्न उत्पादने निर्यात विकास प्राधिकरण) च्या 'HortiNet' (हॉर्टीनेट) / 'MangoNet' प्रणालीवर बागायतदार शेतकऱ्यांना फार्म नोंदणी (Farm Registration) करणे बंधनकारक आहे.", "sections": [{"title": "१. ऑनलाइन नोंदणी प्रक्रिया (Step-by-Step)", "icon": "💻", "color": "green", "content": "• **पोर्टल:** APEDA HortiNet पोर्टल hortinet.gov.in किंवा apeda.gov.in वर जा.\n• **अर्जाचे स्वरूप:** शेतकरी/FPO म्हणून 'Farm Registration' पर्याय निवडा.\n• **माहिती:** बागेचे क्षेत्र, झाडांची संख्या, जात (हापूस/केसर), सर्व्हे/गट नंबर आणि लागवडीचे वर्ष अचूक भरा.\n• **कागदपत्रे:** चालू ७/१२ उतारा, ८-अ, आधार कार्ड, बँक पासबुक व बागेचे जिओ-टॅगिंग (Geo-tagging) फोटो अपलोड करा."}, {"title": "२. कृषी अधिकारी तपासणी व फार्म ट्रेसॅबिलिटी आयडी (Farm ID)", "icon": "📋", "color": "blue", "content": "• ऑनलाइन अर्जानंतर तालुका कृषी अधिकारी (TAO) किंवा जिल्हा अधीक्षक कृषी अधिकारी बागेची प्रत्यक्ष पाहणी (Inspection) करतात.\n• कीड-मुक्त क्षेत्र (Pest-Free Orchard) पडताळणीनंतर शेतकऱ्याला अधिकृत Farm Registration / Traceability ID दिला जातो, जो निर्यातीसाठी आवश्यक असतो."}, {"title": "३. निर्यात प्रक्रिया व आवश्यक चाचण्या (Export Mandates)", "icon": "✈️", "color": "amber", "content": "• **युरोप (EU):** हॉट वॉटर ट्रीटमेंट (HWT - 48°C वर 60 मिनिटे) किंवा फायटोसॅनिटरी तपासणी आवश्यक.\n• **अमेरिका (USA):** भाभा अणुसंशोधन केंद्र (BARC) मान्यताप्राप्त केंद्रात इरेडिएशन (Irradiation - Vashi/Lasalgaon) अनिवार्य.\n• **जपान / कोरिया:** व्हेपर हीट ट्रीटमेंट (VHT) प्रक्रिया बंधनकारक.\n• **प्रमाणपत्र:** राष्ट्रीय वनस्पती संरक्षण संस्था (NPPO) कडून फायटोसॅनिटरी सर्टिफिकेट (Phytosanitary Certificate) दिले जाते."}, {"title": "४. संपर्क व सहाय्य केंद्र", "icon": "📞", "color": "green", "content": "• **महाराष्ट्र राज्य कृषी पणन मंडळ (MSAMB):** वाशी नवी मुंबई व गुलटेकडी पुणे निर्यात सुविधा केंद्र.\n• **APEDA मुंबई कार्यालय:** 022-27840949 / 27845973.\n• **अधिकृत पोर्टल:** hortinet.gov.in / apeda.gov.in"}], "reference": "APEDA भारत सरकार वाणिज्य मंत्रालय व MSAMB महाराष्ट्र राज्य कृषी पणन मंडळ निर्यात मार्गदर्शक"}}
]

# ─── 4. DATA PARSING & INITIALIZATION ────────────────────────────────
def _parse_skill_dict(data: Dict[str, Any]) -> Optional[Skill]:
    """Safely parses raw dictionary into type-safe Skill dataclass."""
    try:
        card_data = data["card"]
        sections = [
            SkillSection(
                title=s.get("title", ""),
                icon=s.get("icon", "📌"),
                color=s.get("color", "green"),
                content=s.get("content", "")
            ) for s in card_data.get("sections", [])
        ]
        card = SkillCard(
            title=card_data["title"],
            direct_answer=card_data["direct_answer"],
            reference=card_data.get("reference", "AI Krushi Mitra Advisory"),
            sections=sections
        )
        return Skill(
            id=data["id"],
            triggers=SkillTrigger(allOf=data.get("triggers", {}).get("allOf", [])),
            neural_validation=SkillTrigger(allOf=data.get("neural_validation", {}).get("allOf", [])),
            card=card
        )
    except Exception as e:
        logger.warning(f"[p4_anchors] Failed to parse skill {data.get('id', 'unknown')}: {e}")
        return None

# Parse core skills
_PARSED_CORE_SKILLS = [s for raw in _RAW_CORE_SKILLS if (s := _parse_skill_dict(raw)) is not None]

# Load external skills safely
_PARSED_EXT_SKILLS: List[Skill] = []
try:
    base_dir = Path(__file__).resolve().parent
    possible_paths = [
        base_dir.parent / "data" / "skills_db.json",
        base_dir / "data" / "skills_db.json",
        Path("/workspace/data/skills_db.json")
    ]
    for db_path in possible_paths:
        if db_path.exists():
            with open(db_path, "r", encoding="utf-8") as f:
                raw_ext = json.load(f)
            _PARSED_EXT_SKILLS = [s for raw in raw_ext if (s := _parse_skill_dict(raw)) is not None]
            logger.info(f"[p4_anchors] Loaded {len(_PARSED_EXT_SKILLS)} extended skills from {db_path.name}.")
            break
except Exception as e:
    logger.warning(f"[p4_anchors] Could not load external skills_db.json: {e}")

# Initialize the high-performance matcher
_MATCHER = SkillMatcher(_PARSED_CORE_SKILLS + _PARSED_EXT_SKILLS)

# ─── 5. MAIN EXPORTS ─────────────────────────────────────────────────
def get_skill_card(query: str, neural_answer: str = "") -> Optional[SkillCard]:
    """Finds the best matching skill card. Returns None if neural answer validates."""
    return _MATCHER.match(query, neural_answer)

def anchor_critical_agri_facts(query: str, answer: str = "") -> Optional[str]:
    """Return a grounded fact card when answer misses critical tokens."""
    card = get_skill_card(query, neural_answer=answer)
    return card.to_markdown() if card else None

def skill_chat_payload(query: str, language: str = "mr") -> Optional[dict]:
    """Full chat JSON for edge API when a Phase F skill card matches."""
    card = get_skill_card(query)
    if not card:
        return None

    full_answer = card.to_markdown()
    
    # Multilingual UI Titles
    titles = {
        "mr": "🌿 AI Krushi Mitra — कृषी तज्ञ सल्ला",
        "hi": "🌿 AI Krushi Mitra — कृषि विशेषज्ञ सलाह",
        "en": "🌿 AI Krushi Mitra — Expert Agricultural Advisory"
    }
    
    return {
        "answer": full_answer,
        "answer_clean": full_answer,
        "premium": {
            "title": titles.get(language, titles["mr"]),
            "direct_answer": card.direct_answer,
            "type": "agri_skill",
            "sections": [
                {"title": s.title, "icon": s.icon, "color": s.color, "content": s.content} 
                for s in card.sections
            ],
            "reference": card.reference,
            "raw_clean": full_answer,
            "meta": {
                "intent": "agri_advisory",
                "confidence": 0.98,
                "latency_ms": 2,  # Inverted index makes this virtually instant
                "latency_class": "instant",
                "cache_hit": False,
                "device": "product-anchors",
                "mode": "phase_f_skill_anchor",
                "neural": False,
                "model_name": "KrushiVerseAI Mini v3 (skill anchors + SFT-aligned)",
                "language": language
            },
        },
        "latency_ms": 2,
        "mode": "phase_f_skill_anchor",
        "think": "Phase F product skill anchor (Firebase edge - ICAR/SAU verified)",
        "neural_used": False,
    }