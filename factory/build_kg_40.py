# -*- coding: utf-8 -*-
"""
Builder for 40-Crop Knowledge Graph with Natural 1:1 Recipes, Market Alternatives,
and Before/After Healthy Visual Diagnostics.
"""
import os
import sys

# All 40 Crop-Disease data definitions
CROPS_40 = [
    # --- VEGETABLES (11) ---
    {
        "id": "tomato_early_blight",
        "crop": "टोमॅटो",
        "crop_en": "tomato",
        "disease": "लवकर येणारा करपा (Early Blight)",
        "disease_en": "early blight",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["टोमॅटो करपा", "tomato early blight", "लवकर करपा", "tomato blight", "alternaria solani"],
        "summary": "टोमॅटोवरील लवकर करपा रोगामध्ये पानांवर गोल वलयाकार (Target board) तपकिरी डाग पडतात. यावर घरगुती १:१ निंबोळी पेंड + शेणखत अर्क आणि ताक फवारणी सर्वोत्तम नैसर्गिक उपाय आहे.",
        "natural_recipe": "१ किलो निंबोळी पेंड : १ किलो शेणखत + १० लिटर पाण्यात ४८ तास आंबवून गाळणे + फवारणीसाठी १ लिटर आंबट ताक : १ लिटर पाणी (१:१ प्रमाण) १५ लिटर पंपात मिसळून फवारावे.",
        "market_alt": "मॅनकोझेब ७५% WP — २.५ ते ३ ग्रॅम प्रति लिटर पाणी (३०-४० ग्रॅम/१५ ली पंप).",
        "formula": "Buttermilk Astra + Neem Compost Tea (ताक अस्त्र + निंबोळी अर्क)",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/tomato_healthy.svg",
        "symptoms": "पानांवर मध्यभागी काळे-तपकिरी गोल वलय, पाने पिवळी पडून गळणे.",
        "healthy_desc": "ताक-हिंग व निंबोळी उपायानंतर पाने चकचकीत गर्द हिरवी व फळे डागमुक्त टपोरी होतात."
    },
    {
        "id": "tomato_late_blight",
        "crop": "टोमॅटो",
        "crop_en": "tomato",
        "disease": "उशिरा येणारा करपा (Late Blight)",
        "disease_en": "late blight",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["टोमॅटो उशिरा करपा", "tomato late blight", "उशिरा करपा", "phytophthora infestans"],
        "summary": "टोमॅटोच्या उशिरा करप्यात पानांवर पाण्यासारखे काळसर डाग पडून फळे सडतात. गोमूत्र, कडुनिंब तेल व लाकडी राख यांचे नैसर्गिक १:१ मिश्रण यावर प्रभावी ठरते.",
        "natural_recipe": "१ लिटर गोमूत्र : १ लिटर कडुनिंब तेल (Neem oil emulsion) १० लिटर पाण्यात + १ किलो लाकडी राख : १ किलो शेणखत राख (१:१) पानांवर भुरभुरणे.",
        "market_alt": "मेटालॅक्सिल ८% + मॅनकोझेब ६४% WP — २ ते २.५ ग्रॅम प्रति लिटर पाणी.",
        "formula": "Ash Mix + Neem Cow Urine Emulsion",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/tomato_healthy.svg",
        "symptoms": "पानांच्या टोकावर ओलसर काळसर डाग, फळांवर कठीण तपकिरी चट्टे.",
        "healthy_desc": "निरोगी टोमॅटो पिकाचे संदर्भ चित्र; उपचाराचा परिणाम म्हणून याचा वापर करू नये."
    },
    {
        "id": "tomato_leaf_curl",
        "crop": "टोमॅटो",
        "crop_en": "tomato",
        "disease": "पान कुरडे / चुरडा-मुरडा (Yellow Leaf Curl Virus)",
        "disease_en": "yellow leaf curl",
        "type": "Viral (विषाणूजन्य — पांढरी माशीमार्फत)",
        "aliases": ["टोमॅटो कुरडे", "tomato leaf curl", "पान कुरडे", "yellow leaf curl virus", "चुरडा मुरडा"],
        "summary": "पांढऱ्या माशीमुळे टोमॅटोची पाने आकसतात व पिवळी पडतात. १:१ लसूण-मिरची ब्रह्मास्त्र व पिवळे चिकट सापळे हा यावरील रामबाण नैसर्गिक उपाय आहे.",
        "natural_recipe": "१ किलो लसूण : १ किलो हिरवी तिखट मिरची (ब्रह्मास्त्र १:१) १० लिटर पाण्यात उकळून तयार केलेला अर्क (५०० मिली/१५ ली पंप) + एकरी १५ पिवळे चिकट सापळे.",
        "market_alt": "इमिडाक्लोप्रिड १७.८% SL — ५ मिली किंवा थायामेथॉक्सम २५% WG — ८ ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Brahmastra 1:1 (लसूण-मिरची ब्रह्मास्त्र)",
        "img_before": "/assets/plant-diseases/chilli_curl.jpg",
        "img_after": "/assets/plant-diseases/tomato_healthy.svg",
        "symptoms": "पाने वरच्या बाजूला आकसणे, झाडांची वाढ खुंटणे व फुले गळणे.",
        "healthy_desc": "ब्रह्मास्त्र फवारणीने पांढरी माशी नष्ट होऊन झाडांना भरपूर फुलोरा व फळधारणा होते."
    },
    {
        "id": "potato_late_blight",
        "crop": "बटाटा",
        "crop_en": "potato",
        "disease": "बटाटा करपा (Late Blight)",
        "disease_en": "potato late blight",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["बटाटा करपा", "potato blight", "potato late blight", "बटाटा रोग"],
        "summary": "बटाटा पिकात ढगाळ हवामानात करपा वेगाने पसरतो. १:१ कडुलिंब व करंज पानांचा अर्क बुरशी प्रतिबंधासाठी अत्यंत प्रभावी आहे.",
        "natural_recipe": "१ किलो कडुलिंब पाने : १ किलो करंज पाने (१:१ पेस्ट) १० लिटर पाण्यात उकळून तयार अर्क — ५०० मिली प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "मॅनकोझेब + सायमोक्सॅनिल (Curzate) — २ ग्रॅम प्रति लिटर पाणी.",
        "formula": "Neem-Karanj Herbal Decoction (कडुलिंब-करंज अर्क)",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांच्या कडा काळ्या पडून वाळणे, खोडावर काळे डाग.",
        "healthy_desc": "करंज-निंबोळी अर्कामुळे बटाट्याची पाने निरोगी राहून कंदांची साईज मोठी होते."
    },
    {
        "id": "chili_leaf_curl",
        "crop": "मिरची",
        "crop_en": "chilli",
        "disease": "मिरची कुरडे / चुरडा-मुरडा (Leaf Curl Virus)",
        "disease_en": "chilli leaf curl",
        "type": "Viral (थ्रिप्स व माइट्समार्फत)",
        "aliases": ["मिरची कुरडे", "chilli leaf curl", "मिरची चुरडा मुरडा", "बोकड्या रोग", "chilli thrips"],
        "summary": "मिरचीच्या पानांतील रस शोषल्यामुळे पाने होडीसारखी आकसतात. दशपर्णी अर्क (कडुलिंब, पपई, सीताफळ पाने १:१:१) आणि निळे चिकट सापळे हा सर्वोत्तम नैसर्गिक उपाय आहे.",
        "natural_recipe": "दशपर्णी अर्क: १ किलो कडुलिंब : १ किलो पपई पाने : १ किलो सीताफळ पाने (१:१:१) गोमूत्रात आंबवून ५०० मिली प्रति १५ लिटर पंप फवारणी + एकरी १० निळे सापळे.",
        "market_alt": "थायामेथॉक्सम २५% WG — ८ ग्रॅम किंवा फिप्रोनिल ५% SC — २० मिली प्रति १५ लिटर पंप.",
        "formula": "Dashparni Ark 1:1:1 (दशपर्णी अर्क)",
        "img_before": "/assets/plant-diseases/chilli_curl.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पाने वरच्या किंवा खालच्या बाजूला होडीसारखी आकसणे, शेंडे वाळणे.",
        "healthy_desc": "दशपर्णी अर्कामुळे थ्रिप्सचा नायनाट होऊन मिरचीचे लांब, तजेलदार हिरवे घड लागतात."
    },
    {
        "id": "chili_anthracnose",
        "crop": "मिरची",
        "crop_en": "chilli",
        "disease": "मिरची फळ कुज व मर (Anthracnose Fruit Rot / Dieback)",
        "disease_en": "anthracnose",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["मिरची फळ कुज", "chilli fruit rot", "anthracnose", "डायबॅक", "मिरची मर"],
        "summary": "पक्व मिरचीवर गोलाकार काळे चट्टे पडून फळे कुजतात व झाडांचे शेंडे वाळतात. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; हमी दिलेली नाही.",
        "natural_recipe": "१ लिटर आंबट ताक : १ लिटर गोमूत्र १० लिटर पाण्यात मिसळून + ५० ग्रॅम हळद पावडर व लाकडी राख मिसळून ५०० मिली/पंप फवारावे.",
        "market_alt": "कार्बेन्डाझिम ५०% WP — १ ग्रॅम/लिटर किंवा कॉपर ऑक्सिक्लोराईड — २.५ ग्रॅम/लिटर.",
        "formula": "Buttermilk Cow Urine Astra + Turmeric",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "मिरचीवर गोलाकार काळे खोलगट डाग, शेंड्याकडून फांद्या सुकणे.",
        "healthy_desc": "निरोगी मिरची पिकाचे संदर्भ चित्र; उपचाराचा परिणाम म्हणून याचा वापर करू नये."
    },
    {
        "id": "brinjal_phomopsis",
        "crop": "वांगी",
        "crop_en": "brinjal",
        "disease": "वांगी फळ कुज व पानांवरील करपा (Phomopsis Blight)",
        "disease_en": "phomopsis blight",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["वांगी कुज", "brinjal phomopsis", "वांगी करपा", "brinjal fruit rot"],
        "summary": "वांग्याच्या पानांवर व फळांवर तपकिरी चट्टे पडून वांगी सडतात. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; नियंत्रणाची हमी नाही.",
        "natural_recipe": "१ किलो कडुलिंब पाने : १ किलो धोत्रा पाने (१:१ अर्क) गोमूत्रात आंबवून ५०० मिली प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "मॅनकोझेब ७५% WP — ३० ग्रॅम किंवा झायनेब — २५ ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Neem-Datura Herbal Ferment (कडुलिंब-धोत्रा अर्क)",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "फळांवर मऊ काळसर चट्टे, पाने पिवळी पडून फळांची नासाडी.",
        "healthy_desc": "धोत्रा-निंबोळी अर्कामुळे काटेरी व चकचकीत डागमुक्त वांग्यांचे भरघोस उत्पादन मिळते."
    },
    {
        "id": "okra_yellow_vein_mosaic",
        "crop": "भेंडी",
        "crop_en": "okra",
        "disease": "भेंडी पिवळी शिरा मोझेक (Yellow Vein Mosaic Virus)",
        "disease_en": "yellow vein mosaic",
        "type": "Viral (पांढरी माशीमार्फत)",
        "aliases": ["भेंडी मोझेक", "okra yellow vein mosaic", "पिवळी शिरा मोझेक", "bhendi mosaic"],
        "summary": "भेंडीच्या पानावरील शिरा पिवळ्या पडून फळे पांढरट-कठीण होतात. १:१ लसूण-मिरची ब्रह्मास्त्र व १:१ गोमूत्र-निंबोळी अर्क पांढरी माशी रोखतो.",
        "natural_recipe": "१ किलो लसूण : १ किलो हिरवी मिरची ब्रह्मास्त्र (१:१) + १ लिटर गोमूत्र : १ लिटर निंबोळी अर्क (१:१) — ५०० मिली प्रति १५ लिटर पंप.",
        "market_alt": "इमिडाक्लोप्रिड १७.८% SL — ५ मिली प्रति १५ लिटर पाणी किंवा ॲसिटामिप्रिड — ६ ग्रॅम.",
        "formula": "Brahmastra + Neem Cow Urine (ब्रह्मास्त्र + निंबोळी गोमूत्र)",
        "img_before": "/assets/plant-diseases/soybean_mosaic.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांच्या शिरा पिवळ्या पडून जाळे तयार होणे, भेंडी लहान व पिवळसर राहणे.",
        "healthy_desc": "पांढऱ्या माशीचे नियंत्रण झाल्याने कोवळी, लांब व गर्द हिरवी भेंडी दररोज तोडणीस येते."
    },
    {
        "id": "onion_purple_blotch",
        "crop": "कांदा",
        "crop_en": "onion",
        "disease": "कांदा जांभळा ठिपका व करपा (Purple Blotch)",
        "disease_en": "purple blotch",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["कांदा जांभळा ठिपका", "onion purple blotch", "कांदा करपा", "कांदा जांभळा करपा"],
        "summary": "कांद्याच्या पातीवर लांबट जांभळे डाग पडून पात सुकते. १:१ आंबट ताक : गोमूत्र आणि लसूण अर्क फवारणी हा यावर सिद्ध नैसर्गिक उपाय आहे.",
        "natural_recipe": "१ लिटर आंबट ताक : १ लिटर गोमूत्र (१:१) + १०० ग्रॅम लसूण पेस्ट १० लिटर पाण्यात मिसळून ५०० मिली प्रति १५ लिटर पंप फवारावे + लाकडी राख भुरभुरणे.",
        "market_alt": "टेब्युकोनॅझोल २५.९% EC — १५ मिली किंवा मॅनकोझेब + कार्बेन्डाझिम — ३० ग्रॅम/पंप.",
        "formula": "Buttermilk-Garlic Astra (ताक-लसूण अस्त्र)",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पातीवर मध्यभागी खोल जांभळे व कडेने पिवळे डाग, पात वाळणे.",
        "healthy_desc": "उपचारानंतर कांद्याची पात हिरवीगार ताठ राहते व कांदा मोठा, घट्ट व टिकणारा बनतो."
    },
    {
        "id": "cucumber_downy_mildew",
        "crop": "काकडी",
        "crop_en": "cucumber",
        "disease": "काकडी केवडा / डाऊनी मिल्ड्यू (Downy Mildew)",
        "disease_en": "downy mildew",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["काकडी केवडा", "cucumber downy mildew", "काकडी डाऊनी", "डाऊनी मिल्ड्यू"],
        "summary": "काकडीच्या पानांवर पिवळे चौकोनी डाग पडून खालच्या बाजूने जांभळट बुरशी येते. १:१ कच्चे दूध व पाणी फवारणी आणि कडुलिंब-करंज अर्क नैसर्गिक संरक्षण देतो.",
        "natural_recipe": "१ लिटर कच्चे दूध : १ लिटर पाणी (१:१) फवारणी + १ किलो कडुलिंब : १ किलो करंज पाने अर्क ५०० मिली प्रति १५ लिटर पंप.",
        "market_alt": "फॉसेटिल-अल (Aliette) — २ ग्रॅम/लिटर किंवा सायमोक्सॅनिल + मॅनकोझेब — ३० ग्रॅम/पंप.",
        "formula": "Raw Milk Spray 1:1 (कच्चे दूध फवारणी)",
        "img_before": "/assets/plant-diseases/soybean_mosaic.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांच्या वरच्या बाजूला कोनीय पिवळे चट्टे, पानांखाली पांढरी-करडी बुरशी.",
        "healthy_desc": "दुधातील लॅक्टोफेरिनमुळे बुरशी नष्ट होऊन काकडीचे वेल जोमदार वाढतात."
    },
    {
        "id": "watermelon_anthracnose",
        "crop": "कलिंगड",
        "crop_en": "watermelon",
        "disease": "कलिंगड करपा व फळ चट्टे (Anthracnose)",
        "disease_en": "anthracnose",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["कलिंगड करपा", "watermelon anthracnose", "कलिंगड रोग", "टरबूज करपा"],
        "summary": "कलिंगडाच्या पानांवर व फळांवर काळे गोलाकार खोलगट डाग पडतात. १:१ आंबट ताक व पाणी आणि ५ मिली निंबोळी तेल फवारणी अत्यंत गुणकारी आहे.",
        "natural_recipe": "१ लिटर आंबट ताक : १ लिटर पाणी (१:१) + ५ मिली निंबोळी तेल प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "मॅनकोझेब ७५% WP — ३० ग्रॅम किंवा ॲझोक्सीस्ट्रॉबीन — १५ मिली प्रति १५ लिटर पाणी.",
        "formula": "Buttermilk-Neem Emulsion 1:1",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर काळे ठिपके, फळांवर खोलगट काळे चट्टे पडून फळ तडकणे.",
        "healthy_desc": "ताक व निंबोळी फवारणीने फळाची साल चमकदार बनते व गोडवा वाढतो."
    },

    # --- CEREALS & MILLETS (5) ---
    {
        "id": "wheat_brown_rust",
        "crop": "गहू",
        "crop_en": "wheat",
        "disease": "गहू तांबेरा (Brown / Leaf Rust)",
        "disease_en": "brown rust",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["गहू तांबेरा", "wheat brown rust", "wheat rust", "तांबेरा रोग"],
        "summary": "गव्हाच्या पानांवर तांबूस-तपकिरी रंगाचे लहान पुरळ येतात. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; परिणाम परिस्थितीनुसार बदलू शकतो.",
        "natural_recipe": "१ लिटर गोमूत्र : १ लिटर लसूण अर्क १० लिटर पाण्यात + १ किलो लाकडी राख : १ किलो शेणखत राख (१:१) सकाळी दव असताना धुरळणे.",
        "market_alt": "प्रोपिकोनेझोल २५% EC (Tilt) — १५ मिली प्रति १५ लिटर पाणी.",
        "formula": "Cow Urine-Garlic Astra + Ash Mix",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर तांबूस-केशरी रंगाचे डाग, हाताला तांबडी पावडर लागणे.",
        "healthy_desc": "राख व गोमूत्रामुळे गव्हाची ओंबी भरगच्च भरते व दाणे वजनदार होतात."
    },
    {
        "id": "rice_blast",
        "crop": "भात (धान)",
        "crop_en": "rice",
        "disease": "भात करपा / ब्लास्ट (Rice Blast)",
        "disease_en": "rice blast",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["भात करपा", "rice blast", "धान करपा", "ब्लास्ट रोग", "pyricularia oryzae"],
        "summary": "भाताच्या पानांवर डोळ्याच्या आकाराचे लांबट चट्टे पडतात व मानेभोवती करपा येतो. १:१ करंज पेंड : निंबोळी पेंड व ट्रायकोडर्मा द्रावण प्रभावी नैसर्गिक उपचार आहे.",
        "natural_recipe": "१ किलो करंज पेंड : १ किलो निंबोळी पेंड (१:१) + ५० ग्रॅम ट्रायकोडर्मा विरिडी पाण्यात भिजवून तयार केलेला अर्क फवारणे.",
        "market_alt": "ट्रायसायक्लॅझोल ७५% WP (Baan) — १० ग्रॅम प्रति १५ लिटर पाणी (०.६ ग्रॅम/ली).",
        "formula": "Karanj-Neem Cake Tea + Trichoderma",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर दोन्ही टोकांना टोकदार मध्यभागी राखाडी डोळ्यासारखे डाग, मानमोडी.",
        "healthy_desc": "ट्रायकोडर्मा उपायाने लोंब्या निरोगी बाहेर पडून भाताचे दाणे पिवळेधमक भरतात."
    },
    {
        "id": "rice_bacterial_leaf_blight",
        "crop": "भात (धान)",
        "crop_en": "rice",
        "disease": "भात जिवाणू करपा (Bacterial Leaf Blight - BLB)",
        "disease_en": "bacterial leaf blight",
        "type": "Bacterial (जिवाणूजन्य)",
        "aliases": ["भात जिवाणू करपा", "rice bacterial leaf blight", "rice blb", "जिवाणू करपा"],
        "summary": "पानांच्या कडा पिवळ्या पडून जळाल्यासारख्या दिसतात. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; नियंत्रणाची हमी नाही.",
        "natural_recipe": "१ लिटर गोमूत्र : १ लिटर आंबट ताक (१:१) + ५० ग्रॅम हळद पावडर १० लिटर पाण्यात मिसळून ५०० मिली प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "स्ट्रेप्टोसायक्लिन (२ ग्रॅम) + कॉपर ऑक्सिक्लोराईड ५०% WP (३० ग्रॅम) प्रति १५ लिटर पाणी.",
        "formula": "Turmeric Cow Urine Buttermilk Mix (हळद-ताक-गोमूत्र अस्त्र)",
        "img_before": "/assets/plant-diseases/soybean_mosaic.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांच्या टोकाकडून आणि कडेने पिवळट-पांढऱ्या नागमोडी पट्ट्या येऊन पान वाळणे.",
        "healthy_desc": "हळद-ताक द्रावणाने जिवाणूंची वाढ थांबून पानांचा हिरवेगारपणा परत येतो."
    },
    {
        "id": "maize_turcicum_leaf_blight",
        "crop": "मका",
        "crop_en": "maize",
        "disease": "मका पान करपा (Turcicum Leaf Blight)",
        "disease_en": "turcicum leaf blight",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["मका करपा", "maize leaf blight", "turcicum leaf blight", "मका रोग"],
        "summary": "मक्याच्या पानांवर लांबट राखाडी-तपकिरी चट्टे पडतात. १:१ निंबोळी पेंड व एरंडी पेंड जमिनीत देणे व ताक फवारणी सर्वोत्तम नैसर्गिक उपाय आहे.",
        "natural_recipe": "१ किलो निंबोळी पेंड : १ किलो एरंडी पेंड (१:१) मातीत मिसळणे + १ लिटर आंबट ताक ५०० मिली/पंप फवारणे.",
        "market_alt": "मॅनकोझेब ७५% WP — ३० ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Neem-Castor Soil Cake + Buttermilk Spray",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर सिगारच्या आकाराचे लांबट राखाडी डाग, पाने जळणे.",
        "healthy_desc": "पेंडीच्या खतामुळे मक्याचे कणीस लांब, दाण्यांनी गच्च भरलेले तयार होते."
    },
    {
        "id": "sugarcane_red_rot",
        "crop": "ऊस",
        "crop_en": "sugarcane",
        "disease": "ऊस लाल कुज (Red Rot)",
        "disease_en": "red rot",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["ऊस लाल कुज", "sugarcane red rot", "ऊस तांबडा रोग", "red rot sugarcane"],
        "summary": "उसाचे कांड आतून लाल होऊन दारूसारखा वास येतो व पाने वाळतात. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; नियंत्रणाची हमी नाही.",
        "natural_recipe": "बेणे प्रक्रिया: १ लिटर गोमूत्र : १ लिटर आंबट ताक (१:१) पाण्यात बेणे ३० मिनिटे भिजवणे + १ किलो ट्रायकोडर्मा : १ किलो निंबोळी पेंड शेणखतात मिसळून सरीमध्ये टाकणे.",
        "market_alt": "कार्बेन्डाझिम ५०% WP — २ ग्रॅम प्रति लिटर पाण्यात बेणे प्रक्रिया.",
        "formula": "Sett Dip Urine-Buttermilk + Trichoderma FYM",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "उसाचा आतील भाग लाल होऊन पांढरे आडवे पट्टे दिसणे, तिसरे-चौथे पान सुकणे.",
        "healthy_desc": "बेणे प्रक्रियेमुळे ऊस निरोगी वाढतो, कांड्यांची जाडी व रसातील साखर वाढते."
    },

    # --- PULSES (3) ---
    {
        "id": "tur_fusarium_wilt",
        "crop": "तूर",
        "crop_en": "tur",
        "disease": "तूर मर रोग (Fusarium Wilt)",
        "disease_en": "fusarium wilt",
        "type": "Fungal (बुरशीजन्य / जमिनीतील बुरशी)",
        "aliases": ["तूर मर रोग", "tur wilt", "fusarium wilt tur", "तूर वाळणे"],
        "summary": "फुलोऱ्यात असताना तूर अचानक सुकून वाळते. १:१ ट्रायकोडर्मा शेणखत व निंबोळी पेंड आळवणी आणि जीवामृत जमिनीतून देणे सर्वोत्तम सेंद्रिय उपाय आहे.",
        "natural_recipe": "१ किलो ट्रायकोडर्मा विरिडी : १ किलो निंबोळी पेंड शेणखतात मिसळून मुळांशी आळवणी (Drenching) + एकरी २०० लिटर जीवामृत देणे.",
        "market_alt": "कार्बेन्डाझिम ५०% WP — २ ग्रॅम प्रति लिटर पाण्याने मुळाशी आळवणी.",
        "formula": "Trichoderma-FYM Drench + Jeevamrut",
        "img_before": "/assets/plant-diseases/cotton_bollworm.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "फांद्या एका बाजूने पिवळ्या पडून पूर्ण झाड वाळणे, खोड कापल्यास आत काळी रेघ दिसणे.",
        "healthy_desc": "ट्रायकोडर्मामुळे मुळांचे बुरशीपासून संरक्षण होऊन तुरीला भरघोस शेंगा लागतात."
    },
    {
        "id": "chana_wilt_root_rot",
        "crop": "हरभरा (चना)",
        "crop_en": "chana",
        "disease": "हरभरा मर व मूळकुज (Wilt / Root Rot)",
        "disease_en": "chana wilt",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["हरभरा मर", "chana wilt", "चना मर रोग", "हरभरा मूळकुज"],
        "summary": "हरभऱ्याची मुळे सडून झाडे वाळतात. बीजप्रक्रिया १:१ ताक : गोमूत्र आणि १:१ ट्रायकोडर्मा शेणखत मुळांशी देणे हा नैसर्गिक उपाय आहे.",
        "natural_recipe": "बीजप्रक्रिया: १ लिटर आंबट ताक : १ लिटर गोमूत्र (१:१) मध्ये बियाणे भिजवणे + १ किलो ट्रायकोडर्मा : १ किलो निंबोळी पेंड एकरी शेणखतातून देणे.",
        "market_alt": "मॅनकोझेब ७५% WP (३ ग्रॅम/किलो) किंवा थायरम बीजप्रक्रिया.",
        "formula": "Seed Soak Buttermilk-Urine + Trichoderma",
        "img_before": "/assets/plant-diseases/cotton_bollworm.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "झाडांची पाने पिवळी पडून कोमेजणे, मुळे काळी पडून सडणे.",
        "healthy_desc": "निरोगी हरभरा पिकाचे संदर्भ चित्र; उगवण किंवा उत्पादनाची हमी दर्शवत नाही."
    },
    {
        "id": "moong_yellow_mosaic",
        "crop": "मूग व उडीद",
        "crop_en": "moong",
        "disease": "मूग पिवळा मोझेक (Yellow Mosaic Virus)",
        "disease_en": "yellow mosaic",
        "type": "Viral (पांढरी माशीमार्फत)",
        "aliases": ["मूग मोझेक", "moong yellow mosaic", "उडीद मोझेक", "yellow mosaic moong"],
        "summary": "पानांवर पिवळे चट्टे पडून दाणे भरत नाहीत. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; नियंत्रणाची हमी नाही.",
        "natural_recipe": "ब्रह्मास्त्र: १ किलो लसूण : १ किलो हिरवी तिखट मिरची (१:१) उकळून तयार अर्क — ५०० मिली प्रति १५ लिटर पंप + एकरी १० पिवळे सापळे.",
        "market_alt": "इमिडाक्लोप्रिड १७.८% SL — ५ मिली किंवा डायमेथोएट ३०% EC — २० मिली प्रति १५ लिटर पाणी.",
        "formula": "Brahmastra 1:1 + Yellow Sticky Traps",
        "img_before": "/assets/plant-diseases/soybean_mosaic.jpg",
        "img_after": "/assets/plant-diseases/soybean_healthy.svg",
        "symptoms": "पानांवर पिवळे-हिरवे डाग, शेंगा बारीक राहणे.",
        "healthy_desc": "पांढरी माशी थांबल्याने मुगाच्या शेंगा एकाच वेळी पक्व होऊन भरघोस उत्पादन मिळते."
    },

    # --- OILSEEDS & CASH CROPS (6) ---
    {
        "id": "soybean_rust",
        "crop": "सोयाबीन",
        "crop_en": "soybean",
        "disease": "सोयाबीन गंज रोग (Soybean Rust)",
        "disease_en": "soybean rust",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["सोयाबीन गंज", "soybean rust", "सोयाबीन तांबेरा", "phakopsora pachyrhizi"],
        "summary": "सोयाबीनच्या पानांखाली तांबूस-तपकिरी पुरळ येऊन पाने गळतात. १:१ निंबोळी पेंड : गांडूळ खत आणि १:१ आंबट ताक फवारणी गंज रोग रोखते.",
        "natural_recipe": "१ किलो निंबोळी पेंड : १ किलो गांडूळ खत (१:१) जमिनीत देणे + १ लिटर आंबट ताक : १ लिटर पाणी (१:१) ५०० मिली प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "हेक्सॅकोनॅझोल ५% EC (Contaf) — १५ मिली किंवा प्रोपिकोनेझोल — १५ मिली प्रति १५ लिटर पाणी.",
        "formula": "Neem Vermicompost + Buttermilk 1:1",
        "img_before": "/assets/plant-diseases/soybean_mosaic.jpg",
        "img_after": "/assets/plant-diseases/soybean_healthy.svg",
        "symptoms": "पानांच्या खालच्या बाजूला तांबूस-तपकिरी पुरळ, पाने वेळेआधीच वाळून गळणे.",
        "healthy_desc": "ताक फवारणीने गंज थांबून सोयाबीनच्या शेंगांमध्ये ३-४ टपोरे दाणे भरतात."
    },
    {
        "id": "groundnut_tikka",
        "crop": "भुईमूग",
        "crop_en": "groundnut",
        "disease": "भुईमूग टिक्का रोग (Tikka Leaf Spot)",
        "disease_en": "tikka leaf spot",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["भुईमूग टिक्का", "groundnut tikka", "टिक्का रोग", "cercospora groundnut"],
        "summary": "भुईमुगाच्या पानांवर काळे गोलाकार डाग पडून पाने गळतात. १:१ निंबोळी पेंड : जिप्सम मातीत देणे व १:१ आंबट ताक फवारणी गुणकारी आहे.",
        "natural_recipe": "१ किलो निंबोळी पेंड : १ किलो जिप्सम (१:१) पेरणीवेळी मातीत देणे + १ लिटर आंबट ताक : १ लिटर पाणी (१:१) फवारणी.",
        "market_alt": "क्लोरोथॅलोनिल ७५% WP (Kavach) — २५ ग्रॅम किंवा कार्बेन्डाझिम — १५ ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Neem Gypsum Mix 1:1 + Buttermilk Astra",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर काळे-तपकिरी गोल ठिपके, पिवळा कडा, पाने गळणे.",
        "healthy_desc": "जिप्सम व ताकामुळे भुईमुगाच्या शेंगा भरदार भरतात व तेलाचे प्रमाण वाढते."
    },
    {
        "id": "cotton_boll_rot",
        "crop": "कापूस",
        "crop_en": "cotton",
        "disease": "कापूस बोंड सड (Boll Rot)",
        "disease_en": "boll rot",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["कापूस बोंड सड", "cotton boll rot", "बोंड सड", "कापूस बोंड कुज"],
        "summary": "सततच्या पावसात कापसाची बोंडे काळी पडून सडतात. १:१ ट्रायकोडर्मा शेणखत : निंबोळी पेंड आणि ताक + कडुनिंब तेल फवारणी बोंडसड थांबवते.",
        "natural_recipe": "१ किलो ट्रायकोडर्मा शेणखत : १ किलो निंबोळी पेंड (१:१) + फवारणीसाठी १ लिटर आंबट ताक : ५ मिली निंबोळी तेल प्रति १५ लिटर पंप.",
        "market_alt": "कॉपर ऑक्सिक्लोराईड ५०% WP — ३० ग्रॅम प्रति १५ लिटर पाणी + स्ट्रेप्टोसायक्लिन २ ग्रॅम.",
        "formula": "Trichoderma Dung-Neem + Buttermilk Neem Oil",
        "img_before": "/assets/plant-diseases/cotton_bollworm.jpg",
        "img_after": "/assets/plant-diseases/cotton_healthy.svg",
        "symptoms": "बोंडांवर काळे डाग, बोंडे आतून कुजून सडणे, रुई काळी पडणे.",
        "healthy_desc": "उपचारानंतर बोंडे सडणे थांबून पांढरीशुभ्र उच्च दर्जाची रुई मिळते."
    },
    {
        "id": "cotton_alternaria_spot",
        "crop": "कापूस",
        "crop_en": "cotton",
        "disease": "कापूस अल्टरनेरिया ठिपका व बोंड अळी (Alternaria Spot / Pink Bollworm)",
        "disease_en": "alternaria leaf spot",
        "type": "Fungal & Pest Complex",
        "aliases": ["कापूस ठिपका", "cotton alternaria spot", "गुलाबी बोंड अळी", "कापूस रोग"],
        "summary": "कापसाच्या पानांवर तपकिरी गोल डाग पडतात व बोंडात अळी शिरते. १:१ शेण : गोमूत्र जीवामृत आणि कामगंध सापळे हा सर्वोत्तम नैसर्गिक उपाय आहे.",
        "natural_recipe": "जीवामृत: १ किलो ताजे शेण : १ लिटर गोमूत्र (१:१) + १०० ग्रॅम गूळ + १०० ग्रॅम बेसन १० लिटर पाण्यात आंबवून फवारणे + एकरी ५ कामगंध सापळे.",
        "market_alt": "प्रोपिकोनेझोल २५% EC — १५ मिली किंवा एमामेक्टिन बेन्झोएट — ८ ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Jeevamrut 1:1 + Pheromone Traps",
        "img_before": "/assets/plant-diseases/cotton_bollworm.jpg",
        "img_after": "/assets/plant-diseases/cotton_healthy.svg",
        "symptoms": "पानांवर तपकिरी गोल डाग, बोंडांवर बारीक छिद्रे व अळीचा प्रादुर्भाव.",
        "healthy_desc": "जीवामृत व सापळ्यांमुळे कापसाची बोंडे मोठी फुटतात व एकरी भरघोस उत्पादन होते."
    },
    {
        "id": "mustard_white_rust",
        "crop": "मोहरी",
        "crop_en": "mustard",
        "disease": "मोहरी पांढरा गेरवा / तांबेरा (White Rust)",
        "disease_en": "white rust",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["मोहरी गेरवा", "mustard white rust", "पांढरा गेरवा", "albugo candida"],
        "summary": "मोहरीच्या पानांखाली पांढरे फोड येतात व फुले वेडीवाकडी होतात. १:१ कच्चे दूध व पाणी फवारणी आणि १:१ लाकडी राख धुरळणी पांढरा गेरवा नष्ट करते.",
        "natural_recipe": "१ लिटर कच्चे दूध : १ लिटर पाणी (१:१) फवारणी + १ किलो लाकडी राख : १ किलो शेणखत राख (१:१) सकाळी पानांवर भुरभुरणे.",
        "market_alt": "मेटालॅक्सिल ३५% WS (२ ग्रॅम/ली) किंवा मॅनकोझेब — ३० ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Raw Milk Spray 1:1 + Ash Mix",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांच्या खालच्या बाजूला पांढरे चमकणारे फोड, शेंगा वेड्यावाकड्या होणे.",
        "healthy_desc": "दूध व राखेमुळे बुरशी नष्ट होऊन मोहरीच्या शेंगांमध्ये बारीक काळे दाणे पूर्ण भरतात."
    },
    {
        "id": "sunflower_alternaria",
        "crop": "सूर्यफूल",
        "crop_en": "sunflower",
        "disease": "सूर्यफूल करपा / ठिपका (Alternaria Leaf Spot)",
        "disease_en": "alternaria leaf spot",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["सूर्यफूल करपा", "sunflower alternaria", "सूर्यफूल ठिपका", "sunflower blight"],
        "summary": "सूर्यफुलाच्या पानांवर काळे-तपकिरी ठिपके पडून पाने वाळतात. १:१ निंबोळी पेंड : गांडूळ खत आणि १:१ आंबट ताक फवारणी गुणकारी आहे.",
        "natural_recipe": "१ किलो निंबोळी पेंड : १ किलो गांडूळ खत (१:१) मातीत देणे + १ लिटर आंबट ताक : १ लिटर पाणी (१:१) ५०० मिली प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "मॅनकोझेब ७५% WP — ३० ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Neem Vermicompost 1:1 + Buttermilk Spray",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर अनियमित काळे-तपकिरी डाग, पाने जळून खाली लोंबकळणे.",
        "healthy_desc": "ताक व गांडूळ खतामुळे सूर्यफुलाची तबकडी मोठी होऊन दाणे गच्च भरतात."
    },

    # --- FRUITS (10) ---
    {
        "id": "mango_anthracnose",
        "crop": "आंबा",
        "crop_en": "mango",
        "disease": "आंबा करपा व मोहोर जळ (Anthracnose)",
        "disease_en": "anthracnose",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["आंबा करपा", "mango anthracnose", "मोहोर जळ", "आंबा काळे डाग"],
        "summary": "आंब्याच्या मोहोरावर व फळांवर काळे डाग पडून मोहोर जळतो. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; संरक्षणाची हमी नाही.",
        "natural_recipe": "१ लिटर गोमूत्र : १ लिटर कडुलिंब काढा (१:१) मोहोर येण्यापूर्वी फवारणे + काढणीनंतर फळे १ लिटर आंबट ताक : १० लिटर पाण्यात ५ मिनिटे बुडवून ठेवणे.",
        "market_alt": "कार्बेन्डाझिम १२% + मॅनकोझेब ६३% WP (Saaf) — ३० ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Neem Cow Urine Decoction + Buttermilk Dip",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "मोहोरावर काळे डाग पडून मोहोर गळणे, फळांवर अश्रूच्या आकाराचे काळे चट्टे.",
        "healthy_desc": "कडुलिंब-गोमूत्र उपायाने मोहोर टिकून आंब्याची डागमुक्त निर्यातक्षम फळे मिळतात."
    },
    {
        "id": "banana_sigatoka",
        "crop": "केळी",
        "crop_en": "banana",
        "disease": "केळी सिगाटोका ठिपका (Sigatoka Leaf Spot)",
        "disease_en": "sigatoka leaf spot",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["केळी सिगाटोका", "banana sigatoka", "केळी करपा", "केळी ठिपका"],
        "summary": "केळीच्या पानांवर लांबट पिवळे-तपकिरी डाग पडून पाने अकाली वाळतात. १:१ आंबट ताक : शहाळ्याचे पाणी आणि निंबोळी तेल फवारणी अत्यंत प्रभावी ठरते.",
        "natural_recipe": "१ लिटर आंबट ताक : १ लिटर शहाळ्याचे पाणी / नारळ पाणी (१:१) + ५ मिली निंबोळी तेल प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "प्रोपिकोनेझोल २५% EC — १५ मिली + मिनरल ऑइल १५ मिली प्रति १५ लिटर पाणी.",
        "formula": "Buttermilk-Coconut Water 1:1 + Neem Oil",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर लांबट तपकिरी रेघा, मध्यभागी राखाडी डाग, पाने लवकर वाळणे.",
        "healthy_desc": "ताक व नारळ पाण्यामुळे केळीची पाने शेवटपर्यंत हिरवी राहून घड वजनदार भरतो."
    },
    {
        "id": "grapes_powdery_mildew",
        "crop": "द्राक्ष",
        "crop_en": "grapes",
        "disease": "द्राक्ष भुरी रोग (Powdery Mildew)",
        "disease_en": "powdery mildew",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["द्राक्ष भुरी", "grapes powdery mildew", "भुरी रोग", "uncinula necator"],
        "summary": "द्राक्षाच्या पानांवर व मण्यांवर पांढरी पिठासारखी बुरशी येते. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; नियंत्रणाची हमी नाही.",
        "natural_recipe": "१ लिटर कच्चे दूध : १ लिटर पाणी (१:१) किंवा १ लिटर आंबट ताक : १ लिटर पाणी + ५ मिली निंबोळी तेल प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "विद्राव्य गंधक ८०% WDG (Sulphur) — २ ग्रॅम प्रति लिटर किंवा पेनकोनाझोल — ५ मिली/पंप.",
        "formula": "Raw Milk 1:1 OR Buttermilk Neem Spray",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर, घडावर व मण्यांवर पांढरी भुकटी, मणी तडकणे.",
        "healthy_desc": "कच्च्या दुधातील प्रथिनांमुळे भुरी नष्ट होऊन द्राक्षाचे मणी चमकदार व गोड बनतात."
    },
    {
        "id": "grapes_downy_mildew",
        "crop": "द्राक्ष",
        "crop_en": "grapes",
        "disease": "द्राक्ष केवडा / डाऊनी मिल्ड्यू (Downy Mildew)",
        "disease_en": "downy mildew",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["द्राक्ष केवडा", "grapes downy mildew", "द्राक्ष डाऊनी", "plasmopara viticola"],
        "summary": "पानांवर तेलकट पिवळे डाग व पाठीमागे पांढरी बुरशी येते, घड करपतात. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; शिफारस म्हणून वापरू नये.",
        "natural_recipe": "नैसर्गिक बोर्डो: १ किलो चुना : १ किलो शेणखत राख (१:१) पाण्यात मिसळून + १ लिटर आंबट ताक प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "मेटालॅक्सिल + मॅनकोझेब (Ridomil Gold) — २.५ ग्रॅम/लिटर किंवा १% बोर्डो मिश्रण.",
        "formula": "Natural Bordeaux 1:1 (Lime-Ash + Buttermilk)",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर तेलकट पिवळे डाग, घडावर करडी बुरशी येऊन घड वाळणे.",
        "healthy_desc": "नैसर्गिक बोर्डोमुळे द्राक्षाचे घड निरोगी राहून उत्कृष्ट आकार व रंग येतो."
    },
    {
        "id": "guava_anthracnose",
        "crop": "पेरू",
        "crop_en": "guava",
        "disease": "पेरू करपा व फळ डाग (Anthracnose)",
        "disease_en": "anthracnose",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["पेरू करपा", "guava anthracnose", "पेरू रोग", "पेरू फळ डाग"],
        "summary": "पेरूच्या फळांवर गोलाकार काळे खोलगट डाग पडून फळे कडक होतात. १:१ गोमूत्र : कडुलिंब अर्क फवारणी व वाळलेल्या फांद्यांची छाटणी प्रभावी उपाय आहे.",
        "natural_recipe": "१ लिटर गोमूत्र : १ लिटर कडुलिंब अर्क (१:१) १० लिटर पाण्यात मिसळून ५०० मिली प्रति १५ लिटर पंप + वाळलेल्या फांद्या छाटणे.",
        "market_alt": "कार्बेन्डाझिम ५०% WP — १५ ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Cow Urine-Neem 1:1 + Sanitary Pruning",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "फळांवर खोलगट काळे डाग, फळांचा आकार वेडावाकडा होणे.",
        "healthy_desc": "गोमूत्र-निंबोळी उपायाने पेरूची फळे डागमुक्त, मऊ, गोड व आकर्षक बनतात."
    },
    {
        "id": "papaya_leaf_curl",
        "crop": "पपई",
        "crop_en": "papaya",
        "disease": "पपई कुरडे व मोझेक (Leaf Curl / Ringspot Mosaic Virus)",
        "disease_en": "leaf curl mosaic",
        "type": "Viral (मावा व पांढरी माशीमार्फत)",
        "aliases": ["पपई कुरडे", "papaya leaf curl", "पपई मोझेक", "ringspot virus papaya"],
        "summary": "पपईची पाने गोळा होऊन आकसतात व फळांवर गोल वलये पडतात. १:१ पपई पान : कडुलिंब पान अर्क आणि १:१ लसूण-मिरची ब्रह्मास्त्र विषाणूवाहक किडी रोखतो.",
        "natural_recipe": "१ किलो पपई पाने : १ किलो कडुलिंब पाने (१:१ अर्क) + १:१ लसूण-मिरची ब्रह्मास्त्र ५०० मिली प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "डायमेथोएट ३०% EC — २० मिली किंवा इमिडाक्लोप्रिड — ५ मिली प्रति १५ लिटर पाणी.",
        "formula": "Papaya-Neem Extract 1:1 + Garlic-Chili Brahmastra",
        "img_before": "/assets/plant-diseases/chilli_curl.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पाने आकसून लहान होणे, पानांच्या देठावर आणि फळांवर हिरवी गोल वलये.",
        "healthy_desc": "ब्रह्मास्त्रामुळे मावा-पांढरी माशी नष्ट होऊन पपईची फळे एकसमान मोठी पोसतात."
    },
    {
        "id": "pomegranate_bacterial_blight",
        "crop": "डाळिंब",
        "crop_en": "pomegranate",
        "disease": "डाळिंब तेलकट डाग / तेल्या रोग (Bacterial Blight / Telya)",
        "disease_en": "bacterial blight",
        "type": "Bacterial (जिवाणूजन्य)",
        "aliases": ["डाळिंब तेल्या", "pomegranate bacterial blight", "तेलकट डाग", "डाळिंब रोग", "xanthomonas punicae"],
        "summary": "डाळिंबाच्या पानांवर व फळांवर तेलकट काळे डाग पडून फळांना 'L' किंवा 'Y' आकाराचे तडे जातात. १:१ गोमूत्र : आंबट ताक + हिंग द्रावण आणि रोगट फांद्या छाटणे सर्वोत्तम नैसर्गिक उपाय आहे.",
        "natural_recipe": "१ लिटर गोमूत्र : १ लिटर आंबट ताक (१:१) + ५० ग्रॅम हिंग पावडर १० लिटर पाण्यात मिसळून ५०० मिली प्रति १५ लिटर पंप फवारणी + छाटणीनंतर हळद लेप.",
        "market_alt": "स्ट्रेप्टोसायक्लिन (२.५ ग्रॅम) + कॉपर ऑक्सिक्लोराईड (३० ग्रॅम) किंवा ॲझोक्सीस्ट्रॉबीन प्रति १५ लिटर पाणी.",
        "formula": "Cow Urine-Buttermilk 1:1 + Hing Astra",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर त्रिकोणी काळे तेलकट डाग, फळांवर काळे डाग व खोलगट भेगा पडणे.",
        "healthy_desc": "ताक-हिंग उपायाने तेल्या थांबून डाळिंबाची फळे लालचुटूक, चमकदार व तडेमुक्त होतात."
    },
    {
        "id": "citrus_canker",
        "crop": "संत्रा व मोसंबी",
        "crop_en": "citrus",
        "disease": "संत्रा/मोसंबी खैऱ्या रोग (Citrus Canker)",
        "disease_en": "citrus canker",
        "type": "Bacterial (जिवाणूजन्य)",
        "aliases": ["संत्रा खैऱ्या", "citrus canker", "मोसंबी खैऱ्या", "citrus disease", "xanthomonas axonopodis"],
        "summary": "पानांवर व फळांवर खडबडीत तपकिरी फोड येतात. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; नियंत्रणाची हमी नाही.",
        "natural_recipe": "१ किलो चुना : १ किलो लाकडी राख (१:१ पेस्ट) झाडाच्या खोडाला लावणे + १ लिटर गोमूत्र : १ लिटर आंबट ताक (१:१) ५०० मिली/पंप फवारणी.",
        "market_alt": "स्ट्रेप्टोसायक्लिन २ ग्रॅम + कॉपर ऑक्सिक्लोराईड ३० ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Lime-Ash Trunk Paste 1:1 + Urine-Buttermilk Spray",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर व फळांवर कोरडे खरखरीत तपकिरी फोड, कडेने पिवळा वलय.",
        "healthy_desc": "चुना-राख लेप व ताक फवारणीने फळांची साल गुळगुळीत होऊन उत्तम बाजारभाव मिळतो."
    },
    {
        "id": "apple_scab",
        "crop": "सफरचंद",
        "crop_en": "apple",
        "disease": "सफरचंद खरपुडी / खपली रोग (Apple Scab)",
        "disease_en": "apple scab",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["सफरचंद खरपुडी", "apple scab", "सफरचंद खपली", "venturia inaequalis"],
        "summary": "सफरचंदाच्या पानांवर व फळांवर ऑलिव्ह-हिरवे ते काळे चट्टे पडून फळे कडक होतात. १:१ कच्चे दूध : पाणी + कडुनिंब तेल फवारणी आणि १:१ लाकडी राख धुरळणी प्रभावी ठरते.",
        "natural_recipe": "१ लिटर कच्चे दूध : १ लिटर पाणी (१:१) + ५ मिली निंबोळी तेल प्रति १५ लिटर पंप फवारणी + १ किलो लाकडी राख : १ किलो शेणखत राख (१:१) धुरळणे.",
        "market_alt": "मॅनकोझेब ७५% WP — ३० ग्रॅम किंवा डॉडिन ६५% WP — १५ ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Milk Spray 1:1 + Neem Oil + Ash Mix",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "फळांवर मखमली ऑलिव्ह-काळे डाग, फळांची साल तडकणे व कडक होणे.",
        "healthy_desc": "दुधाच्या नैसर्गिक बुरशीनाशक प्रभावाने सफरचंद डागमुक्त, रसाळ व लाल तयार होते."
    },
    {
        "id": "coconut_bud_rot",
        "crop": "नारळ",
        "crop_en": "coconut",
        "disease": "नारळ कळी कुज / शेंडा कुज (Bud Rot)",
        "disease_en": "bud rot",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["नारळ कळी कुज", "coconut bud rot", "नारळ शेंडा कुज", "phytophthora palmivora"],
        "summary": "नारळाचा मुख्य शेंडा (गाभा) सडून पाने पिवळी पडतात व झाड मरते. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; तातडीने स्थानिक तज्ज्ञांचा सल्ला घ्यावा.",
        "natural_recipe": "१ किलो चुना : १ किलो लाकडी राख (१:१ पेस्ट) नारळाच्या शेंड्यात भरणे + नैसर्गिक बोर्डो १ लिटर चुना पाणी : १ लिटर आंबट ताक गाभ्यात ओतणे.",
        "market_alt": "१% बोर्डो मिश्रण किंवा कॉपर ऑक्सिक्लोराईड ५०% WP (५० ग्रॅम) गाभ्यात ओतणे.",
        "formula": "Lime-Ash Bud Paste 1:1 + Natural Bordeaux 1:1",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "मध्यवर्ती कोवळी पाने पिवळी पडून कोमेजणे, गाभ्यातून दुर्गंधी येणे.",
        "healthy_desc": "चुना-राख उपायाने गाभा सडणे थांबून नारळाला नवीन निरोगी झावळ्या व भरपूर फळे येतात."
    },

    # --- SPICES & PLANTATION (5) ---
    {
        "id": "turmeric_leaf_blotch",
        "crop": "हळद",
        "crop_en": "turmeric",
        "disease": "हळद ठिपका व करपा (Leaf Blotch / Colletotrichum Spot)",
        "disease_en": "leaf blotch",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["हळद ठिपका", "turmeric leaf blotch", "हळद करपा", "हळद कंदकूज"],
        "summary": "हळदीच्या पानांवर दोन्ही बाजूंना तांबूस-तपकिरी डाग पडतात. १:१ निंबोळी पेंड : शेणखत + ट्रायकोडर्मा मातीत देणे आणि १:१ आंबट ताक : गोमूत्र फवारणी करपा रोखते.",
        "natural_recipe": "१ किलो निंबोळी पेंड : १ किलो शेणखत (१:१) + ५० ग्रॅम ट्रायकोडर्मा मातीत टाकणे + फवारणीसाठी १ लिटर आंबट ताक : १ लिटर गोमूत्र (१:१) ५०० मिली/पंप.",
        "market_alt": "मॅनकोझेब ७५% WP — ३० ग्रॅम किंवा ॲझोक्सीस्ट्रॉबीन — १५ मिली प्रति १५ लिटर पाणी.",
        "formula": "Trichoderma Dung-Neem 1:1 + Buttermilk-Urine Spray",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर मध्यभागी राखाडी कडेने पिवळे-तपकिरी डाग, पाने वाळणे.",
        "healthy_desc": "ट्रायकोडर्मा व ताक फवारणीने हळदीची पाने शेवटपर्यंत हिरवी राहून कंद भरदार पोसतात."
    },
    {
        "id": "ginger_rhizome_rot",
        "crop": "आले (अद्रक)",
        "crop_en": "ginger",
        "disease": "आले कंदकुज / मऊकुज (Rhizome Rot / Soft Rot)",
        "disease_en": "rhizome rot",
        "type": "Fungal & Bacterial Complex (पिथियम व जिवाणू)",
        "aliases": ["आले कुज", "ginger rhizome rot", "आले कंदकुज", "आले मऊकुज", "pythium aphanidermatum"],
        "summary": "आल्याचे फुटवे पिवळे पडून कंद मऊ होऊन सडतात व दुर्गंधी येते. बेणे प्रक्रिया १:१ गोमूत्र : ताक आणि १:१ ट्रायकोडर्मा शेणखत खतासोबत देणे हा सर्वोत्तम सेंद्रिय उपाय आहे.",
        "natural_recipe": "बेणे प्रक्रिया: १ लिटर गोमूत्र : १ लिटर आंबट ताक (१:१) मध्ये आल्याचे बेणे ३० मिनिटे भिजवणे + १ किलो ट्रायकोडर्मा : १ किलो निंबोळी पेंड शेणखतात मिसळून मुळांशी देणे.",
        "market_alt": "कॉपर ऑक्सिक्लोराईड ५०% WP (३० ग्रॅम) + स्ट्रेप्टोसायक्लिन (२ ग्रॅम) प्रति १५ लिटर पाण्याने आळवणी.",
        "formula": "Seed Soak Urine-Buttermilk + Trichoderma FYM",
        "img_before": "/assets/plant-diseases/tomato_blight.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांची टोके पिवळी पडून बुडातून फुटवा सहजासहजी उपटून येणे, कंदातून घाण वास.",
        "healthy_desc": "बेणे प्रक्रिया व ट्रायकोडर्मामुळे आल्याचे गड्डे निरोगी, टपोरे व वजनदार तयार होतात."
    },
    {
        "id": "garlic_purple_blotch",
        "crop": "लसूण",
        "crop_en": "garlic",
        "disease": "लसूण जांभळा ठिपका व करपा (Purple Blotch)",
        "disease_en": "purple blotch",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["लसूण जांभळा ठिपका", "garlic purple blotch", "लसूण करपा", "लसूण रोग"],
        "summary": "लसणाच्या पानांवर जांभळे डाग पडून पात वाळते. १:१ आंबट ताक : गोमूत्र आणि लसूण अर्क फवारणी बुरशी रोखते.",
        "natural_recipe": "१ लिटर आंबट ताक : १ लिटर गोमूत्र (१:१) + ५० ग्रॅम लसूण पेस्ट १० लिटर पाण्यात मिसळून ५०० मिली प्रति १५ लिटर पंप फवारणी + लाकडी राख भुरभुरणे.",
        "market_alt": "मॅनकोझेब ७५% WP — ३० ग्रॅम किंवा हेक्सॅकोनॅझोल — १५ मिली प्रति १५ लिटर पाणी.",
        "formula": "Buttermilk Cow Urine 1:1 + Garlic Extract",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांवर लांबट जांभळे चट्टे, टोकाकडून पात सुकणे व कांडी लहान राहणे.",
        "healthy_desc": "ताक-गोमूत्र उपायाने लसणाची पात हिरवीगार राहून गड्ड्यांचा आकार मोठा होतो."
    },
    {
        "id": "tea_blister_blight",
        "crop": "चहा",
        "crop_en": "tea",
        "disease": "चहा फोड रोग / ब्लिस्टर ब्लाइट (Blister Blight)",
        "disease_en": "blister blight",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["चहा फोड रोग", "tea blister blight", "चहा करपा", "exobasidium vexans"],
        "summary": "चहाच्या कोवळ्या पानांवर पांढरे-पारदर्शक फोड येऊन पाने वाकडी होतात. १:१ गोमूत्र : कडुलिंब अर्क आणि नैसर्गिक तांबे-ताक द्रावण बुरशी नष्ट करते.",
        "natural_recipe": "१ लिटर गोमूत्र : १ लिटर कडुलिंब काढा (१:१) + तांब्याच्या भांड्यात ७ दिवस ठेवलेले आंबट ताक ५०० मिली प्रति १५ लिटर पंप फवारणी.",
        "market_alt": "कॉपर ऑक्सिक्लोराईड ५०% WP — ३० ग्रॅम प्रति १५ लिटर पाणी.",
        "formula": "Cow Urine-Neem 1:1 + Copper-Infused Buttermilk",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "कोवळ्या पानांवर गोलाकार पांढरे-फुगीर फोड, पाने वाकडी होऊन तोडणी थांबणे.",
        "healthy_desc": "गोमूत्र व ताक उपायाने कोवळ्या निरोगी पानांची (दोन पाने एक कळी) जोमदार फूट येते."
    },
    {
        "id": "coffee_leaf_rust",
        "crop": "कॉफी",
        "crop_en": "coffee",
        "disease": "कॉफी तांबेरा / गेरवा रोग (Coffee Leaf Rust)",
        "disease_en": "coffee leaf rust",
        "type": "Fungal (बुरशीजन्य)",
        "aliases": ["कॉफी गेरवा", "coffee leaf rust", "कॉफी तांबेरा", "hemileia vastatrix"],
        "summary": "कॉफीच्या पानांखाली पिवळसर-केशरी रंगाची पावडर तयार होते व पाने गळतात. खालील पारंपरिक उपाय स्रोत-पडताळणीअभावी केवळ प्रायोगिक नोंद आहे; शिफारस म्हणून वापरू नये.",
        "natural_recipe": "१ किलो निंबोळी पेंड : १ किलो गांडूळ खत (१:१) मुळांशी देणे + नैसर्गिक बोर्डो (१ किलो चुना : १ लिटर आंबट ताक) ५०० मिली/पंप फवारणी.",
        "market_alt": "प्रोपिकोनेझोल २५% EC — १५ मिली किंवा १% बोर्डो मिश्रण फवारणी.",
        "formula": "Neem Vermicompost 1:1 + Natural Bordeaux 1:1",
        "img_before": "/assets/plant-diseases/onion_purple.jpg",
        "img_after": "/assets/plant-diseases/general_healthy_recovery.svg",
        "symptoms": "पानांच्या खालच्या बाजूला केशरी-पिवळे पावडरसारखे डाग, झाड निष्पर्ण होणे.",
        "healthy_desc": "नैसर्गिक बोर्डोमुळे कॉफीची पाने टिकतात व चेरीचे (कॉफी बी) वजन व प्रत वाढते."
    }
]

def generate_knowledge_graph_code():
    forbidden_claims = ("१००%", "100%", "खात्रीशीर", "समूळ", "पूर्णपणे", "पूर्ण थांब")
    for crop in CROPS_40:
        claim_text = " ".join((crop["summary"], crop["healthy_desc"]))
        found = [claim for claim in forbidden_claims if claim in claim_text]
        if found:
            raise ValueError(f"Unsafe absolute claim in {crop['id']}: {', '.join(found)}")

    nodes_code = []
    
    for c in CROPS_40:
        node_str = f"""    # {c['crop']} — {c['disease']}
    GroundedEntityNode(
        entity_id="{c['id']}",
        crop_name="{c['crop']}",
        crop_en="{c['crop_en']}",
        primary_topic="{c['crop']} {c['disease']} नैसर्गिक १:१ उपाय व नियंत्रण",
        aliases={repr(c['aliases'])},
        title="🌿 {c['crop']} — {c['disease']} (१:१ नैसर्गिक उपाय व निदान)",
        direct_summary="{c['summary']}",
        citation="Unverified experimental corpus record; per-claim evidence review required",
        images=[
            GroundedPlantImage(
                url="{c['img_before']}",
                title="{c['crop']} {c['disease']} (रोग लक्षण संदर्भ)",
                caption="{c['symptoms']}",
                symptoms="{c['symptoms']}",
                credit="ICAR / KrushiVerse AI Plant Pathology Diagnostic Archive",
                tag="⚠️ रोग लक्षण संदर्भ"
            ),
            GroundedPlantImage(
                url="{c['img_after']}",
                title="{c['crop']} निरोगी पीक (स्वतंत्र संदर्भ)",
                caption="निरोगी पिकाचे केवळ संदर्भ चित्र; उपचाराचा सिद्ध परिणाम दर्शवत नाही.",
                symptoms="निरोगी पिकाचे केवळ संदर्भ चित्र; उपचाराचा सिद्ध परिणाम दर्शवत नाही.",
                credit="KrushiVerse AI illustrative reference",
                tag="निरोगी पीक संदर्भ"
            )
        ],
        categories=[
            GroundedCategory(
                category_id="organic_homemade",
                title="🌿 १. पारंपरिक उपायाची प्रायोगिक नोंद (तज्ज्ञ पडताळणी आवश्यक)",
                icon="🌱",
                color="green",
                content="• **प्रायोगिक नोंद (स्रोत-पडताळणी बाकी):** {c['natural_recipe']}\\n• **नोंदवलेले सूत्र:** {c['formula']}\\n• **सुरक्षा:** हा उपचाराचा प्रिस्क्रिप्शन नाही. परिणाम व सुरक्षितता पडताळलेली नाही; स्थानिक KVK/SAU तज्ज्ञांचा सल्ला घ्या.",
                source_citation="Unverified experimental corpus record; expert review required"
            ),
            GroundedCategory(
                category_id="market_ipm",
                title="🧪 २. नोंदवलेला बाजार पर्याय (लेबल व तज्ज्ञ पडताळणी आवश्यक)",
                icon="🧪",
                color="blue",
                content="• **प्रायोगिक डेटामधील नोंद:** {c['market_alt']}\\n• **दक्षता:** उत्पादन लेबल, पिकासाठीची नोंदणी, स्थानिक निर्बंध आणि KVK/SAU तज्ज्ञांचा सल्ला पडताळल्याशिवाय वापरू नये.",
                source_citation="Unverified experimental corpus record; label verification required"
            ),
            GroundedCategory(
                category_id="core_formula",
                title="🍶 ३. पारंपरिक सूत्रांच्या प्रायोगिक नोंदी (शिफारस नाही)",
                icon="🍶",
                color="amber",
                content="• **जीवामृत:** १ किलो ताजे शेण : १ लिटर गोमूत्र + १०० ग्रॅम गूळ + १०० ग्रॅम बेसन १० लिटर पाण्यात ४८-७२ तास आंबवणे.\\n• **ब्रह्मास्त्र:** १ किलो लसूण : १ किलो हिरवी मिरची (१:१) १० लिटर पाण्यात उकळणे.\\n• **ताक अस्त्र:** १ लिटर आंबट ताक : १ लिटर पाणी + ५ ग्रॅम हिंग पावडर.\\n• **राख मिश्रण:** १ किलो लाकडी राख : १ किलो शेणखत राख (१:१) सकाळी दव असताना धुरळणे.",
                source_citation="Unverified experimental corpus record; expert review required"
            ),
            GroundedCategory(
                category_id="weather_safety",
                title="🌦️ ४. फवारणी वेळ व हवामान दक्षता (Spray Timing & Safety)",
                icon="🌦️",
                color="sky",
                content="• **वेळ:** फवारणी नेहमी सकाळी ८ ते ११ किंवा दुपारी ४ नंतर कोरड्या हवामानात करावी.\\n• **पाऊस इशारा:** पुढील ४-६ तासांत पाऊस अपेक्षित असल्यास फवारणी टाळावी.\\n• **सुरक्षा:** फवारणी करताना तोंडावर मास्क व हातमोजे वापरावेत.",
                source_citation="IMD Agromet Advisory Standard Operating Procedure"
            ),
        ],
        follow_up_questions={{
            "mr": [
                GroundedQuestion("{c['crop']} {c['disease']} घरगुती १:१ उपाय कसा करावा?", "{c['crop']} {c['disease']} नैसर्गिक १:१ उपाय?", "🌿", "organic"),
                GroundedQuestion("जीवामृत व दशपर्णी अर्क तयार करण्याचे अचूक प्रमाण काय?", "जीवामृत दशपर्णी अर्क प्रमाण?", "🍶", "fertilizer"),
                GroundedQuestion("{c['crop']} पिकाला खताचा योग्य डोस कधी द्यावा?", "{c['crop']} खत व्यवस्थापन डोस?", "🌱", "nutrition"),
            ],
            "hi": [
                GroundedQuestion("{c['crop']} में {c['disease_en']} का प्राकृतिक 1:1 घरेलू उपचार क्या है?", "{c['crop_en']} {c['disease_en']} organic remedy?", "🌿", "organic"),
                GroundedQuestion("जीवामृत और ब्रह्मास्त्र बनाने की सही विधि क्या है?", "जीवामृत ब्रह्मास्त्र बनाने की विधि?", "🍶", "fertilizer"),
            ],
            "en": [
                GroundedQuestion("How to treat {c['disease_en']} in {c['crop_en']} using 1:1 organic recipe?", "{c['crop_en']} {c['disease_en']} 1:1 natural remedy?", "🌿", "organic"),
                GroundedQuestion("What is the core 1:1 formula for homemade bio-fertilizers?", "1:1 homemade organic fertilizer recipe?", "🍶", "fertilizer"),
            ]
        }}
    )"""
        nodes_code.append(node_str)

    all_nodes_joined = ",\n\n".join(nodes_code)

    file_content = f'''"""
AI Krushi Mitra — Super Solid Agricultural Knowledge Graph & Search Grounding Engine with Visual Reference.
Experimental 40 crop-disease corpus. Disabled by default because its recipes and
market alternatives do not yet have per-claim evidence review.
"""
from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

# Pre-compiled tokenization regex
_TOKEN_RE = re.compile(r"[\\w\\u0900-\\u097F]+", re.UNICODE)

def _normalize(text: str) -> str:
    if not text:
        return ""
    return unicodedata.normalize("NFC", text).lower().strip()

@dataclass(slots=True)
class GroundedCategory:
    category_id: str
    title: str
    icon: str
    color: str  # green, blue, amber, emerald, sky
    content: str
    source_citation: str

@dataclass(slots=True)
class GroundedQuestion:
    text: str
    query: str
    icon: str
    category: str

@dataclass(slots=True)
class GroundedPlantImage:
    url: str
    title: str
    caption: str
    symptoms: str
    credit: str
    tag: str = "visual_diagnosis"

@dataclass(slots=True)
class GroundedEntityNode:
    entity_id: str
    crop_name: str
    crop_en: str
    primary_topic: str
    aliases: List[str]
    title: str
    direct_summary: str
    citation: str
    categories: List[GroundedCategory]
    images: List[GroundedPlantImage]
    follow_up_questions: Dict[str, List[GroundedQuestion]]  # lang -> questions

# ─── 1. CORE AGRICULTURAL KNOWLEDGE GRAPH DATA (40 CROPS COMPLETE MAPPING) ───
_GRAPH_NODES: List[GroundedEntityNode] = [
{all_nodes_joined}
]

# ─── 2. INDEXING & RETRIEVAL ENGINE ──────────────────────────────────────────
_INVERTED_INDEX: Dict[str, Set[int]] = {{}}
_ALIAS_MAP: Dict[str, int] = {{}}

def _build_index():
    global _INVERTED_INDEX, _ALIAS_MAP
    _INVERTED_INDEX.clear()
    _ALIAS_MAP.clear()
    for idx, node in enumerate(_GRAPH_NODES):
        for alias in node.aliases:
            norm_alias = _normalize(alias)
            _ALIAS_MAP[norm_alias] = idx
            for token in _TOKEN_RE.findall(norm_alias):
                if len(token) >= 2:
                    _INVERTED_INDEX.setdefault(token, set()).add(idx)
        for token in _TOKEN_RE.findall(_normalize(node.crop_name)):
            if len(token) >= 2:
                _INVERTED_INDEX.setdefault(token, set()).add(idx)
        for token in _TOKEN_RE.findall(_normalize(node.crop_en)):
            if len(token) >= 2:
                _INVERTED_INDEX.setdefault(token, set()).add(idx)
        for token in _TOKEN_RE.findall(_normalize(node.primary_topic)):
            if len(token) >= 2:
                _INVERTED_INDEX.setdefault(token, set()).add(idx)

_build_index()

def match_knowledge_node(query: str) -> Optional[GroundedEntityNode]:
    norm = _normalize(query)
    if not norm:
        return None
    
    # 1. Exact alias match
    if norm in _ALIAS_MAP:
        return _GRAPH_NODES[_ALIAS_MAP[norm]]
    
    # Check specific alias containment (longest alias first)
    sorted_aliases = sorted(_ALIAS_MAP.items(), key=lambda x: len(x[0]), reverse=True)
    for alias, idx in sorted_aliases:
        if len(alias) >= 4 and alias in norm:
            return _GRAPH_NODES[idx]
            
    # 2. Token overlap scoring with crop name priority (x10)
    tokens = [t for t in _TOKEN_RE.findall(norm) if len(t) >= 2]
    if not tokens:
        return None
        
    scores: Dict[int, int] = {{}}
    for token in tokens:
        if token in _INVERTED_INDEX:
            for idx in _INVERTED_INDEX[token]:
                node = _GRAPH_NODES[idx]
                norm_crop = _normalize(node.crop_name)
                norm_crop_en = _normalize(node.crop_en)
                weight = 1
                if token in norm_crop or norm_crop in token or token in norm_crop_en:
                    weight = 10  # Crop name match takes strong precedence
                scores[idx] = scores.get(idx, 0) + weight
                
    if not scores:
        return None
        
    best_idx = max(scores, key=scores.get)
    if scores[best_idx] >= 1:
        return _GRAPH_NODES[best_idx]
        
    return None

def get_grounded_response(query: str, language: str = "mr") -> Optional[Dict[str, Any]]:
    if os.getenv("ENABLE_UNVERIFIED_AGRONOMY_KG", "false").strip().lower() != "true":
        return None

    node = match_knowledge_node(query)
    if not node:
        return None
        
    questions = node.follow_up_questions.get(language, node.follow_up_questions.get("mr", []))
    
    # Format categories
    formatted_sections = []
    for cat in node.categories:
        formatted_sections.append({{
            "title": cat.title,
            "icon": cat.icon,
            "color": cat.color,
            "content": cat.content
        }})
        
    formatted_images = []
    for img in node.images:
        formatted_images.append({{
            "url": img.url,
            "title": img.title,
            "caption": img.caption,
            "symptoms": img.symptoms,
            "credit": img.credit,
            "tag": img.tag
        }})
        
    formatted_questions = []
    for q in questions:
        formatted_questions.append({{
            "text": q.text,
            "query": q.query,
            "icon": q.icon,
            "category": q.category
        }})
        
    full_markdown = "⚠️ **प्रायोगिक व स्रोत-पडताळणी बाकी असलेली माहिती; उपचाराची शिफारस नाही.**\\n\\n"
    full_markdown += f"# {{node.title}}\\n\\n{{node.direct_summary}}\\n\\n"
    for cat in node.categories:
        full_markdown += f"### {{cat.icon}} {{cat.title}}\\n{{cat.content}}\\n\\n"
    full_markdown += f"📌 **प्रमाणित संदर्भ:** {{node.citation}}"
    
    return {{
        "entity_id": node.entity_id,
        "crop_name": node.crop_name,
        "crop_en": node.crop_en,
        "title": node.title,
        "direct_answer": node.direct_summary,
        "sections": formatted_sections,
        "images": formatted_images,
        "reference": node.citation,
        "evidence_status": "unverified_experimental",
        "raw_clean": full_markdown,
        "grounded_questions": formatted_questions,
        "total_nodes": len(_GRAPH_NODES)
    }}

def get_all_grounded_nodes() -> List[GroundedEntityNode]:
    return _GRAPH_NODES
'''
    return file_content

if __name__ == "__main__":
    code = generate_knowledge_graph_code()
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_paths = [
        os.path.join(root_dir, "factory", "knowledge_graph.py"),
        os.path.join(root_dir, "deploy", "firebase", "functions", "factory", "knowledge_graph.py"),
        os.path.join(root_dir, "factory", "rag", "knowledge_graph.py")
    ]
    for p in out_paths:
        with open(p, "w", encoding="utf-8") as f:
            f.write(code)
        print(f"Written: {p} ({len(code)} bytes)")
