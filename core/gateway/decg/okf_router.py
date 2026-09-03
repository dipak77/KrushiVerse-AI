"""
Engine Alpha: deterministic OKF / AgriKG router with trilingual SOP retrieval.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.gateway.decg.lang_detect import resolve_content_language
from core.gateway.decg.types import RetrievedDocument, RouteType, entity_as_dict
from core.gateway.decg.vernacular_trie import VernacularAgriTrie

logger = logging.getLogger("DECG_OKFRouter")


def _strip_prefix(value: str) -> str:
    text = (value or "").lower().strip()
    for prefix in ("crop_", "pest_", "dis_", "disorder_", "chem_", "fert_", "seed_", "spacing_"):
        if text.startswith(prefix):
            return text[len(prefix):]
    return text


def _pick_lang_field(data: Dict[str, Any], prefix: str, lang: str, fallbacks: tuple[str, ...]) -> str:
    key = f"{prefix}_{lang}"
    value = data.get(key) or ""
    if value:
        return str(value)
    for fb in fallbacks:
        alt = data.get(f"{prefix}_{fb}") or data.get(prefix) or ""
        if alt:
            return str(alt)
    return ""


class OKFGraphRouter:
    """Engine Alpha: deterministic knowledge router for OKF SOPs and AgriKG."""

    def __init__(self, data_dir: Optional[Path] = None, trie: Optional[VernacularAgriTrie] = None):
        self.trie = trie or VernacularAgriTrie()
        repo_root = Path(__file__).resolve().parents[3]
        if data_dir is None:
            self.data_dir = repo_root / "data" / "kg"
        else:
            path = Path(data_dir)
            if (path / "kg_v3_nodes.json").exists():
                self.data_dir = path
            elif (path / "kg" / "kg_v3_nodes.json").exists():
                self.data_dir = path / "kg"
            else:
                self.data_dir = path

        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges_by_source: Dict[str, List[Dict[str, Any]]] = {}
        self.edges_by_target: Dict[str, List[Dict[str, Any]]] = {}
        self.sop_cache: Dict[str, Dict[str, Any]] = {}

        self._load_fallback_graph()
        self._load_graph_data()
        self._load_curated_sops()

    def _add_edge(self, src: str, predicate: str, tgt: str, props: Optional[Dict[str, Any]] = None) -> None:
        props = props or {}
        self.nodes.setdefault(src, {"id": src, "label": src, "type": "Entity"})
        self.nodes.setdefault(tgt, {"id": tgt, "label": tgt, "type": "Entity", "props": props})
        edge = {"source": src, "predicate": predicate, "target": tgt, "props": props}
        self.edges_by_source.setdefault(src, []).append(edge)
        self.edges_by_target.setdefault(tgt, []).append(edge)

    def _load_fallback_graph(self) -> None:
        """In-memory core triples so a missing/corrupt KG file still answers crop→dose hops."""
        triples = [
            ("crop_cotton", "SUFFER_FROM", "pest_pink_bollworm", {"crop": "Cotton", "pest": "Pink Bollworm"}),
            ("pest_pink_bollworm", "TREATED_BY", "chem_profenofos_50ec", {"chemical": "Profenofos 50% EC", "dosage": "2 ml/L", "stage": "Flowering / Boll Formation"}),
            ("pest_pink_bollworm", "TREATED_BY", "chem_emamectin_5sg", {"chemical": "Emamectin Benzoate 5% SG", "dosage": "4 g / 10L water", "stage": "Larval Attack"}),
            ("crop_cotton", "SUFFER_FROM", "disorder_leaf_reddening", {"crop": "Cotton", "disorder": "Leaf Reddening"}),
            ("disorder_leaf_reddening", "TREATED_BY", "fert_magnesium_sulphate", {"chemical": "Magnesium Sulphate (MgSO4)", "dosage": "10 g/L (1%) + 19:19:19 @ 10 g/L"}),
            ("crop_soybean", "SUFFER_FROM", "dis_yellow_mosaic", {"crop": "Soybean", "disease": "Yellow Mosaic Virus"}),
            ("dis_yellow_mosaic", "TRANSMITTED_BY", "pest_whitefly", {"vector": "Whitefly"}),
            ("pest_whitefly", "TREATED_BY", "chem_thiamethoxam_25wg", {"chemical": "Thiamethoxam 25% WG", "dosage": "3 g / 10L water"}),
            ("crop_sugarcane", "RECOMMENDED_FERTILIZER", "fert_sugarcane_schedule", {"dosage": "Basal: 100kg DAP + 50kg MOP; 45 Days: 100kg Urea"}),
            ("crop_cotton", "RECOMMENDED_SPACING", "spacing_cotton_bt", {"spacing": "120cm x 45cm (4 x 1.5 ft) or 90cm x 45cm"}),
            ("crop_soybean", "RECOMMENDED_SEED_RATE", "seed_soybean_js335", {"rate": "25-30 kg/acre"}),
            ("crop_pomegranate", "SUFFER_FROM", "dis_bacterial_blight_pomegranate", {"crop": "Pomegranate", "disease": "Bacterial Blight"}),
            ("dis_bacterial_blight_pomegranate", "TREATED_BY", "chem_streptocycline", {"chemical": "Streptocycline + COC", "dosage": "0.5 g/L + 2.5 g/L"}),
            ("crop_onion", "SUFFER_FROM", "pest_thrips", {"crop": "Onion", "pest": "Thrips"}),
            ("pest_thrips", "TREATED_BY", "chem_fipronil_5sc", {"chemical": "Fipronil 5% SC", "dosage": "1.5 ml/L"}),
        ]
        for src, pred, tgt, props in triples:
            self._add_edge(src, pred, tgt, props)

    def _load_graph_data(self) -> None:
        nodes_file = self.data_dir / "kg_v3_nodes.json"
        edges_file = self.data_dir / "kg_v3_edges.json"
        if not (nodes_file.exists() and edges_file.exists()):
            logger.warning("AgriKG files missing at %s; using in-memory fallback graph only.", self.data_dir)
            return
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
                if isinstance(node, dict) and node.get("id"):
                    self.nodes[node["id"]] = node

            loaded_edges = 0
            with open(edges_file, "r", encoding="utf-8") as f:
                edges_data = json.load(f)
            if isinstance(edges_data, dict):
                edges_list = edges_data.get("edges", [])
            elif isinstance(edges_data, list):
                edges_list = edges_data
            else:
                edges_list = []
            for edge in edges_list:
                if not isinstance(edge, dict):
                    continue
                src, tgt = edge.get("source"), edge.get("target")
                if src and tgt:
                    self.edges_by_source.setdefault(src, []).append(edge)
                    self.edges_by_target.setdefault(tgt, []).append(edge)
                    loaded_edges += 1
            logger.info(
                "Loaded AgriKG: %s nodes, %s edges in %.2fms",
                len(self.nodes),
                loaded_edges,
                (time.perf_counter() - t0) * 1000,
            )
        except Exception as exc:
            logger.warning("Could not load KG files (%s); in-memory fallback graph remains.", exc)

    def _builtin_sops(self) -> Dict[str, Dict[str, Any]]:
        return {
            "cotton_pink_bollworm": {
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
            },
            "cotton_leaf_reddening": {
                "title": "MPKV Rahuri SOP: Cotton Leaf Reddening Physiological Management",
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
            },
            "soybean_yellow_mosaic": {
                "title": "ICAR-IISR SOP: Soybean Yellow Mosaic Virus Management",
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
            },
            "pomegranate_bacterial_blight": {
                "title": "ICAR-NRCP SOP: Pomegranate Bacterial Blight (Telya) Management",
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
            },
            "onion_thrips_purple_blotch": {
                "title": "ICAR-DOGR SOP: Onion Thrips & Purple Blotch IPM",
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
            },
        }

    def _load_curated_sops(self) -> None:
        self.sop_cache = self._builtin_sops()
        try:
            from core.gateway.decg.okf_ingest import OKFGraphCompiler

            compiler = OKFGraphCompiler()
            docs, errors = compiler.load_and_validate_registry()
            if errors:
                logger.warning("OKF registry validation errors: %s", errors[:8])
            for doc in docs:
                key = doc.id
                existing = self.sop_cache.get(key, {})
                crop = _strip_prefix(doc.crop_id)
                pest = _strip_prefix(doc.target_problem_id or existing.get("pest", ""))
                merged = {
                    **existing,
                    "title": doc.title or existing.get("title", ""),
                    "title_en": doc.title or existing.get("title_en", ""),
                    "title_mr": doc.title_mr or existing.get("title_mr", ""),
                    "title_hi": doc.title_hi or existing.get("title_hi", ""),
                    "content_mr": doc.body_mr or existing.get("content_mr", ""),
                    "content_hi": doc.body_hi or existing.get("content_hi", ""),
                    "content_en": doc.body_en or existing.get("content_en", ""),
                    "crop": crop or existing.get("crop", ""),
                    "pest": pest or existing.get("pest", ""),
                    "authority": doc.authority or existing.get("authority", "ICAR"),
                }
                self.sop_cache[key] = merged
            logger.info("OKF SOP cache ready: %s cards (%s from registry)", len(self.sop_cache), len(docs))
        except Exception as exc:
            logger.warning("Registry overlay skipped (%s); using builtin SOP cards.", exc)

    def traverse_graph(self, crop_entity: str, problem_entity: Optional[str] = None) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        crop_clean = _strip_prefix(crop_entity)
        possible_crop_nodes = [k for k in self.nodes if crop_clean in k.lower()]
        if not possible_crop_nodes:
            possible_crop_nodes = [f"crop_{crop_clean}"]

        problem_clean = _strip_prefix(problem_entity or "") if problem_entity else ""

        for crop_node_id in possible_crop_nodes:
            for edge in self.edges_by_source.get(crop_node_id, []):
                target_id = edge["target"]
                predicate = edge["predicate"]
                props = edge.get("props", {})
                if predicate in ("SUFFER_FROM", "AFFECTED_BY"):
                    if not problem_clean or problem_clean in target_id.lower():
                        treatment_edges = self.edges_by_source.get(target_id, [])
                        for t_edge in treatment_edges:
                            results.append(
                                {
                                    "crop": crop_clean,
                                    "pest_id": target_id,
                                    "relation": t_edge["predicate"],
                                    "treatment_target": t_edge["target"],
                                    "treatment_props": t_edge.get("props", {}),
                                    "crop_props": props,
                                }
                            )
                        if not treatment_edges:
                            results.append(
                                {
                                    "crop": crop_clean,
                                    "pest_id": target_id,
                                    "relation": predicate,
                                    "target": target_id,
                                    "props": props,
                                }
                            )
                else:
                    results.append(
                        {
                            "crop": crop_clean,
                            "relation": predicate,
                            "target": target_id,
                            "props": props,
                        }
                    )
        return results

    def _detect_crops_problems(self, sub_query: str, entities: List[Dict[str, Any]]) -> tuple[List[str], List[str]]:
        detected_crops = [e["entity_id"] for e in entities if e.get("entity_type") == "crop"]
        detected_problems = [
            e["entity_id"] for e in entities if e.get("entity_type") in ("pest", "disease", "disorder")
        ]
        q_low = sub_query.lower()
        if not detected_crops:
            crop_aliases = {
                "cotton": ("cotton", "कपाशी", "कापूस", "कपास", "kapus"),
                "soybean": ("soybean", "सोयाबीन", "सोया", "soya"),
                "onion": ("onion", "कांदा", "प्याज", "kanda"),
                "pomegranate": ("pomegranate", "डाळिंब", "अनार", "dalimb"),
                "sugarcane": ("sugarcane", "ऊस", "गन्ना"),
                "wheat": ("wheat", "गहू", "गेहूं", "गेहू"),
            }
            for crop_id, aliases in crop_aliases.items():
                if any(alias in q_low for alias in aliases):
                    detected_crops.append(crop_id)
                    break
        if not detected_problems:
            problem_aliases = (
                ("american_bollworm", ("american bollworm", "अमेरिकन बोंडअळी", "अमेरिकन सुंडी")),
                ("pink_bollworm", ("pink_bollworm", "pink bollworm", "bollworm", "बोंडअळी", "बोंड अळी", "गुलाबी सुंडी", "गुलाबी इल्ली")),
                ("leaf_reddening", ("leaf_reddening", "leaf reddening", "लाल्या", "लाल पान", "लाल पत्ती")),
                ("yellow_mosaic", ("yellow_mosaic", "yellow mosaic", "पिवळा मोझॅक", "पीला मोजेक", "मोझॅक")),
                ("bacterial_blight_pomegranate", ("तेल्या", "bacterial_blight", "bacterial blight")),
                ("thrips", ("thrips", "फुलकिडे", "थ्रिप्स")),
            )
            for pid, aliases in problem_aliases:
                if any(alias in q_low for alias in aliases):
                    detected_problems.append(pid)
                    break
        return detected_crops, detected_problems

    async def fetch_canonical(
        self,
        sub_query: str,
        entities: Optional[List[Any]] = None,
        lang: Optional[str] = None,
    ) -> List[RetrievedDocument]:
        entity_dicts = [entity_as_dict(e) for e in (entities or self.trie.extract_entities(sub_query))]
        lang = resolve_content_language(sub_query, preferred=lang)
        detected_crops, detected_problems = self._detect_crops_problems(sub_query, entity_dicts)

        results: List[RetrievedDocument] = []
        if detected_crops:
            for sop_key, sop_data in self.sop_cache.items():
                sop_crop = _strip_prefix(str(sop_data.get("crop", "")))
                sop_pest = _strip_prefix(str(sop_data.get("pest", "")))
                crop_match = sop_crop in detected_crops or any(c in sop_key for c in detected_crops)
                if detected_problems:
                    problem_match = sop_pest in detected_problems or any(p in sop_key for p in detected_problems)
                else:
                    problem_match = True
                if not (crop_match and problem_match):
                    continue

                title_fallbacks = ("en", "mr") if lang == "hi" else ("mr", "en")
                content_fallbacks = ("en", "mr") if lang == "hi" else ("mr", "en")
                title = _pick_lang_field(sop_data, "title", lang, title_fallbacks)
                content = _pick_lang_field(sop_data, "content", lang, content_fallbacks)
                results.append(
                    RetrievedDocument(
                        id=f"sop_{sop_key}_{lang}",
                        title=title,
                        content=content,
                        source_type="okf_graph",
                        route_type=RouteType.CANONICAL,
                        score=1.0,
                        # dosage_verified defaults to False: only the safety firewall
                        # may set it True (after caps/banned/antibiotic checks pass).
                        dosage_verified=bool(sop_data.get("dosage_verified", False)),
                        metadata={
                            "authority": sop_data.get("authority", "ICAR"),
                            "crop": sop_crop,
                            "pest": sop_pest,
                            "language": lang,
                            "is_sop": True,
                        },
                    )
                )

        if not results and detected_crops:
            for crop_ent in detected_crops:
                prob_ent = detected_problems[0] if detected_problems else None
                for idx, hit in enumerate(self.traverse_graph(crop_ent, prob_ent)[:3]):
                    rel = hit.get("relation", "")
                    target = hit.get("target") or hit.get("treatment_target", "")
                    props = hit.get("treatment_props") or hit.get("props", {})
                    dose = props.get("dosage") or props.get("dose", "")
                    if lang == "hi":
                        graph_content = f"फसल: {hit.get('crop')} | संबंध: {rel} | लक्ष्य: {target} | सूचीबद्ध खुराक (लेबल पर सत्यापित करें): {dose}"
                        graph_title = f"ज्ञान ग्राफ: {hit.get('crop')} -> {target}"
                    elif lang == "en":
                        graph_content = f"Crop: {hit.get('crop')} | Relation: {rel} | Target: {target} | Listed dosage (verify on product label): {dose}"
                        graph_title = f"Knowledge Graph: {hit.get('crop')} -> {target}"
                    else:
                        graph_content = f"पीक: {hit.get('crop')} | संबंध: {rel} | घटक: {target} | नोंदवलेले प्रमाण (लेबलवर पडताळा): {dose}"
                        graph_title = f"ज्ञान आलेख: {hit.get('crop')} -> {target}"
                    results.append(
                        RetrievedDocument(
                            id=f"kg_edge_{crop_ent}_{idx}_{lang}",
                            title=graph_title,
                            content=graph_content,
                            source_type="okf_graph",
                            route_type=RouteType.CANONICAL,
                        score=0.95,
                        # Never pre-verified: dose presence is not verification.
                        # The safety firewall upgrades this after it passes checks.
                        dosage_verified=False,
                            metadata={
                                "authority": "Agri Knowledge Graph v3",
                                "crop": crop_ent,
                                "properties": props,
                                "language": lang,
                            },
                        )
                    )
        return results
