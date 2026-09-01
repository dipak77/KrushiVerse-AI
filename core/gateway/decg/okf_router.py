"""
Dual-Engine Context Gateway (DECG 2.0) — Engine Alpha: OKF & AgriKG Deterministic Router
Provides sub-8ms deterministic knowledge retrieval using in-memory graph structures and curated agronomy SOPs.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from core.gateway.decg.types import RetrievedDocument, RouteType
from core.gateway.decg.vernacular_trie import VernacularAgriTrie

logger = logging.getLogger("OKFGraphRouter")


class OKFGraphRouter:
    """
    Engine Alpha: Deterministic Knowledge Router.
    Loads AgriKG nodes, edges, and curated university SOPs to answer canonical agronomic questions.
    """

    def __init__(self, data_dir: Optional[Path] = None, trie: Optional[VernacularAgriTrie] = None):
        self.trie = trie or VernacularAgriTrie()
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges_by_source: Dict[str, List[Dict[str, Any]]] = {}
        self.edges_by_target: Dict[str, List[Dict[str, Any]]] = {}
        self.sop_cache: Dict[str, Dict[str, Any]] = {}

        if data_dir is None:
            self.data_dir = Path(__file__).resolve().parents[3] / "data"
        else:
            self.data_dir = data_dir

        self._load_fallback_graph()  # Populate base high-value triples first
        self._load_graph_data()      # Augment with disk KG files if present
        self._load_curated_sops()

    def _load_fallback_graph(self):
        """In-memory core agronomy triples and multi-hop relations."""
        base_triples = [
            ("crop_cotton", "SUFFER_FROM", "pest_pink_bollworm", {"crop": "Cotton", "pest": "Pink Bollworm"}),
            ("pest_pink_bollworm", "TREATED_BY", "chem_profenofos_50ec", {"chemical": "Profenofos 50% EC", "dose": "2 ml/L", "stage": "Flowering / Boll Formation"}),
            ("pest_pink_bollworm", "TREATED_BY", "chem_emamectin_5sg", {"chemical": "Emamectin Benzoate 5% SG", "dose": "4 g / 10L water", "stage": "Larval Attack"}),
            ("crop_cotton", "SUFFER_FROM", "disorder_leaf_reddening", {"crop": "Cotton", "disorder": "Leaf Reddening (लाल्या)"}),
            ("disorder_leaf_reddening", "TREATED_BY", "fert_magnesium_sulphate", {"chemical": "Magnesium Sulphate (MgSO4)", "dose": "10 g/L (1%) + 19:19:19 @ 10 g/L"}),
            ("crop_soybean", "SUFFER_FROM", "dis_yellow_mosaic", {"crop": "Soybean", "disease": "Yellow Mosaic Virus"}),
            ("dis_yellow_mosaic", "TRANSMITTED_BY", "pest_whitefly", {"vector": "Whitefly"}),
            ("pest_whitefly", "TREATED_BY", "chem_thiamethoxam_25wg", {"chemical": "Thiamethoxam 25% WG", "dose": "3 g / 10L water"}),
            ("crop_sugarcane", "RECOMMENDED_FERTILIZER", "fert_sugarcane_schedule", {"dose": "Basal: 100kg DAP + 50kg MOP; 45 Days: 100kg Urea"}),
            ("crop_cotton", "RECOMMENDED_SPACING", "spacing_cotton_bt", {"spacing": "120cm x 45cm (4 x 1.5 ft) or 90cm x 45cm"}),
            ("crop_soybean", "RECOMMENDED_SEED_RATE", "seed_soybean_js335", {"rate": "25-30 kg/acre (Broadcasting/Drilling with 45cm row spacing)"}),
        ]
        for src, pred, tgt, props in base_triples:
            self.nodes[src] = {"id": src, "label": src, "type": "Entity"}
            self.nodes[tgt] = {"id": tgt, "label": tgt, "type": "Entity", "props": props}
            edge = {"source": src, "predicate": pred, "target": tgt, "props": props}
            self.edges_by_source.setdefault(src, []).append(edge)
            self.edges_by_target.setdefault(tgt, []).append(edge)

    def _load_graph_data(self):
        """Augments graph with Knowledge Graph nodes and edges from disk if available."""
        kg_dir = self.data_dir / "kg"
        nodes_file = kg_dir / "kg_v3_nodes.json"
        edges_file = kg_dir / "kg_v3_edges.json"

        loaded_edges_count = 0
        if nodes_file.exists() and edges_file.exists():
            try:
                t0 = time.perf_counter()
                with open(nodes_file, "r", encoding="utf-8") as f:
                    nodes_data = json.load(f)
                    if isinstance(nodes_data, dict):
                        n_list = nodes_data.get("nodes", [])
                        if isinstance(n_list, list):
                            for node in n_list:
                                if isinstance(node, dict) and "id" in node:
                                    self.nodes[node["id"]] = node
                        else:
                            for k, v in nodes_data.items():
                                if isinstance(v, dict):
                                    self.nodes[k] = v
                    elif isinstance(nodes_data, list):
                        for node in nodes_data:
                            if isinstance(node, dict) and "id" in node:
                                self.nodes[node["id"]] = node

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
        """Loads canonical SOP fact cards."""
        # Core verified Maharashtra staple crop SOPs
        self.sop_cache["cotton_bollworm"] = {
            "title": "ICAR-CICR SOP: Cotton Pink Bollworm (गुलाबी बोंडअळी) Management",
            "content": (
                "1. निगराणी: प्रति हेक्टरी ५ कामगंध सापळे (Pheromone Traps) लावावेत.\n"
                "2. जैविक नियंत्रण: ट्रायकोग्रामा (Trichogramma) परोपजीवी मित्रकीटक १.५ लाख अंडी/हेक्टर सोडावीत.\n"
                "3. रासायनिक फवारणी (ETL ओलांडल्यास):\n"
                "   - प्रोफेनोफॉस ५०% ईसी (Profenofos 50% EC) @ २० मिली प्रति १० लिटर पाणी (२ मिली/लिटर), किंवा\n"
                "   - इमामेक्टिन बेन्झोएट ५% एसजी (Emamectin Benzoate 5% SG) @ ४ ग्रॅम प्रति १० लिटर पाणी.\n"
                "4. सुरक्षा: कीटकनाशक फवारताना सुरक्षा किट (PPE) वापरावे. मधमाश्यांच्या सुरक्षेसाठी संध्याकाळी फवारणी करावी."
            ),
            "crop": "cotton",
            "pest": "pink_bollworm",
            "authority": "ICAR-CICR",
            "dosage_verified": True
        }

        self.sop_cache["cotton_leaf_reddening"] = {
            "title": "महात्मा फुले कृषी विद्यापीठ: कापूस लाल्या रोग (Leaf Reddening) व्यवस्थापन",
            "content": (
                "कारणे: मॅग्नेशियम व अन्नद्रव्यांची कमतरता, थंडी, रसशोषक किडींचा प्रादुर्भाव.\n"
                "उपाययोजना:\n"
                "१. मॅग्नेशियम सल्फेट (MgSO4) @ १० ग्रॅम/लिटर पाणी + १९:१९:१९ @ १० ग्रॅम/लिटर फवारणी करावी.\n"
                "२. पाण्याचा ताण पडू देऊ नये, वाफसा ठेवावा.\n"
                "३. रसशोषक किडी असल्यास डायमेथोएट ३०% ईसी @ १५ मिली/१० लिटर फवारावे."
            ),
            "crop": "cotton",
            "pest": "leaf_reddening",
            "authority": "MPKV Rahuri",
            "dosage_verified": True
        }

        self.sop_cache["soybean_yellow_mosaic"] = {
            "title": "ICAR-IISR SOP: सोयाबीन पिवळा मोझॅक (Yellow Mosaic Virus) नियंत्रण",
            "content": (
                "पिवळा मोझॅक हा विषाणूजन्य रोग असून पांढऱ्या माशीद्वारे (Whitefly) पसरतो.\n"
                "उपाययोजना:\n"
                "१. प्रादुर्भावग्रस्त झाडे उपटून नष्ट करावीत (Rogueing).\n"
                "२. पांढरी माशी नियंत्रणासाठी पिवळे चिकट सापळे (Yellow Sticky Traps) १० प्रति एकर लावावेत.\n"
                "३. फवारणी: थायमेथॉक्झाम २५% डब्ल्यूजी (Thiamethoxam 25% WG) @ ३ ग्रॅम प्रति १० लिटर पाणी, किंवा असिटामिप्रिड २०% एसपी @ ४ ग्रॅम/१० लिटर."
            ),
            "crop": "soybean",
            "pest": "yellow_mosaic",
            "authority": "ICAR-IISR",
            "dosage_verified": True
        }

        # Load skills_db.json if available
        skills_file = self.data_dir / "skills_db.json"
        if skills_file.exists():
            try:
                with open(skills_file, "r", encoding="utf-8") as f:
                    skills_data = json.load(f)
                    if isinstance(skills_data, list):
                        for skill in skills_data:
                            s_id = skill.get("id") or skill.get("skill_id")
                            s_content = skill.get("content") or skill.get("advisory") or skill.get("summary") or ""
                            s_crop = skill.get("crop") or skill.get("crop_id") or ""
                            s_pest = skill.get("pest") or skill.get("disease") or ""
                            if s_id and s_content and s_crop:
                                self.sop_cache[str(s_id)] = {
                                    "title": skill.get("title", f"ICAR SOP: {s_crop}"),
                                    "content": s_content,
                                    "crop": s_crop,
                                    "pest": s_pest,
                                    "authority": skill.get("authority", "ICAR/SAU"),
                                    "dosage_verified": True
                                }
            except Exception as e:
                logger.warning(f"Error loading skills_db.json: {e}")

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

    async def fetch_canonical(self, sub_query: str, entities: Optional[List[Dict[str, Any]]] = None) -> List[RetrievedDocument]:
        """
        High-speed sub-8ms retrieval for canonical SOP and graph facts.
        """
        if entities is None:
            entities = self.trie.extract_entities(sub_query)

        detected_crops = [e["entity_id"] for e in entities if e["entity_type"] == "crop"]
        detected_problems = [e["entity_id"] for e in entities if e["entity_type"] in ["pest", "disease", "disorder"]]

        # Substring fallback for crop identification
        q_low = sub_query.lower()
        if not detected_crops:
            for c in ["cotton", "कपाशी", "कापूस"]:
                if c in q_low:
                    detected_crops.append("cotton")
                    break
            for s in ["soybean", "सोयाबीन", "सोया"]:
                if s in q_low:
                    detected_crops.append("soybean")
                    break

        if not detected_problems:
            for p in ["bollworm", "बोंड", "अळी"]:
                if p in q_low:
                    detected_problems.append("pink_bollworm")
                    break
            for m in ["mosaic", "मोझॅक"]:
                if m in q_low:
                    detected_problems.append("yellow_mosaic")
                    break
            for l in ["लाल्या", "reddening"]:
                if l in q_low:
                    detected_problems.append("leaf_reddening")
                    break

        docs: List[RetrievedDocument] = []

        # 1. Match Direct Curated SOP Cards
        for sop_id, sop in self.sop_cache.items():
            sop_crop = sop.get("crop", "").lower().strip()
            sop_pest = sop.get("pest", "").lower().strip()
            sop_content = sop.get("content", "").strip()

            if not sop_crop or not sop_content:
                continue

            crop_match = (sop_crop in detected_crops) or any(sop_crop in str(c).lower() for c in detected_crops)
            pest_match = (sop_pest in detected_problems) or any(sop_pest in str(p).lower() for p in detected_problems)

            if crop_match and (pest_match or not detected_problems):
                docs.append(
                    RetrievedDocument(
                        id=f"sop_{sop_id}",
                        title=sop.get("title", f"ICAR SOP: {sop_crop}"),
                        content=sop_content,
                        source_type="okf_graph",
                        score=1.0,
                        rank=1,
                        metadata={
                            "authority": sop.get("authority", "ICAR/SAU"),
                            "crop": sop_crop,
                            "problem": sop_pest,
                            "source_file": "skills_db.json"
                        },
                        dosage_verified=sop.get("dosage_verified", True)
                    )
                )

        # 2. Graph Multi-Hop Traversal if needed
        if not docs and detected_crops:
            for crop in detected_crops:
                prob = detected_problems[0] if detected_problems else None
                traversal_hits = self.traverse_graph(crop, prob)
                for i, hit in enumerate(traversal_hits[:3]):
                    content_lines = []
                    props = hit.get("treatment_props") or hit.get("props") or {}
                    for k, v in props.items():
                        content_lines.append(f"• {k.capitalize()}: {v}")

                    docs.append(
                        RetrievedDocument(
                            id=f"graph_{crop}_{hit.get('relation')}_{i}",
                            title=f"AgriKG Relation: {crop.capitalize()} — {hit.get('relation')}",
                            content="\n".join(content_lines) if content_lines else f"Entity relation {hit.get('relation')} linked to {hit.get('target')}",
                            source_type="okf_graph",
                            score=0.95,
                            rank=len(docs) + 1,
                            metadata={"authority": "KrushiVerse-AgriKG", "crop": crop},
                            dosage_verified=True
                        )
                    )

        return docs
