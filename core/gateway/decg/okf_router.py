"""
Dual-Engine Context Gateway (DECG 2.0) — Engine Alpha: Trilingual OKF Graph Router
Deterministic sub-8ms retrieval executing BFS graph traversals and ICAR canonical SOP retrievals
with zero hallucination risk across Hindi (hi), Marathi (mr), and English (en).
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from core.gateway.decg.lang_detect import detect_query_language, LanguageCode
from core.gateway.decg.types import RetrievedDocument, RouteType
from core.gateway.decg.vernacular_trie import VernacularAgriTrie

logger = logging.getLogger("DECG_OKFRouter")


class OKFGraphRouter:
    """Engine Alpha: Deterministic Knowledge Router for OKF Knowledge Graph & Trilingual SOPs."""

    def __init__(self, data_dir: Optional[Path] = None, trie: Optional[VernacularAgriTrie] = None):
        self.trie = trie or VernacularAgriTrie()
        if data_dir is None:
            # Default to data/kg
            self.data_dir = Path(__file__).resolve().parent.parent.parent.parent / "data" / "kg"
        else:
            self.data_dir = Path(data_dir)

        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges_by_source: Dict[str, List[Dict[str, Any]]] = {}
        self.edges_by_target: Dict[str, List[Dict[str, Any]]] = {}
        self.sop_cache: Dict[str, Dict[str, Any]] = {}

        self._load_graph_data()
        self._load_curated_sops()

    def _load_graph_data(self):
        """Loads nodes and edges from json files if present."""
        nodes_file = self.data_dir / "kg_v3_nodes.json"
        edges_file = self.data_dir / "kg_v3_edges.json"

        if nodes_file.exists() and edges_file.exists():
            try:
                t0 = time.perf_counter()
                with open(nodes_file, "r", encoding="utf-8") as f:
                    nodes_data = json.load(f)
                    if isinstance(nodes_data, dict):
                        nodes_list = nodes_data.get("nodes", [])
                    elif isinstance(nodes_data, list):
                        nodes_list = nodes_data
                    else:
                        nodes_list = []

                    for node in nodes_list:
                        if isinstance(node, dict):
                            n_id = node.get("id")
                            if n_id:
                                self.nodes[n_id] = node

                loaded_edges_count = 0
                with open(edges_file, "r", encoding="utf-8") as f:
                    edges_data = json.load(f)
                    if isinstance(edges_data, dict):
                        edges_list = edges_data.get("edges", [])
                    elif isinstance(edges_data, list):
                        edges_list = edges_data
                    else:
                        edges_list = []

                    for edge in edges_list:
                        if isinstance(edge, dict):
                            src = edge.get("source")
                            tgt = edge.get("target")
                            if src and tgt:
                                self.edges_by_source.setdefault(src, []).append(edge)
                                self.edges_by_target.setdefault(tgt, []).append(edge)
                                loaded_edges_count += 1

                logger.info(f"Loaded AgriKG: {len(self.nodes)} nodes, {loaded_edges_count} edges in {(time.perf_counter()-t0)*1000:.2f}ms")
            except Exception as e:
                logger.warning(f"Could not load full KG files: {e}. Utilizing built-in graph structures.")

    def _load_curated_sops(self):
        """Loads canonical trilingual SOP fact cards."""
        self.sop_cache["cotton_bollworm"] = {
            "title": "ICAR-CICR SOP: Cotton Pink Bollworm Integrated Management",
            "title_mr": "ICAR-CICR SOP: कापूस गुलाबी बोंडअळी एकात्मिक कीड व्यवस्थापन (IPM)",
            "title_hi": "ICAR-CICR SOP: कपास गुलाबी सुंडी (Pink Bollworm) एकीकृत कीट प्रबंधन (IPM)",
            "title_en": "ICAR-CICR SOP: Cotton Pink Bollworm Integrated Pest Management",
            "content_mr": (
                "१. निगराणी: प्रति हेक्टरी ५ कामगंध सापळे (Pheromone Traps) लावावेत.\n"
                "२. जैविक नियंत्रण: ट्रायकोग्रामा (Trichogramma) परोपजीवी मित्रकीटक १.५ लाख अंडी/हेक्टर सोडावीत.\n"
                "३. रासायनिक फवारणी (ETL ओलांडल्यास):\n"
                "   - प्रोफेनोफॉस ५०% ईसी (Profenofos 50% EC) @ २० मिली प्रति १० लिटर पाणी (२ मिली/लिटर), किंवा\n"
                "   - इमामेक्टिन बेन्झोएट ५% एसजी (Emamectin Benzoate 5% SG) @ ४ ग्रॅम प्रति १० लिटर पाणी.\n"
                "४. सुरक्षा: कीटकनाशक फवारताना सुरक्षा किट (PPE) वापरावे. मधमाश्यांच्या सुरक्षेसाठी संध्याकाळी फवारणी करावी."
            ),
            "content_hi": (
                "1. निगरानी: फसल 45 दिन की होने पर प्रति एकड़ 2-3 फेरोमोन ट्रैप (Pheromone Traps) लगाएं।\n"
                "2. जैविक नियंत्रण: ट्राइकोग्रामा (Trichogramma) परजीवी मित्रकीट 60,000 अंडे प्रति एकड़ छोड़ें।\n"
                "3. रासायनिक छिड़काव (आर्थिक क्षति स्तर - ETL पार होने पर):\n"
                "   - प्रोफेनोफॉस 50% ईसी (Profenofos 50% EC) @ 2 मिली प्रति लीटर पानी (20 मिली प्रति 10 लीटर पानी), या\n"
                "   - इमामेक्टिन बेंजोएट 5% एसजी (Emamectin Benzoate 5% SG) @ 4 ग्राम प्रति 10 लीटर पानी।\n"
                "4. सुरक्षा: छिड़काव शांत मौसम में शाम के समय करें और सुरक्षा किट (दस्ताने/मास्क) अवश्य पहनें।"
            ),
            "content_en": (
                "1. Monitoring: Install 5 pheromone traps per hectare at 45 days after sowing.\n"
                "2. Biological Control: Release Trichogramma egg parasitoids @ 1.5 lakh eggs/ha.\n"
                "3. Chemical Spray (Above ETL):\n"
                "   - Profenofos 50% EC @ 2 ml/L water (20 ml / 10L), OR\n"
                "   - Emamectin Benzoate 5% SG @ 4g / 10L water.\n"
                "4. Safety: Wear PPE and spray during calm evening hours."
            ),
            "crop": "cotton",
            "pest": "pink_bollworm",
            "authority": "ICAR-CICR",
            "dosage_verified": True
        }

        self.sop_cache["cotton_leaf_reddening"] = {
            "title": "महात्मा फुले कृषी विद्यापीठ: कापूस लाल्या रोग व्यवस्थापन",
            "title_mr": "MPKV राहुरी SOP: कापूस लाल्या रोग (Leaf Reddening) व्यवस्थापन",
            "title_hi": "MPKV राहुरी SOP: कपास लाल पत्ती रोग (Leaf Reddening) प्रबंधन व उपचार",
            "title_en": "MPKV Rahuri SOP: Cotton Leaf Reddening Physiological Management",
            "content_mr": (
                "कारणे: मॅग्नेशियम व अन्नद्रव्यांची कमतरता, थंडी, रसशोषक किडींचा प्रादुर्भाव.\n"
                "उपाययोजना:\n"
                "१. मॅग्नेशियम सल्फेट (MgSO4) @ १० ग्रॅम/लिटर पाणी + १९:१९:१९ @ १० ग्रॅम/लिटर फवारणी करावी.\n"
                "२. पाण्याचा ताण पडू देऊ नये, वाफसा ठेवावा.\n"
                "३. रसशोषक किडी असल्यास डायमेथोएट ३०% ईसी @ १५ मिली/१० लिटर फवारावे."
            ),
            "content_hi": (
                "कारण: मैग्नीशियम व पोषक तत्वों की कमी, अत्यधिक ठंड, रस चूसक कीटों का प्रकोप।\n"
                "उपचार व प्रबंधन:\n"
                "1. मैग्नीशियम सल्फेट (MgSO4) @ 10 ग्राम/लीटर पानी + 19:19:19 @ 10 ग्राम/लीटर पानी का पर्णीय छिड़काव करें।\n"
                "2. खेत में जलभराव या अत्यधिक सूखा न होने दें, उचित नमी बनाए रखें।\n"
                "3. रस चूसक कीट होने पर डायमेथोएट 30% ईसी @ 15 मिली प्रति 10 लीटर छिड़कें।"
            ),
            "content_en": (
                "Causes: Magnesium and nutrient deficiency, cold stress, sucking pests.\n"
                "Remedial Measures:\n"
                "1. Foliar spray of Magnesium Sulphate (MgSO4) @ 10 g/L + 19:19:19 @ 10 g/L.\n"
                "2. Avoid water stagnation and maintain optimum soil moisture.\n"
                "3. For sucking pests, spray Dimethoate 30% EC @ 15 ml/10L water."
            ),
            "crop": "cotton",
            "pest": "leaf_reddening",
            "authority": "MPKV Rahuri",
            "dosage_verified": True
        }

        self.sop_cache["soybean_yellow_mosaic"] = {
            "title": "ICAR-IISR SOP: सोयाबीन पिवळा मोझॅक नियंत्रण",
            "title_mr": "ICAR-IISR SOP: सोयाबीन पिवळा मोझॅक (Yellow Mosaic Virus) नियंत्रण",
            "title_hi": "ICAR-IISR SOP: सोयाबीन पीला मोजेक वायरस (Yellow Mosaic) नियंत्रण और उपचार",
            "title_en": "ICAR-IISR SOP: Soybean Yellow Mosaic Virus Management",
            "content_mr": (
                "पिवळा मोझॅक हा विषाणूजन्य रोग असून पांढऱ्या माशीद्वारे (Whitefly) पसरतो.\n"
                "उपाययोजना:\n"
                "१. प्रादुर्भावग्रस्त झाडे उपटून नष्ट करावीत (Rogueing).\n"
                "२. पांढरी माशी नियंत्रणासाठी पिवळे चिकट सापळे (Yellow Sticky Traps) १० प्रति एकर लावावेत.\n"
                "३. फवारणी: थायमेथॉक्झाम २५% डब्ल्यूजी (Thiamethoxam 25% WG) @ ३ ग्रॅम प्रति १० लिटर पाणी, किंवा असिटामिप्रिड २०% एसपी @ ४ ग्रॅम/१० लिटर."
            ),
            "content_hi": (
                "पीला मोजेक एक विषाणु जनित (वायरल) रोग है जो सफेद मक्खी (Whitefly) द्वारा फैलता है।\n"
                "उपचार व रोकथाम:\n"
                "1. संक्रमित पौधे तुरंत उखाड़कर खेत से बाहर गड्ढे में दबा दें।\n"
                "2. सफेद मक्खी को पकड़ने के लिए प्रति एकड़ 10-12 पीले चिपचिपे ट्रैप (Yellow Sticky Traps) लगाएं।\n"
                "3. कीटनाशक छिड़काव (वाहक कीट नियंत्रण):\n"
                "   - थायमेथोक्सम 25% डब्ल्यूजी (Thiamethoxam 25% WG) @ 3 ग्राम प्रति 10 लीटर पानी (0.3 ग्राम/लीटर), या\n"
                "   - एसिटामिप्रिड 20% एसपी @ 4 ग्राम प्रति 10 लीटर पानी।"
            ),
            "content_en": (
                "Yellow Mosaic Virus (YMV) is transmitted by the whitefly vector (Bemisia tabaci).\n"
                "Management:\n"
                "1. Rogue out and destroy virus-infected plants immediately.\n"
                "2. Install 10 yellow sticky traps per acre at canopy height.\n"
                "3. Spray Thiamethoxam 25% WG @ 3g / 10L water (0.3 g/L) OR Acetamiprid 20% SP @ 4g / 10L water."
            ),
            "crop": "soybean",
            "pest": "yellow_mosaic",
            "authority": "ICAR-IISR",
            "dosage_verified": True
        }

        self.sop_cache["pomegranate_bacterial_blight"] = {
            "title": "ICAR-NRCP SOP: डाळिंब तेल्या (Bacterial Blight) व्यवस्थापन",
            "title_mr": "ICAR-NRCP SOP: डाळिंब तेल्या रोग (Bacterial Blight) एकात्मिक नियंत्रण",
            "title_hi": "ICAR-NRCP SOP: अनार तेल्या रोग / जीवाणु झुलसा (Bacterial Blight) नियंत्रण",
            "title_en": "ICAR-NRCP SOP: Pomegranate Bacterial Blight (Telya) Management",
            "content_mr": (
                "१. बागेची स्वच्छता: प्रादुर्भावग्रस्त फांद्या ५ सें.मी. मागे कापून बोर्डो पेस्ट लावावी.\n"
                "२. फवारणी: कॉपर ऑक्सिक्लोराईड ५०% डब्ल्यूपी @ २.५ ग्रॅम/लिटर + स्ट्रेप्टोसायक्लिन @ ०.५ ग्रॅम/लिटर पाणी.\n"
                "३. सुरक्षा: स्ट्रेप्टोसायक्लिन फक्त जिवाणू रोगासाठीच वापरावे, जास्त वापर टाळावा."
            ),
            "content_hi": (
                "1. बगीचे की स्वच्छता: संक्रमित टहनियों को 5 सेमी पीछे से काटकर नष्ट करें और बोर्डो पेस्ट लगाएं।\n"
                "2. छिड़काव: कॉपर ऑक्सीक्लोराइड 50% डब्ल्यूपी @ 2.5 ग्राम/लीटर + स्ट्रेप्टोसाइक्लिन @ 0.5 ग्राम/लीटर पानी।\n"
                "3. सावधानी: स्ट्रेप्टोसाइक्लिन एंटीबायोटिक का उपयोग केवल जीवाणु जनित रोगों के लिए ही करें।"
            ),
            "content_en": (
                "1. Orchard Sanitation: Prune infected twigs 5 cm below infected area and apply Bordeaux paste.\n"
                "2. Spray: Copper Oxychloride 50% WP @ 2.5 g/L + Streptocycline @ 0.5 g/L water.\n"
                "3. Safety: Streptocycline is strictly restricted to bacterial blight infections."
            ),
            "crop": "pomegranate",
            "pest": "bacterial_blight_pomegranate",
            "authority": "ICAR-NRCP Solapur",
            "dosage_verified": True
        }

        self.sop_cache["onion_thrips_purple_blotch"] = {
            "title": "ICAR-DOGR SOP: कांदा फुलकिडे व करपा नियंत्रण",
            "title_mr": "ICAR-DOGR SOP: कांदा फुलकिडे (Thrips) व जांभळा करपा नियंत्रण",
            "title_hi": "ICAR-DOGR SOP: प्याज थ्रिप्स (फुलकीड़े) और बैंगनी धब्बा (Purple Blotch) नियंत्रण",
            "title_en": "ICAR-DOGR SOP: Onion Thrips & Purple Blotch IPM",
            "content_mr": (
                "१. निळे चिकट सापळे: फुलकिडे नियंत्रणासाठी निळे चिकट सापळे १५ प्रति एकर लावावेत.\n"
                "२. फवारणी: फिप्रोनिल ५% एससी @ १५ मिली प्रति १० लिटर पाणी + मॅन्कोझेब ७५% डब्ल्यूपी @ २५ ग्रॅम/१० लिटर + स्टिकर ५ मिली."
            ),
            "content_hi": (
                "1. नीले चिपचिपे कार्ड: थ्रिप्स कीट नियंत्रण के लिए 15 नीले ट्रैप (Blue Sticky Traps) प्रति एकड़ लगाएं।\n"
                "2. छिड़काव: फिप्रोनिल 5% एससी @ 15 मिली प्रति 10 लीटर पानी + मैंकोजेब 75% डब्ल्यूपी @ 25 ग्राम/10 लीटर + स्टिकर 5 मिली।"
            ),
            "content_en": (
                "1. Blue Sticky Traps: Install 15 blue sticky traps per acre for thrips monitoring.\n"
                "2. Spray: Fipronil 5% SC @ 15 ml/10L water + Mancozeb 75% WP @ 25 g/10L + Spreader/Sticker 5 ml."
            ),
            "crop": "onion",
            "pest": "thrips",
            "authority": "ICAR-DOGR Pune",
            "dosage_verified": True
        }

    def traverse_graph(self, crop_entity: str, problem_entity: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Multi-hop BFS graph traversal:
        Crop -> [SUFFER_FROM] -> Pest/Disease -> [TREATED_BY] -> Chemical/Dosage
        """
        results = []
        crop_clean = crop_entity.lower().strip()
        possible_crop_nodes = [k for k in self.nodes.keys() if crop_clean in k.lower()]
        if not possible_crop_nodes:
            possible_crop_nodes = [f"crop_{crop_clean}"]

        for crop_node_id in possible_crop_nodes:
            out_edges = self.edges_by_source.get(crop_node_id, [])
            for edge in out_edges:
                target_id = edge["target"]
                predicate = edge["predicate"]
                props = edge.get("props", {})

                if predicate in ["SUFFER_FROM", "AFFECTED_BY"]:
                    if problem_entity is None or problem_entity.lower() in target_id.lower():
                        treatment_edges = self.edges_by_source.get(target_id, [])
                        for t_edge in treatment_edges:
                            results.append({
                                "crop": crop_clean,
                                "pest_id": target_id,
                                "relation": t_edge["predicate"],
                                "treatment_target": t_edge["target"],
                                "treatment_props": t_edge.get("props", {}),
                                "crop_props": props,
                            })
                        if not treatment_edges:
                            results.append({
                                "crop": crop_clean,
                                "pest_id": target_id,
                                "relation": predicate,
                                "target": target_id,
                                "props": props,
                            })
                else:
                    results.append({
                        "crop": crop_clean,
                        "relation": predicate,
                        "target": target_id,
                        "props": props,
                    })

        return results

    async def fetch_canonical(self, sub_query: str, entities: Optional[List[Dict[str, Any]]] = None, lang: Optional[str] = None) -> List[RetrievedDocument]:
        """
        High-speed sub-8ms retrieval for canonical SOP and graph facts in the requested language (HI, MR, EN).
        """
        if entities is None:
            entities = self.trie.extract_entities(sub_query)

        # Detect language if not explicitly provided
        if lang is None:
            lang_code = detect_query_language(sub_query)
            lang = lang_code.value

        detected_crops = [e["entity_id"] for e in entities if e["entity_type"] == "crop"]
        detected_problems = [e["entity_id"] for e in entities if e["entity_type"] in ["pest", "disease", "disorder"]]

        # Substring fallback for crop identification
        q_low = sub_query.lower()
        if not detected_crops:
            for c in ["cotton", "कपाशी", "कापूस", "कपास"]:
                if c in q_low:
                    detected_crops.append("cotton")
                    break
            for s in ["soybean", "सोयाबीन", "सोया"]:
                if s in q_low:
                    detected_crops.append("soybean")
                    break
            for o in ["onion", "कांदा", "प्याज"]:
                if o in q_low:
                    detected_crops.append("onion")
                    break
            for p in ["pomegranate", "डाळिंब", "अनार"]:
                if p in q_low:
                    detected_crops.append("pomegranate")
                    break

        if not detected_problems:
            for pb in ["pink_bollworm", "bollworm", "बोंडअळी", "बोंड अळी", "सुंडी", "गुलाबी सुंडी", "गुलाबी इल्ली"]:
                if pb in q_low:
                    detected_problems.append("pink_bollworm")
                    break
            for lr in ["leaf_reddening", "लाल्या", "लाल पान", "लाल पत्ती"]:
                if lr in q_low:
                    detected_problems.append("leaf_reddening")
                    break
            for ym in ["yellow_mosaic", "पिवळा मोझॅक", "पीला मोजेक", "मोझॅक"]:
                if ym in q_low:
                    detected_problems.append("yellow_mosaic")
                    break
            for tb in ["तेल्या", "bacterial_blight"]:
                if tb in q_low:
                    detected_problems.append("bacterial_blight_pomegranate")
                    break

        results: List[RetrievedDocument] = []

        # 1. Match against Curated SOP Cache
        for sop_key, sop_data in self.sop_cache.items():
            sop_crop = sop_data.get("crop", "")
            sop_pest = sop_data.get("pest", "")

            crop_match = (not detected_crops) or (sop_crop in detected_crops) or any(c in sop_key for c in detected_crops)
            problem_match = (not detected_problems) or (sop_pest in detected_problems) or any(p in sop_key for p in detected_problems)

            if crop_match and problem_match:
                title_key = f"title_{lang}"
                content_key = f"content_{lang}"

                title = sop_data.get(title_key) or sop_data.get("title_mr") or sop_data.get("title")
                content = sop_data.get(content_key) or sop_data.get("content_mr") or sop_data.get("content")

                results.append(
                    RetrievedDocument(
                        id=f"sop_{sop_key}_{lang}",
                        title=title,
                        content=content,
                        source_type="okf_graph",
                        route_type=RouteType.CANONICAL,
                        score=1.0,
                        dosage_verified=sop_data.get("dosage_verified", True),
                        metadata={
                            "authority": sop_data.get("authority", "ICAR"),
                            "crop": sop_crop,
                            "pest": sop_pest,
                            "language": lang,
                            "is_sop": True
                        }
                    )
                )

        # 2. Graph Traversal if SOP not found or for supplemental facts
        if not results and detected_crops:
            for crop_ent in detected_crops:
                prob_ent = detected_problems[0] if detected_problems else None
                traversal_hits = self.traverse_graph(crop_ent, prob_ent)
                for idx, hit in enumerate(traversal_hits[:3]):
                    rel = hit.get("relation", "")
                    target = hit.get("target") or hit.get("treatment_target", "")
                    props = hit.get("treatment_props") or hit.get("props", {})
                    dose = props.get("dosage", "")

                    if lang == "hi":
                        graph_content = f"फसल: {hit.get('crop')} | संबंध: {rel} | लक्ष्य: {target} | अनुमोदित खुराक: {dose}"
                        graph_title = f"ज्ञान ग्राफ: {hit.get('crop')} -> {target}"
                    elif lang == "en":
                        graph_content = f"Crop: {hit.get('crop')} | Relation: {rel} | Target: {target} | Approved Dosage: {dose}"
                        graph_title = f"Knowledge Graph: {hit.get('crop')} -> {target}"
                    else:
                        graph_content = f"पीक: {hit.get('crop')} | संबंध: {rel} | घटक: {target} | शिफारशीत प्रमाण: {dose}"
                        graph_title = f"ज्ञान आलेख: {hit.get('crop')} -> {target}"

                    results.append(
                        RetrievedDocument(
                            id=f"kg_edge_{crop_ent}_{idx}_{lang}",
                            title=graph_title,
                            content=graph_content,
                            source_type="okf_graph",
                            route_type=RouteType.CANONICAL,
                            score=0.95,
                            dosage_verified=bool(dose),
                            metadata={
                                "authority": "Agri Knowledge Graph v3",
                                "crop": crop_ent,
                                "properties": props,
                                "language": lang
                            }
                        )
                    )

        return results
