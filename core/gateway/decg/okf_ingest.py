"""
Dual-Engine Context Gateway (DECG 2.0) — OKF Graph Dataset Ingestion & Compiler
Parses Markdown+YAML SOP files, validates agronomic safety, and compiles the AgriKG Knowledge Graph.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.gateway.decg.okf_schema import ChemicalTreatment, OKFDocument, OKFQualityValidator

logger = logging.getLogger("OKF_Ingestion")


class OKFGraphCompiler:
    """
    Compiler that synchronizes canonical OKF Markdown files in `data/okf_registry/`
    into compiled Knowledge Graph nodes, edges, and streaming triples.
    """

    def __init__(self, repo_root: Optional[Path] = None):
        self.repo_root = repo_root or Path(__file__).resolve().parents[3]
        self.okf_registry_dir = self.repo_root / "data" / "okf_registry"
        self.kg_dir = self.repo_root / "data" / "kg"
        self.okf_registry_dir.mkdir(parents=True, exist_ok=True)
        self.kg_dir.mkdir(parents=True, exist_ok=True)

        self.documents: List[OKFDocument] = []
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.edges: List[Dict[str, Any]] = []
        self.triples: List[Dict[str, Any]] = []

    def parse_markdown_file(self, file_path: Path) -> Optional[OKFDocument]:
        """Parses a pure Markdown file with YAML-style frontmatter."""
        try:
            content = file_path.read_text(encoding="utf-8")
        except Exception as e:
            logger.error(f"Failed to read {file_path}: {e}")
            return None

        # Parse YAML frontmatter between --- and ---
        fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", content, re.DOTALL)
        if not fm_match:
            logger.warning(f"File {file_path.name} does not contain valid YAML frontmatter delimiters (---).")
            return None

        fm_text = fm_match.group(1)
        body_text = fm_match.group(2).strip()

        # Simple robust YAML parser for key-values and lists
        doc_dict: Dict[str, Any] = {}
        current_list_key = None
        current_item: Dict[str, Any] = {}

        for line in fm_text.splitlines():
            line_str = line.strip()
            if not line_str or line_str.startswith("#"):
                continue

            if ":" in line_str and not line_str.startswith("-"):
                current_list_key = None
                k, v = line_str.split(":", 1)
                k = k.strip()
                v = v.strip().strip('"\'')
                if v:
                    doc_dict[k] = v
                else:
                    current_list_key = k
                    doc_dict[k] = []
            elif line_str.startswith("-") and current_list_key:
                val = line_str.lstrip("- ").strip().strip('"\'')
                doc_dict[current_list_key].append(val)

        # Extract multilingual body sections if separated by ## headers
        body_mr = ""
        body_hi = ""
        body_en = ""

        # Level-2 language banners only; do not stop at ### subsection headings.
        mr_match = re.search(r"##\s*Marathi[^\n]*\n(.*?)(?=\n##[^#]|\Z)", body_text, re.DOTALL | re.IGNORECASE)
        hi_match = re.search(r"##\s*Hindi[^\n]*\n(.*?)(?=\n##[^#]|\Z)", body_text, re.DOTALL | re.IGNORECASE)
        en_match = re.search(r"##\s*English[^\n]*\n(.*?)(?=\n##[^#]|\Z)", body_text, re.DOTALL | re.IGNORECASE)

        if mr_match:
            body_mr = mr_match.group(1).strip()
        if hi_match:
            body_hi = hi_match.group(1).strip()
        if en_match:
            body_en = en_match.group(1).strip()

        if not body_mr and not body_hi and not body_en:
            logger.warning(
                f"{file_path.name}: missing ## Marathi / ## Hindi / ## English sections; "
                "bodies left empty so the quality gate can fail closed."
            )

        doc_id = doc_dict.get("id", file_path.stem)
        doc = OKFDocument(
            id=doc_id,
            title=doc_dict.get("title", file_path.stem),
            title_mr=doc_dict.get("title_mr", doc_dict.get("title", file_path.stem)),
            title_hi=doc_dict.get("title_hi", doc_dict.get("title", file_path.stem)),
            crop_id=doc_dict.get("crop_id", "crop_general"),
            crop_name_en=doc_dict.get("crop_name_en", "Crop"),
            crop_name_mr=doc_dict.get("crop_name_mr", "पीक"),
            crop_name_hi=doc_dict.get("crop_name_hi", doc_dict.get("crop_name_mr", "फसल")),
            domain=doc_dict.get("domain", "crop_protection"),
            target_problem_id=doc_dict.get("target_problem_id"),
            target_problem_en=doc_dict.get("target_problem_en"),
            target_problem_mr=doc_dict.get("target_problem_mr"),
            target_problem_hi=doc_dict.get("target_problem_hi", doc_dict.get("target_problem_mr")),
            problem_type=doc_dict.get("problem_type", "pest"),
            body_mr=body_mr,
            body_hi=body_hi,
            body_en=body_en,
            authority=doc_dict.get("authority", "ICAR / State Agricultural Universities"),
            source_doc=doc_dict.get("source_doc", "Package of Practices (PoP)"),
            version=doc_dict.get("version", "2026.1"),
            effective_date=doc_dict.get("effective_date", "2026-06-01")
        )

        # Extract treatments if defined
        if "treatment_chemical" in doc_dict and "treatment_dosage" in doc_dict:
            doc.treatments.append(
                ChemicalTreatment(
                    chemical_name=doc_dict["treatment_chemical"],
                    chemical_name_mr=doc_dict.get("treatment_chemical_mr", doc_dict["treatment_chemical"]),
                    chemical_name_hi=doc_dict.get("treatment_chemical_hi", doc_dict.get("treatment_chemical_mr", doc_dict["treatment_chemical"])),
                    dosage=doc_dict["treatment_dosage"],
                    dosage_per_10l=doc_dict.get("treatment_dosage_10l", doc_dict["treatment_dosage"]),
                    phi_days=int(doc_dict.get("treatment_phi", 14)) if doc_dict.get("treatment_phi") else None
                )
            )

        return doc

    def load_and_validate_registry(self) -> Tuple[List[OKFDocument], List[str]]:
        """Loads all Markdown SOPs from data/okf_registry/ and runs quality checks."""
        self.documents = []
        all_errors = []

        md_files = list(self.okf_registry_dir.glob("*.md"))
        for f in md_files:
            doc = self.parse_markdown_file(f)
            if doc:
                errors = OKFQualityValidator.validate_document(doc)
                if errors:
                    all_errors.extend(errors)
                    logger.error(f"Validation failed for {f.name}: {errors}")
                else:
                    self.documents.append(doc)

        logger.info(f"Loaded {len(self.documents)} valid OKF documents ({len(all_errors)} errors).")
        return self.documents, all_errors

    def _read_json(self, path: Path) -> Any:
        raw = path.read_text(encoding="utf-8")
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"{path.name} is invalid JSON at line {exc.lineno} col {exc.colno}: {exc.msg}"
            ) from exc

    def _load_existing_graph(self) -> None:
        """Keep the Phase-5 AgriKG (5k+ nodes) and overlay OKF cards. Never replace the whole file."""
        nodes_file = self.kg_dir / "kg_v3_nodes.json"
        edges_file = self.kg_dir / "kg_v3_edges.json"
        triples_file = self.kg_dir / "graph_triples.jsonl"

        if nodes_file.exists():
            data = self._read_json(nodes_file)
            nodes_list = data.get("nodes", []) if isinstance(data, dict) else data
            if isinstance(nodes_list, list):
                for node in nodes_list:
                    if isinstance(node, dict) and node.get("id"):
                        self.nodes[str(node["id"])] = node

        if edges_file.exists():
            data = self._read_json(edges_file)
            edges_list = data.get("edges", []) if isinstance(data, dict) else data
            if isinstance(edges_list, list):
                for edge in edges_list:
                    if isinstance(edge, dict) and edge.get("source") and edge.get("target"):
                        self.edges.append(edge)

        if triples_file.exists():
            for line in triples_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    triple = json.loads(line)
                except json.JSONDecodeError:
                    logger.warning("Skipping invalid triple in %s", triples_file.name)
                    continue
                if isinstance(triple, dict):
                    self.triples.append(triple)

    @staticmethod
    def _edge_key(edge: Dict[str, Any]) -> Tuple[str, str, str]:
        return (str(edge.get("source", "")), str(edge.get("predicate", "")), str(edge.get("target", "")))

    def _upsert_node(self, node: Dict[str, Any]) -> None:
        node_id = str(node["id"])
        existing = self.nodes.get(node_id)
        if not existing:
            self.nodes[node_id] = node
            return
        merged = dict(existing)
        merged.update({k: v for k, v in node.items() if k != "props"})
        props = dict(existing.get("props") or {})
        props.update({k: v for k, v in (node.get("props") or {}).items() if v not in (None, "")})
        merged["props"] = props
        self.nodes[node_id] = merged

    def _append_edge(self, edge: Dict[str, Any]) -> None:
        key = self._edge_key(edge)
        if any(self._edge_key(existing) == key for existing in self.edges):
            return
        self.edges.append(edge)

    def compile_graph(self) -> Tuple[int, int, int]:
        """
        Overlay validated OKF documents onto AgriKG v3.
        Writes JSON via json.dump so the nodes/edges files cannot emit a missing comma.
        """
        self.nodes = {}
        self.edges = []
        self.triples = []
        self._load_existing_graph()
        existing_triple_keys = {
            (t.get("subject"), t.get("predicate"), t.get("object"))
            for t in self.triples
            if isinstance(t, dict)
        }

        for doc in self.documents:
            # 1. Add Crop Node
            crop_id = doc.crop_id
            self._upsert_node({
                "id": crop_id,
                "label": doc.crop_name_en,
                "type": "Crop",
                "props": {
                    "name_en": doc.crop_name_en,
                    "name_mr": doc.crop_name_mr,
                    "name_hi": doc.crop_name_hi,
                }
            })

            # 2. Add SOP Document Node
            sop_node_id = f"sop_{doc.id}"
            self._upsert_node({
                "id": sop_node_id,
                "label": doc.title,
                "type": "SOP_Document",
                "props": {
                    "title_en": doc.title,
                    "title_mr": doc.title_mr,
                    "title_hi": doc.title_hi,
                    "authority": doc.authority,
                    "version": doc.version,
                    "effective_date": doc.effective_date
                }
            })
            self._append_edge({
                "source": crop_id,
                "predicate": "GOVERNED_BY",
                "target": sop_node_id,
                "props": {"source_doc": doc.source_doc}
            })

            # 3. Add Problem (Pest/Disease) Node & Relation
            if doc.target_problem_id:
                prob_id = doc.target_problem_id
                self._upsert_node({
                    "id": prob_id,
                    "label": doc.target_problem_en or prob_id,
                    "type": (doc.problem_type or "pest").capitalize(),
                    "props": {
                        "name_en": doc.target_problem_en or "",
                        "name_mr": doc.target_problem_mr or "",
                        "name_hi": doc.target_problem_hi or "",
                    }
                })
                self._append_edge({
                    "source": crop_id,
                    "predicate": "SUFFER_FROM",
                    "target": prob_id,
                    "props": {"symptoms_mr": doc.symptoms_mr}
                })

                # 4. Add Treatments
                for idx, tr in enumerate(doc.treatments):
                    chem_id = f"chem_{re.sub(r'[^a-zA-Z0-9]', '_', tr.chemical_name).lower()}"
                    self._upsert_node({
                        "id": chem_id,
                        "label": tr.chemical_name,
                        "type": "Agrochemical",
                        "props": {
                            "name_en": tr.chemical_name,
                            "name_mr": tr.chemical_name_mr,
                            "name_hi": tr.chemical_name_hi,
                            "cibrc_approved": tr.cibrc_approved
                        }
                    })
                    self._append_edge({
                        "source": prob_id,
                        "predicate": "TREATED_BY",
                        "target": chem_id,
                        "props": {
                            "dosage": tr.dosage,
                            "dosage_10l": tr.dosage_per_10l,
                            "phi_days": tr.phi_days,
                            "safety_ppe": tr.safety_ppe
                        }
                    })

                    triple = {
                        "subject": prob_id,
                        "predicate": "TREATED_BY",
                        "object": chem_id,
                        "dosage": tr.dosage,
                        "authority": doc.authority
                    }
                    tkey = (triple["subject"], triple["predicate"], triple["object"])
                    if tkey not in existing_triple_keys:
                        existing_triple_keys.add(tkey)
                        self.triples.append(triple)

        # Save Compiled JSON Artifacts
        nodes_file = self.kg_dir / "kg_v3_nodes.json"
        edges_file = self.kg_dir / "kg_v3_edges.json"
        triples_file = self.kg_dir / "graph_triples.jsonl"

        payload_nodes = {"total_nodes": len(self.nodes), "nodes": list(self.nodes.values())}
        payload_edges = {"total_edges": len(self.edges), "edges": self.edges}
        nodes_file.write_text(json.dumps(payload_nodes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        edges_file.write_text(json.dumps(payload_edges, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        triples_file.write_text(
            "".join(json.dumps(tr, ensure_ascii=False) + "\n" for tr in self.triples),
            encoding="utf-8",
        )

        logger.info(f"Compiled OKF Graph: {len(self.nodes)} nodes, {len(self.edges)} edges, {len(self.triples)} triples.")
        return len(self.nodes), len(self.edges), len(self.triples)
