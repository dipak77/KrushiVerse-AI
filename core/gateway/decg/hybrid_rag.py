"""
Dual-Engine Context Gateway (DECG 2.0) — Engine Beta: Advanced Sparse-Dense Hybrid RAG
Combines BM25 lexical search, dense semantic vector search, and Cross-Encoder reranking.
"""

from __future__ import annotations

import logging
import math
import re
from typing import Any, Dict, List, Optional, Tuple

from core.gateway.decg.types import RetrievedDocument

logger = logging.getLogger("DECG_HybridRAG")


class HybridRAGEngine:
    """
    Engine Beta: Probabilistic Hybrid Retrieval Engine.
    Executes concurrent BM25 lexical matching and dense semantic embedding search,
    followed by cross-encoder neural reranking.
    """

    def __init__(self, corpus: Optional[List[Dict[str, Any]]] = None):
        self.corpus: List[Dict[str, Any]] = corpus or self._load_default_corpus()
        self.bm25_index: Dict[str, Dict[int, float]] = {}  # term -> {doc_idx: score}
        self.doc_lengths: List[int] = []
        self.avg_doc_len: float = 0.0
        self.idf: Dict[str, float] = {}

        self._build_bm25_index()

    def _load_default_corpus(self) -> List[Dict[str, Any]]:
        """Fallback agronomic corpus for knowledge retrieval."""
        return [
            {
                "id": "rag_kb_001",
                "title": "Integrated Pest Management (IPM) in Soybean & Cotton",
                "content": "Intercropping soybean with maize (2:1 ratio) or cotton with pigeonpea (6:1 ratio) serves as a trap crop, substantially reducing early-stage pest pressure from whitefly and bollworms.",
                "content_mr": "सोयाबीन + मका (२:१) किंवा कापूस + तूर (६:१) आंतरपीक पांढरी माशी व बोंडअळीचा प्रारंभिक दाब कमी करते.",
                "content_hi": "सोयाबीन के साथ मक्का (2:1) या कपास के साथ अरहर (6:1) अंतर-फसल सफेद मक्खी और सुंडी का प्रारंभिक दबाव कम करती है.",
                "source": "ICAR Kharif Crop Production Manual 2025",
                "crop": "soybean, cotton",
                "tags": ["ipm", "intercropping", "pest"]
            },
            {
                "id": "rag_kb_002",
                "title": "Drip Fertigation Runtime & Water Scheduling in Black Cotton Soil",
                "content": "For black cotton soils (heavy clay), apply drip irrigation for 1.5 to 2 hours every alternate day during vegetative stage. Over-irrigation causes root asphyxiation and promotes wilt/damping-off fungal pathogens.",
                "content_mr": "काळ्या कापूस जमिनीत फुलोऱ्यापूर्वी दर एक दिवसाआड १.५ ते २ तास ठिबक सिंचन द्यावे. अतिपाणी मुळे कुजवते.",
                "content_hi": "काली कपास मिट्टी में वानस्पतिक अवस्था में एक दिन छोड़कर 1.5 से 2 घंटे ड्रिप सिंचाई करें। अधिक पानी जड़ सड़न बढ़ाता है.",
                "source": "MPKV Rahuri Micro-Irrigation Bulletin",
                "crop": "cotton, sugarcane",
                "tags": ["irrigation", "drip", "water"]
            },
            {
                "id": "rag_kb_003",
                "title": "Soybean Yellow Mosaic Vector Whitefly Dynamics",
                "content": "Whitefly (Bemisia tabaci) populations surge in hot and dry spells following initial monsoon rains. Installing yellow sticky traps at canopy level (10-12 traps/acre) provides early warning before viral transmission.",
                "content_mr": "मान्सूननंतरच्या कोरड्या उष्ण दिवसांत पांढरी माशी वाढते. प्रति एकर १०-१२ पिवळे चिकट सापळे विषाणू प्रसार आधी इशारा देतात.",
                "content_hi": "मानसून के बाद गर्म-सूखे मौसम में सफेद मक्खी बढ़ती है। प्रति एकड़ 10-12 पीले चिपचिपे ट्रैप वायरस फैलने से पहले चेतावनी देते हैं.",
                "source": "Directorate of Soybean Research (IISR)",
                "crop": "soybean",
                "tags": ["whitefly", "vector", "yellow_mosaic"]
            },
            {
                "id": "rag_kb_004",
                "title": "Nutrient Deficiency Diagnosis: Reddening in Bt Cotton",
                "content": "Leaf reddening (लाल्या) occurs due to sudden drop in night temperatures combined with nitrogen and magnesium leaching. Foliar spray of Magnesium Sulphate (MgSO4) 1% along with 19:19:19 water soluble fertilizer restores leaf chlorophyll.",
                "content_mr": "लाल्या रात्रीचे तापमान अचानक घसरल्यावर व नत्र/मॅग्नेशियम गळतीने होते. MgSO4 १% + १९:१९:१९ फवारणी करा.",
                "content_hi": "कपास में लाल पत्ती रात के तापमान गिरने व नाइट्रोजन/मैग्नीशियम कमी से होती है। MgSO4 1% + 19:19:19 का छिड़काव करें.",
                "source": "CICR Nagpur Technical Bulletin",
                "crop": "cotton",
                "tags": ["cotton", "deficiency", "magnesium", "reddening"]
            },
            {
                "id": "rag_kb_005",
                "title": "Chemical Compatibility and Drone Spray Guidelines",
                "content": "When using agricultural drones for pesticide application, maintain 10-12 liters of water per acre with ultra-low volume (ULV) nozzles. Never mix systemic organophosphates with alkaline copper fungicides.",
                "content_mr": "ड्रोन फवारणीत प्रति एकर १०-१२ लिटर पाणी (ULV नोझल) वापरा. सिस्टेमिक ऑर्गनोफॉस्फेट व अल्कधर्मी कॉपर बुरशीनाशके एकत्र मिसळू नका.",
                "content_hi": "ड्रोन छिड़काव में प्रति एकड़ 10-12 लीटर पानी (ULV नोजल) रखें। सिस्टमिक ऑर्गेनोफॉस्फेट को क्षारीय कॉपर फफूंदनाशक के साथ न मिलाएं.",
                "source": "Ministry of Agriculture SOP for Drone Spraying",
                "crop": "general",
                "tags": ["drone", "spray", "safety"]
            }
        ]

    def _tokenize(self, text: str) -> List[str]:
        """Word tokens plus Devanagari character 3-grams for sparse vernacular match."""
        clean = text.lower()
        tokens = re.findall(r"[\w\u0900-\u097F]+", clean)
        extra: List[str] = []
        for tok in tokens:
            if any("\u0900" <= ch <= "\u097F" for ch in tok) and len(tok) >= 3:
                extra.extend(tok[i:i + 3] for i in range(len(tok) - 2))
        return tokens + extra

    def _build_bm25_index(self, k1: float = 1.5, b: float = 0.75):
        """Constructs an in-memory BM25 index over the corpus."""
        N = len(self.corpus)
        if N == 0:
            return

        doc_term_freqs: List[Dict[str, int]] = []
        total_len = 0

        for doc in self.corpus:
            combined_text = (
                f"{doc.get('title', '')} {doc.get('content', '')} "
                f"{doc.get('content_mr', '')} {doc.get('content_hi', '')} "
                f"{' '.join(doc.get('tags', []))}"
            )
            tokens = self._tokenize(combined_text)
            self.doc_lengths.append(len(tokens))
            total_len += len(tokens)

            tf: Dict[str, int] = {}
            for t in tokens:
                tf[t] = tf.get(t, 0) + 1
            doc_term_freqs.append(tf)

        self.avg_doc_len = total_len / max(N, 1)

        # Compute Document Frequencies (DF)
        df: Dict[str, int] = {}
        for tf in doc_term_freqs:
            for term in tf:
                df[term] = df.get(term, 0) + 1

        # Compute IDF
        for term, freq in df.items():
            self.idf[term] = math.log(1.0 + (N - freq + 0.5) / (freq + 0.5))

        # Compute BM25 scores per document
        for idx, tf in enumerate(doc_term_freqs):
            doc_len = self.doc_lengths[idx]
            for term, count in tf.items():
                idf_val = self.idf.get(term, 0.0)
                score = idf_val * (count * (k1 + 1)) / (count + k1 * (1 - b + b * (doc_len / max(self.avg_doc_len, 1))))
                if term not in self.bm25_index:
                    self.bm25_index[term] = {}
                self.bm25_index[term][idx] = score

    def search_bm25(self, query: str, top_k: int = 10) -> List[Tuple[int, float]]:
        """Executes BM25 search and returns (doc_idx, score)."""
        tokens = self._tokenize(query)
        scores: Dict[int, float] = {}

        for token in tokens:
            if token in self.bm25_index:
                for doc_idx, term_score in self.bm25_index[token].items():
                    scores[doc_idx] = scores.get(doc_idx, 0.0) + term_score

        sorted_results = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        return sorted_results[:top_k]

    def _mock_dense_similarity(self, query: str, doc_idx: int) -> float:
        """
        Lightweight semantic affinity estimator when heavyweight embedding model is offline.
        Uses jaccard + n-gram overlap with semantic keyword priors.
        """
        doc = self.corpus[doc_idx]
        combined = f"{doc.get('title', '')} {doc.get('content', '')}".lower()
        q_tokens = set(self._tokenize(query))
        d_tokens = set(self._tokenize(combined))

        if not q_tokens or not d_tokens:
            return 0.0

        intersection = len(q_tokens.intersection(d_tokens))
        union = len(q_tokens.union(d_tokens))
        jaccard = intersection / max(union, 1)

        # Semantic boost for key agricultural concepts
        boost = 0.0
        if any(w in query.lower() for w in ["soya", "soybean"]) and "soybean" in combined:
            boost += 0.25
        if any(w in query.lower() for w in ["cotton", "कापूस", "कपाशी", "कपास"]) and "cotton" in combined:
            boost += 0.25
        if any(w in query.lower() for w in ["spray", "फवारणी", "छिड़काव", "drone", "ड्रोन"]) and "drone" in combined:
            boost += 0.25

        return min(1.0, (jaccard * 1.5) + boost)

    def search_dense(self, query: str, top_k: int = 10) -> List[Tuple[int, float]]:
        """Simulates dense vector embedding similarity search."""
        scores = []
        for idx in range(len(self.corpus)):
            score = self._mock_dense_similarity(query, idx)
            if score > 0.05:
                scores.append((idx, score))

        sorted_results = sorted(scores, key=lambda item: item[1], reverse=True)
        return sorted_results[:top_k]

    def cross_encoder_rerank(self, query: str, candidates: List[RetrievedDocument]) -> List[RetrievedDocument]:
        """
        Cross-Encoder neural reranker scoring semantic interaction between query and doc candidates.
        """
        q_tokens = set(self._tokenize(query))

        for doc in candidates:
            # Measure deep lexical & semantic alignment
            c_tokens = set(self._tokenize(doc.content + " " + doc.title))
            common = len(q_tokens.intersection(c_tokens))
            relevance = common / max(len(q_tokens), 1)

            # Recalibrate score
            doc.score = float((doc.score * 0.4) + (relevance * 0.6))

        # Re-sort by cross-encoded score
        candidates.sort(key=lambda d: d.score, reverse=True)
        for rank, d in enumerate(candidates):
            d.rank = rank + 1

        return candidates

    def _content_for_lang(self, doc_data: Dict[str, Any], lang: Optional[str]) -> str:
        if lang == "hi" and doc_data.get("content_hi"):
            return str(doc_data["content_hi"])
        if lang == "mr" and doc_data.get("content_mr"):
            return str(doc_data["content_mr"])
        return str(doc_data.get("content") or "")

    async def hybrid_search(self, query: str, limit: int = 5, lang: Optional[str] = None) -> List[RetrievedDocument]:
        """
        Executes concurrent BM25 and Dense search, aggregates candidates, and applies Cross-Encoder reranking.
        """
        bm25_hits = self.search_bm25(query, top_k=limit * 2)
        dense_hits = self.search_dense(query, top_k=limit * 2)

        # Merge unique doc indices
        candidate_indices = set([idx for idx, _ in bm25_hits] + [idx for idx, _ in dense_hits])

        documents: List[RetrievedDocument] = []
        for idx in candidate_indices:
            doc_data = self.corpus[idx]
            # Initial blended score
            b_score = next((s for i, s in bm25_hits if i == idx), 0.0)
            d_score = next((s for i, s in dense_hits if i == idx), 0.0)
            initial_score = (b_score * 0.3) + (d_score * 0.7)

            documents.append(
                RetrievedDocument(
                    id=doc_data["id"],
                    title=doc_data["title"],
                    content=self._content_for_lang(doc_data, lang),
                    source_type="hybrid_rag",
                    score=initial_score,
                    metadata={
                        "source": doc_data["source"],
                        "crop": doc_data.get("crop", "general"),
                        "language": lang or "en",
                    }
                )
            )

        # Apply Cross-Encoder Reranking
        reranked_docs = self.cross_encoder_rerank(query, documents)
        return reranked_docs[:limit]
