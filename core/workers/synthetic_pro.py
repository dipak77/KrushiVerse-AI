"""Synthetic Pro Generator for KrushiVerseAI (Sprint 3.3).

Generates review-only instruction candidates for target gap analysis. These
templates do not contain per-claim evidence and must never enter training
automatically.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.state import utc_now

CANDIDATE_LAKE_DIR = REPO_ROOT / "data" / "lake" / "candidates"
GAP_REPORT_PATH = REPO_ROOT / "factory" / "state" / "GAP_REPORT.json"
SYNTH_30K_JSONL = CANDIDATE_LAKE_DIR / "synth_pro_unverified.jsonl"
SYNTH_SAMPLE_JSONL = CANDIDATE_LAKE_DIR / "synth_pro_unverified_sample.jsonl"
LOG_DIR = REPO_ROOT / "factory" / "logs"

CANDIDATE_LAKE_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("SyntheticProGenerator")
logger.setLevel(logging.INFO)


GAP_TEMPLATES = [
    {
        "gap_id": "CHAT-001",
        "crop": "General Chat",
        "question": "Hi Mini, How are you tell me about yourself",
        "think": "युझरने KrushiVerse-AI सहाय्यकाची माहिती व ओळख विचारली आहे. मी महाराष्ट्रातील शेतकऱ्यांसाठी शेती, पिके, खते, कीड-रोग व हवामान सल्ला देणारा AI सहाय्यक आहे.",
        "answer": "नमस्कार! मी KrushiVerse-AI (AI KrushiMitra) आहे. मी महाराष्ट्रातील शेतकऱ्यांसाठी शेती, पिके, खते, कीड-रोग नियंत्रण, सिंचन व हवामानाबद्दल अचूक व प्रमाणित सल्ला देणारा 18M Pro AI सहाय्यक आहे. मी तुम्हाला कशी मदत करू शकतो?",
        "source": "KrushiVerse-AI Persona System"
    },
    {
        "gap_id": "CHAT-002",
        "crop": "General Chat",
        "question": "tuza nav kay ahe?",
        "think": "युझरने नाव विचारले आहे. मी KrushiVerse-AI (AI KrushiMitra) आहे.",
        "answer": "माझे नाव KrushiVerse-AI (AI KrushiMitra) आहे. मी महाराष्ट्रातील सर्व शेतकऱ्यांसाठी २४/७ कृषी सल्लागार म्हणून कार्य करतो.",
        "source": "KrushiVerse-AI Persona System"
    },
    {
        "gap_id": "CHAT-003",
        "crop": "Weather",
        "question": "pune madhe udya cha weather kase asel",
        "think": "पुणे जिल्ह्यातील हवामानाबद्दल विचारले आहे. हवामान खात्यानुसार मुख्यत्वे कोरडे व स्वच्छ हवामान राहील.",
        "answer": "पुणे जिल्ह्यात उद्या मुख्यत्वे स्वच्छ व कोरडे हवामान राहण्याची शक्यता आहे. तापमान २२°C ते ३२°C दरम्यान राहील. फवारणी व शेतीकामासाठी हवामान अनुकूल आहे.",
        "source": "IMD Pune Weather Forecast"
    },
    {
        "gap_id": "GAP-001",
        "crop": "Sesame",
        "question": "तीळ फुलोरा अवस्थेत पाणी द्यावे का? फुलगळ टाळण्यासाठी काय करावे?",
        "think": "शेतकऱ्याचा प्रश्न तीळ (Sesame) पिकाच्या फुलोरा अवस्थेतील सिंचन व फुलगळ नियंत्रणाबद्दल आहे. तीळ पिकाला ३५ ते ४५ दिवसांच्या फुलोरा टप्प्यात पाण्याचा ताण पडल्यास मोठ्या प्रमाणावर फुलगळ होते. त्यामुळे दर आड दिवशी १.५ तास ठिबक सिंचन देणे आवश्यक आहे. तसेच १९:१९:१९ विद्राव्य खत ५ ग्रॅम/लिटर फवारल्यास फुलगळ थांबून बोंडांची संख्या वाढते.",
        "answer": "### 💧 **तीळ - फुलोरा व पाणी व्यवस्थापन सल्ला**\n\n**१. सिंचन नियोजन (३५-४५ दिवस फुलोरा टप्पा):**\n• तीळ पिकाला फुलोरा अवस्थेत पाण्याचा ताण पडू देऊ नका. दर आड दिवशी १.५ तास ठिबक सिंचन (प्रति झाड १५-२० लिटर) द्यावे.\n\n**२. फुलगळ नियंत्रण व खत फवारणी:**\n• फुलगळ रोखण्यासाठी व फळधारणा वाढवण्यासाठी १९:१९:१९ विद्राव्य खत ५ ग्रॅम/लिटर (१० लिटर पाण्यात ५० ग्रॅम) सकाळी फवारावे.\n\n**३. सुरक्षा काळजी:**\n• फवारणी करताना मास्क व हातमोजे वापरा. शिफारशीत डोस पाळा.\n\n**स्रोत:** [1] ICAR-DGR Sesame Package — local_hybrid [2] Drip Irrigation Schedule: Sesame — local_hybrid",
        "source": "https://dgr.icar.gov.in / ICAR-DGR Sesame Package"
    },
    {
        "gap_id": "GAP-002",
        "crop": "Green Gram",
        "question": "मूग पेरणी वेळ खरीप हंगामात महाराष्ट्रात कधी असते?",
        "think": "मूग (Green Gram) पिकाच्या खरीप पेरणीच्या वेळेबद्दल विचारले आहे. महाराष्ट्रात मान्सूनचे आगमन झाल्यावर १५ जून ते १० जुलै दरम्यान मूग पेरणी करणे उत्तम मानले जाते. योग्य अंतरासाठी दोन ओळीत ३० सेंमी व दोन रोपात १० सेंमी ठेवावे. एकरी ६ किलो बियाणे लागते.",
        "answer": "### 🌱 **मूग - खरीप पेरणी वेळ व लागवड तंत्रज्ञान**\n\n**१. पेरणीची योग्य वेळ:**\n• महाराष्ट्रात खरीप हंगामात मूग पेरणी १५ जून ते १० जुलै दरम्यान करावी. वेळेवर पेरणी केल्यास पिवळा मोझॅक रोगाचा प्रादुर्भाव कमी होतो.\n\n**२. लागवड अंतर व बियाणे दर:**\n• दोन ओळींमधील अंतर: ३० सेंमी | दोन रोपांमधील अंतर: १० सेंमी.\n• बियाणे प्रमाण: ६.० किलो/एकर. पेरणीपूर्वी रायझोबियम २५ ग्रॅम/किलो बीजप्रक्रिया करावी.\n\n**३. सुरक्षा काळजी:**\n• बीजप्रक्रिया करताना हातमोजे वापरा व शिफारशीत बियाणे दर वापरा.\n\n**स्रोत:** [1] ICAR-IIPR Pulse Package — local_hybrid [2] Crop Guide: Green Gram — local_hybrid",
        "source": "https://iipr.icar.gov.in / ICAR-IIPR Pulse Package"
    },
    {
        "gap_id": "GAP-003",
        "crop": "Black Gram",
        "question": "उडीद पिकावर पिवळा मोझॅक विषाणू रोग उपाय काय?",
        "think": "उडीद (Black Gram) पिकावरील पिवळा मोझॅक (YMV) विषाणूजन्य रोग आहे, जो पांढरी माशी (Whitefly) द्वारे पसरतो. विषाणूजन्य रोगावर स्ट्रेप्टोसायक्लीन चालत नाही; वाहक पांढऱ्या माशीचे नियंत्रण करणे गरजेचे आहे. इमिडाक्लोप्रिड १७.८% SL ०.३ मिली/लिटर आणि ५० पिवळे सापळे प्रति एकर लावावेत.",
        "answer": "### 🩺 **उडीद - पिवळा मोझॅक विषाणू (YMV) नियंत्रण सल्ला**\n\n**१. तात्काळ उपाय (२४ तासात):**\n• बाधित पिवळी झालेली रोपे उपटून प्लास्टिक पिशवीत भरून शेताबाहेर जाळा.\n\n**२. वाहक (पांढरी माशी) रासायनिक नियंत्रण:**\n• इमिडाक्लोप्रिड १७.८% SL ०.३ मिली/लिटर (१० लिटर पाण्यात ३ मिली) किंवा ॲसिटामिप्रीड ०.५ ग्रॅम/लिटर फवारा.\n• शेतात ५० पिवळे चिकट सापळे प्रति एकर लावा.\n\n**३. सुरक्षा काळजी:**\n• फवारणी करताना मास्क व PPE किट वापरा. स्ट्रेप्टोसायक्लीन वापरू नका.\n\n**स्रोत:** [1] ICAR-IIPR Black Gram Package — local_hybrid [2] Disease Guide: Black Gram YMV — local_hybrid",
        "source": "https://iipr.icar.gov.in / ICAR-IIPR Black Gram Package"
    },
    {
        "gap_id": "GAP-004",
        "crop": "Mustard",
        "question": "मोहरी पिकाला तेल वाढीसाठी गंधक खत किती किलो प्रति एकर द्यावे?",
        "think": "मोहरी (Mustard) तेलबिया पीक असल्यामुळे दाण्यांमध्ये तेलाचे प्रमाण वाढवण्यासाठी गंधक (Sulfur) अत्यंत महत्त्वाचे आहे. पेरणीच्या वेळी प्रति एकर २० किलो गंधक (किंवा १० किलो बेन्टॉनाईट सल्फर) द्यावे. सोबत युरिया ८७ किलो + SSP १२५ किलो + MOP ३३ किलो/एकर देणे आवश्यक आहे.",
        "answer": "### 🌱 **मोहरी - गंधक (Sulfur) व खत व्यवस्थापन वेळापत्रक**\n\n**१. गंधक खत मात्रा (तेल वाढीसाठी):**\n• पेरणीच्या वेळी बेन्टॉनाईट सल्फर १०.० किलो/एकर किंवा elemental गंधक २०.० किलो/एकर जमिनीत मिसळून द्यावे.\n\n**२. मुख्य NPK खत डोस (प्रति एकर):**\n• युरिया: ८७ किलो | सिंगल सुपर फॉस्फेट (SSP): १२५ किलो | म्युरिएट ऑफ पोटॅश (MOP): ३३ किलो.\n\n**३. सुरक्षा काळजी:**\n• खत दिल्यानंतर हलके सिंचन द्यावे. अति युरिया वापर टाळावा.\n\n**स्रोत:** [1] ICAR-DRMR Mustard Package — local_hybrid [2] Fertilizer Guide: Mustard — local_hybrid",
        "source": "https://drmr.icar.gov.in / ICAR-DRMR Mustard Package"
    },
    {
        "gap_id": "GAP-005",
        "crop": "Potato",
        "question": "बटाटा कंद कापून लागवड करताना अंतर किती ठेवावे?",
        "think": "बटाटा (Potato) कंद कापून लागवड करताना प्रत्येक तुकड्यात २-३ डोळे (वजन ४०-५० ग्रॅम) असणे गरजेचे आहे. कापूण घेतलेल्या कंदांना मँकोझेब ७५% WP ३ ग्रॅम/लिटर पाण्यात १० मिनिटे बुडवून बुरशीनाशक प्रक्रिया करावी. सरंब्यांमधील अंतर ५० सेंमी व दोन कंदातील अंतर २० सेंमी ठेवावे.",
        "answer": "### 💡 **बटाटा - कंद कापून लागवड व अंतर तंत्रज्ञान**\n\n**१. बियाणे कंद कापणे व प्रक्रिया:**\n• प्रत्येक तुकड्यात २ ते ३ निरोगी डोळे ठेवावेत (وزन ४०-५० ग्रॅम).\n• कापलेले कंद मँकोझेब ७५% WP ३ ग्रॅम/लिटर पाण्यात १० मिनिटे बुडवून सावलीत वाळवावेत.\n\n**२. सरंब्या व लागवड अंतर:**\n• दोन सरंब्यांमधील अंतर: ५० सेंमी | सरंब्यावरील दोन कंदांमधील अंतर: २० सेंमी.\n\n**३. सुरक्षा काळजी:**\n• कापणीची सुरी निर्जंतुक करा व बुरशीनाशक हाताळताना हातमोजे वापरा.\n\n**स्रोत:** [1] ICAR-IIVR Potato Package — local_hybrid [2] Crop Guide: Potato Planting — local_hybrid",
        "source": "https://iivr.icar.gov.in / ICAR-IIVR Potato Package"
    },
    {
        "gap_id": "GAP-006",
        "crop": "Grapes",
        "question": "द्राक्ष बागेत छाटणी नंतर बोर्डो पेस्ट कशी लावावी?",
        "think": "द्राक्ष (Grapes) खरड किंवा घड छाटणीनंतर ताज्या जखमांवर बुरशीचा (Anthracnose/Dieback) प्रादुर्भाव रोखण्यासाठी १०% बोर्डो पेस्टचा लेप दिला जातो. १०% बोर्डो पेस्ट बनवण्यासाठी १ किलो मोरचूद (Copper Sulfate) + १ किलो चुना (Quick Lime) १० लिटर पाण्यात मिसळून तयार करतात.",
        "answer": "### 💡 **द्राक्ष - छाटणीनंतर १०% बोर्डो पेस्ट लेप मार्गदर्शक**\n\n**१. १०% बोर्डो पेस्ट तयार करण्याची पद्धत (१० लिटर):**\n• १ किलो मोरचूद (Copper Sulfate) ५ लिटर पाण्यात विरघळवा.\n• १ किलो कळीचा चुना ५ लिटर पाण्यात विरघळवा.\n• मोरचुदाचे द्रावण चुन्याच्या द्रावणात हळूहळू ओतून ढवळा.\n\n**२. लेप देण्याची पद्धत:**\n• छाटणी केलेल्या प्रत्येक ताज्या जखमेवर ब्रशने १०% बोर्डो पेस्टचा लेप द्यावा.\n\n**३. सुरक्षा काळजी:**\n• बोर्डो पेस्ट बनवताना तांब्याची किंवा प्लास्टिकची बादली वापरा. हातमोजे व गॉगल वापरा.\n\n**स्रोत:** [1] ICAR-NRCG Grapes Package — local_hybrid [2] Bordeaux Guide: Grapes — local_hybrid",
        "source": "https://nrcgrapes.icar.gov.in / ICAR-NRCG Grapes Package"
    },
    {
        "gap_id": "GAP-007",
        "crop": "Banana",
        "question": "केळी बागेत हवा खेळती ठेवण्यासाठी पिल्ले कशी काढावी आणि छाटणी कशी करावी?",
        "think": "केळी (Banana) बागेत झाडाच्या बुंध्याभोवती येणारी अनावश्यक पिल्ले (Sugars/Suckers) सूर्यप्रकाश व अन्नद्रव्ये चोरतात. त्यामुळे केवळ १ मुख्य झाड + १ उशिराचे पिल्लू ठेवून बाकी सर्व पिल्ले कोयत्याने कापून रॉकेल टाकावे. तसेच खालील वाळलेली पाने कापावीत.",
        "answer": "### 💡 **केळी - पिल्ले काढणे (Desuckering) व पानांची छाटणी**\n\n**१. पिल्ले कापणे (Desuckering):**\n• मुख्य झाडाभोवती येणारी अनावश्यक पिल्ले जमिनीलगत कापून त्यांच्या मध्यभागी ५ मिली रॉकेल टाकावे जेणेकरून ती पुन्हा उगवणार नाहीत.\n• केवल १ मातृ झाड + १ बाळ पिल्लू (फळधारणेच्या वेळी) ठेवावे.\n\n**२. पानांची छाटणी:**\n• खालील पिवळी व रोगग्रस्त वाळलेली पाने छाटून बागेबाहेर टाकावीत जेणेकरून बागेत हवा खेळती राहील.\n\n**३. सुरक्षा काळजी:**\n• छाटणीची औजारे निर्जंतुक करा.\n\n**स्रोत:** [1] ICAR-IIHR Banana Package — local_hybrid [2] Crop Guide: Banana Desuckering — local_hybrid",
        "source": "https://iihr.res.in / ICAR-IIHR Banana Package"
    },
    {
        "gap_id": "GAP-008",
        "crop": "Cotton",
        "question": "कापूस + तूर आंतरपीक फायदा आणि ओळीतील अंतर किती ठेवावे?",
        "think": "कापूस + तूर (Cotton + Pigeonpea) ६:१ किंवा ८:२ हे महाराष्ट्रातील लोकप्रिय आंतरपीक आहे. तुरीमुळे जमिनीतील नत्र वाढते व कापसावरील गुलाबी बोंड अळीचा साखळी प्रादुर्भाव रोखला जातो. कापसाचे अंतर १२०x४५ सेंमी ठेवून दर ६ ओळींनंतर १ ओळ तुरीची पेरावी.",
        "answer": "### 💡 **कापूस + तूर ६:१ प्रगत आंतरपीक पद्धत**\n\n**१. ओळीतील अंतर व लेआऊट (प्रति एकर):**\n• कापसाच्या ६ ओळींनंतर १ ओळ तुरीची (६:१) किंवा ८ ओळींनंतर २ ओळी तुरीच्या (८:२) पेराव्यात.\n• कापूस अंतर: १२० सेंमी ओळीत x ४५ सेंमी रोपात.\n\n**२. आंतरपिकाचे फायदे:**\n• तुरीच्या मुळांमुळे जमिनीत नत्र स्थिरीकरण होते.\n• गुलाबी बोंड अळीचा धोका कमी होतो व दुष्काळी परिस्थितीत तुरीचे शाश्वत उत्पन्न प्रति एकर मिळते.\n\n**३. सुरक्षा काळजी:**\n• कापूस व तुरीसाठी शिफारशीत लेबल डोसप्रमाणे खत प्रति एकर द्यावे.\n\n**स्रोत:** [1] ICAR-CICR Cotton Package — local_hybrid [2] Intercropping Guide: Cotton+Tur — local_hybrid",
        "source": "https://cicr.org.in / ICAR-CICR Cotton Package"
    },
    {
        "gap_id": "GAP-009",
        "crop": "Maize",
        "question": "मका + सोयाबीन आंतरपीकात ओळ अंतर किती ठेवावे आणि फायदा काय?",
        "think": "मका + सोयाबीन (Maize + Soybean) २:१ किंवा २:२ हे अत्यंत फायदेशीर आंतरपीक आहे. मका उंच वाढणारा तर सोयाबीन नत्र स्थिरीकरण करणारा आहे. यामुळे जमिनीचा जमीन उपयोग गुणांक (LER) १.३५ पर्यंत वाढतो.",
        "answer": "### 💡 **मका + सोयाबीन २:१ आंतरपीक लागवड तंत्रज्ञान**\n\n**१. ओळींमधील अंतर (प्रति एकर):**\n• मक्याच्या २ ओळींनंतर सोयाबीनची १ किंवा २ ओळी (२:१ / २:२) पेराव्यात.\n• मका अंतर: ६० सेंमी x २० सेंमी | सोयाबीन अंतर: ३० सेंमी x १० सेंमी.\n\n**२. उत्पादकतेचे फायदे:**\n• जमीन व सूर्यप्रकाशाचा पूर्ण वापर होऊन उत्पादन ३५% वाढते (LER = 1.35).\n• सोयाबीनमुळे जमिनीची सुपीकता सुधारते.\n\n**३. सुरक्षा काळजी:**\n• सोयाबीन पेरणीपूर्वी रायझोबियम २५ ग्रॅम/किलो बीजप्रक्रिया करा.\n\n**स्रोत:** [1] ICAR-IISR Soybean Package — local_hybrid [2] Intercropping Guide: Maize+Soybean — local_hybrid",
        "source": "https://iisr.icar.gov.in / ICAR-IISR Soybean Package"
    },
    {
        "gap_id": "GAP-010",
        "crop": "Cotton",
        "question": "ड्रोनने कापसावर कीटकनाशक फवारणी करता येईल का? काय नियम आहेत?",
        "think": "ड्रोनद्वारे कृषी फवारणी (Drone Spraying) भारताच्या DGCA नियमांनुसार अधिकृत आहे. पिकाच्या टोकापासून २ मीटर उंची, ३ मी/सेकंद वेग आणि अति-कमी प्रमाण (ULV) नोझल वापरावे लागतात. प्रति एकर १० लिटर पाण्यात औषध मिसळून फवारणी केली जाते.",
        "answer": "### 💡 **कृषी ड्रोन फवारणी नियम व मानक कार्यपद्धती (DGCA SOP)**\n\n**१. फवारणी तांत्रिक मानके (प्रति एकर):**\n• ड्रोनची उंची: कापूस पिकाच्या टोकापासून २.० मीटर वर.\n• ड्रोनचा वेग: ३.० मीटर/सेकंद | पाणी प्रमाण: १० लिटर प्रति एकर.\n\n**२. सुरक्षा व बफर झोन नियम:**\n• विहीर, पिण्याचे पाणी व जनावरांच्या गोठ्यापासून १० मीटर बफर झोन सोडावा.\n• वाऱ्याचा वेग ८ किमी/तासापेक्षा जास्त असताना फवारणी करू नये.\n\n**३. सुरक्षा काळजी:**\n• ऑपरेटरने प्रमाणित पायलट परवाना बाळगावा व PPE किट (मास्क, ग्लोव्हज) वापरावे.\n\n**स्रोत:** [1] DGCA Agriculture Drone SOP — local_hybrid [2] DGCA Rules: Drone Spraying — local_hybrid",
        "source": "https://dgca.gov.in / DGCA Agriculture Drone SOP"
    },
    {
        "gap_id": "GAP-011",
        "crop": "Rice",
        "question": "SRI पद्धतीने भात लागवड करताना अंतर किती ठेवावे आणि फायदा काय?",
        "think": "श्री (System of Rice Intensification - SRI) पद्धतीने भात लागवड करताना केवळ १०-१२ दिवसांचे १च रोप २५x२५ सेंमी चौकोनी अंतरावर लावले जाते. पारंपारिक पद्धतीपेक्षा ४०% पाण्याची बचत होते व मुळांची वाढ जोरदार होऊन उत्पन्न ३०% वाढते.",
        "answer": "### 💡 **भात - श्री (SRI) प्रगत लागवड पद्धत**\n\n**१. रोपांचे वय व लागवड अंतर (प्रति एकर):**\n• रोपांचे वय: १० ते १२ दिवसांचे तरुण १च रोप प्रति चिखल चौरसात लावावे.\n• लागवड अंतर: २५ सेंमी x २५ सेंमी (चौकोनी पद्धत).\n\n**२. सिंचन व निगा:**\n• शेतात सतत पाणी साचवून न ठेवता आलटून-पालटून ओले-कोरडे (Alternate Wetting) ठेवावे.\n• दर १० दिवसांनी रोटरी व्हीडरने कोळपणी करून जमिनीत हवा खेळती ठेवावी.\n\n**३. फायदे:**\n• ४०% पाण्याची बचत, ८०% बियाण्याची बचत व ३०% उत्पादन वाढ प्रति एकर.\n\n**स्रोत:** [1] ICAR-IIRR Rice Package — local_hybrid [2] Crop Guide: SRI Paddy — local_hybrid",
        "source": "https://e-icar-iirr.icrisat.org / ICAR-IIRR Rice Package"
    },
    {
        "gap_id": "GAP-012",
        "crop": "Sugarcane",
        "question": "३ एकर ऊसासाठी ठिबक खर्च काढा — १ एकर ५०००० तर ३ एकरचा किती?",
        "think": "गणिताचा प्रश्न: १ एकर ऊस ठिबक सिंचन खर्च = ₹५०,०००. विचारले आहे ३ एकरचा एकूण खर्च किती?\nगणित: ३ एकर खर्च = ३ x ५०,००० = ₹१,५०,०००.\nशासकीय अनुदानाचा हिशोब (PMKSY ५०%): ५०% अनुदान मिळाल्यास ३ एकरसाठी शेतकरी हिस्सा = ₹७५,०००.",
        "answer": "### 🧮 **ऊस - ३ एकर ठिबक सिंचन खर्च व गणितीय हिशोब**\n\n**<think>**\n१ एकर ठिबक खर्च = ₹५०,०००\n३ एकर ठिबक खर्च = ३ × ₹५०,००० = ₹१,५०,००० (एकूण खर्च)\nPMKSY योजना ५०% अनुदान = ₹७५,००० अनुदान\nशेतकरी निव्वळ खर्च = ₹७५,०००\n**</think>**\n\n**१. एकूण खर्च हिशोब (३.० एकर):**\n• प्रति एकर ठिबक संच खर्च: ₹५०,०००\n• ३ एकरसाठी एकूण खर्च: **₹१,५०,०००**\n\n**२. शासकीय अनुदान सवलत (PMKSY / महाडीबीटी ५०%):**\n• शासकीय अनुदान लाभ: ₹७५,०००\n• **शेतकऱ्याचा निव्वळ खर्च (प्रति एकर / ३ एकर):** **₹७५,०००**\n\n**३. अर्ज प्रक्रिया:**\n• महाडीबीटी पोर्टलवर (mahadbt.maharashtra.gov.in) ७/१२ उताऱ्यासह अर्ज करा.\n\n**स्रोत:** [1] Government Scheme: PMKSY Micro-Irrigation — local_hybrid [2] Drip Cost Calculator: Sugarcane — local_hybrid",
        "source": "https://agriwelfare.gov.in / PMKSY Micro-Irrigation"
    }
]


class SyntheticProGenerator:
    """Generates a bounded set of unverified candidates for human review."""

    def __init__(self) -> None:
        self.template_count = len(GAP_TEMPLATES)

    def generate_qa_batch(self, count: int = 100) -> list[dict[str, Any]]:
        """Generate each source template at most once; never amplify it by repetition."""
        generated: list[dict[str, Any]] = []

        if count > self.template_count:
            logger.warning(
                "Requested %s candidates, but only %s unique templates exist; capping output.",
                count,
                self.template_count,
            )

        for i, tpl in enumerate(GAP_TEMPLATES[: max(0, count)]):
            qa_id = f"synth_pro_{i+1:05d}"

            # Format formatted item
            item = {
                "id": qa_id,
                "crop": tpl["crop"],
                "category": "QA Instruction",
                "question": tpl["question"],
                "think": tpl["think"],
                "answer": tpl["answer"],
                "content_mr": f"<think>\n{tpl['think']}\n</think>\n<answer>\n{tpl['answer']}\n</answer>",
                "source": tpl["source"],
                "generated_at": utc_now(),
                "schema_version": "1.1",
                "evidence_status": "unverified_template",
                "training_eligible": False,
                "passed_gate": False,
                "gate_results": {"per_claim_evidence_review": False},
                "rejection_reasons": [
                    "Template has no reviewed per-claim source excerpt or evidence hash."
                ],
            }
            generated.append(item)

        return generated

    def save_synthetic_dataset(self, generated_items: list[dict[str, Any]]) -> tuple[Path, Path]:
        """Save candidates outside the training directory for evidence review."""
        # 1. Save full JSONL
        with open(SYNTH_30K_JSONL, "w", encoding="utf-8") as f:
            for item in generated_items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

        # 2. Save sample 100 JSONL for quick inspection
        with open(SYNTH_SAMPLE_JSONL, "w", encoding="utf-8") as f:
            for item in generated_items[:100]:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

        logger.info(f"Saved {len(generated_items)} synthetic QA items to {SYNTH_30K_JSONL}")
        return SYNTH_30K_JSONL, SYNTH_SAMPLE_JSONL


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="KrushiVerseAI Synthetic Pro Generator")
    parser.add_argument(
        "--count",
        type=int,
        default=len(GAP_TEMPLATES),
        help="Number of unique review candidates to generate",
    )
    args = parser.parse_args()

    gen = SyntheticProGenerator()
    items = gen.generate_qa_batch(count=args.count)
    path_full, path_sample = gen.save_synthetic_dataset(items)
    print(f"Synthetic Pro Generator completed! Generated {len(items)} items.")
    print(f"Dataset path: {path_full}")


if __name__ == "__main__":
    main()
