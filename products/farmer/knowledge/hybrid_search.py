import re
from rank_bm25 import BM25Okapi

from products.farmer.config import settings
from products.farmer.knowledge.vector_store import SimpleVectorStore
from products.farmer.knowledge.dataset_loader import kb_loader
from products.farmer.knowledge.qdrant_store import create_dense_store
from products.farmer.knowledge.embeddings import embedding_provider


class HybridRAGSearch:
    """Hybrid Search: BM25 + sparse TF-IDF + dense embeddings (Qdrant/local) fused with RRF."""

    def __init__(self):
        self.docs = kb_loader.get_all_documents()
        self.vector_store = SimpleVectorStore()
        self.vector_store.build_index(self.docs)

        self.dense_store = None
        self.dense_enabled = settings.ENABLE_DENSE_RAG
        if self.dense_enabled:
            try:
                self.dense_store = create_dense_store()
                self.dense_store.build_index(self.docs)
            except Exception:
                self.dense_store = None

        self.corpus = [self._tokenize(doc["content"] + " " + doc["title"]) for doc in self.docs]
        self.bm25 = BM25Okapi(self.corpus) if self.corpus else None

    def backend_info(self) -> dict:
        dense_backend = None
        if self.dense_store is not None:
            dense_backend = getattr(self.dense_store, "backend", "dense")
        return {
            "bm25": bool(self.bm25),
            "sparse_tfidf": True,
            "dense_enabled": bool(self.dense_store),
            "dense_backend": dense_backend,
            "embedding": embedding_provider.info(),
            "document_count": len(self.docs),
        }

    def _tokenize(self, text: str) -> list[str]:
        from core.taxonomy.aliases import stem_mr_token

        norm = (text or "").translate(str.maketrans("०१२३४५६७८९", "0123456789")).lower()
        raw = re.findall(r"[\w\u0900-\u097F]+", norm)
        out: list[str] = []
        for t in raw:
            out.append(t)
            st = stem_mr_token(t)
            if st != t:
                out.append(st)
        return out

    def search_bm25(self, query: str, top_k: int = 5) -> list[dict]:
        if not self.bm25:
            return []
        tokens = self._tokenize(query)
        scores = self.bm25.get_scores(tokens)

        ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        results = []
        for idx in ranked_indices[:top_k]:
            if scores[idx] > 0:
                results.append({"score": float(scores[idx]), "doc": self.docs[idx], "origin": "bm25"})
        return results

    def search_vector(self, query: str, top_k: int = 5) -> list[dict]:
        hits = self.vector_store.search(query, top_k=top_k)
        for h in hits:
            h["origin"] = "sparse_tfidf"
        return hits

    def search_dense(self, query: str, top_k: int = 5) -> list[dict]:
        if not self.dense_store:
            return []
        return self.dense_store.search(query, top_k=top_k)

    def hybrid_search(self, query: str, top_k: int = 5, rrf_k: int = 60) -> list[dict]:
        """Combine BM25, sparse TF-IDF, and dense embedding search via RRF."""
        bm25_results = self.search_bm25(query, top_k=top_k * 2)
        vector_results = self.search_vector(query, top_k=top_k * 2)
        dense_results = self.search_dense(query, top_k=top_k * 2) if self.dense_enabled else []

        rrf_scores: dict[str, float] = {}
        doc_map: dict[str, dict] = {}
        origins: dict[str, list[str]] = {}

        def add_list(results: list[dict], weight: float = 1.0):
            for rank, res in enumerate(results):
                doc = res["doc"]
                doc_id = doc["id"]
                doc_map[doc_id] = doc
                origin = res.get("origin", "unknown")
                origins.setdefault(doc_id, [])
                if origin not in origins[doc_id]:
                    origins[doc_id].append(origin)
                rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + weight * (1.0 / (rrf_k + rank + 1))

        add_list(bm25_results, weight=1.0)
        add_list(vector_results, weight=1.0)
        # Dense semantic channel slightly higher weight when available
        add_list(dense_results, weight=1.15)

        # Smart crop & intent relevance boost
        from core.taxonomy.aliases import resolve_crops_smart

        q_low = query.lower()
        is_storage = any(k in q_low for k in ("साठवणूक", "चाळ", "storage", "क्युरिंग", "आर्द्रता"))
        is_market = (not is_storage) and any(k in q_low for k in ("price", "mandi", "market", "rate", "भाव", "दर", "बाजारभाव", "मंडी"))
        is_fertilizer = any(k in q_low for k in ("खत", "खते", "मात्रा", "कॅल्शियम", "युरिया", "यूरिया", "npk", "dap", "जिप्सम", "शेणखत", "सेंद्रिय पर्याय", "19:19:19", "fertilizer", "dosing", "नत्र", "माती परीक्षण"))
        is_scheme = any(k in q_low for k in ("योजना", "अनुदान", "सबसिडी", "पोर्टल", "शेततळे", "ड्रोन", "pmfby", "विमा", "प्रीमियम", "apeda", "निर्यात", "नोंदणी", "subsidy", "scheme", "export"))
        is_irrigation = any(k in q_low for k in ("पाणी", "सिंचन", "ठिबक", "irrigation", "drip", "फुलोरा", "चिकण माती"))
        is_disease = any(k in q_low for k in ("रोग", "कीड", "अळी", "भुंगा", "माशी", "तेल्या", "कंद कुज", "मान मोड्या", "सापळा", "निंबोळी", "hanpv", "ट्रायकोडर्मा", "स्ट्रेप्टोसायक्लीन", "बोर्डो", "disease", "pest", "necrosis", "beetle", "तुडतुडे"))

        detected_query_crops = resolve_crops_smart(query)
        q_crops_low = [c.lower() for c in detected_query_crops] if detected_query_crops else []

        for doc_id, score in list(rrf_scores.items()):
            doc = doc_map[doc_id]
            d_crop = (doc.get("crop") or "").lower()
            d_title = (doc.get("title") or "").lower()
            d_cat = (doc.get("category") or "").lower()

            # Skip all checklist stage docs and generic open-source catalog stubs unless scheme/web asked
            if "checklist" in d_title or "checklist" in doc_id.lower():
                rrf_scores[doc_id] = 0.0
                continue

            doc_text = f"{d_title} {d_crop}"
            doc_crops = [c.lower() for c in resolve_crops_smart(doc_text)]

            # Crop matching boost/penalty (government schemes & soil test policies span multiple crops)
            if q_crops_low and not (is_scheme and ("scheme" in d_cat or "pmfby" in d_title or "apeda" in d_title)):
                if any(qc in doc_crops or qc in doc_text for qc in q_crops_low):
                    score *= 2.2
                elif doc_crops and not any(qc in doc_crops for qc in q_crops_low):
                    score *= 0.08

            # Title-token lexical overlap boost (classic IR signal: specific entity/scheme names in title win)
            q_toks = set(self._tokenize(query))
            t_toks = set(self._tokenize(f"{d_title} {doc.get('content', '')[:160]}"))
            rare_hits = [tok for tok in (q_toks & t_toks) if len(tok) >= 3 and tok not in ("crop", "guide", "scheme", "government", "disease", "pest", "advisory", "management", "योजना", "अनुदान", "टक्के", "फायदा", "उपाय", "किती", "कशी", "कसे", "पिकात", "पिकावर", "पिकाला", "साठी", "आहे", "काढा", "बागेसाठी", "रोगावर", "प्रमाणात")]
            if rare_hits:
                score *= (1.0 + 0.45 * min(len(rare_hits), 4))

            # Intent category boost
            if is_scheme and ("scheme" in d_cat or "government scheme" in d_title or "apeda" in d_title or "pmfby" in d_title):
                score *= 6.5
            elif is_market and ("mandi price" in d_title or "apmc" in d_title or "market" in d_cat):
                score *= 5.0
            elif is_irrigation and ("irrigation" in d_cat or "irrigation" in d_title or "सिंचन" in d_title or "पाणी" in d_title):
                score *= 4.5
            elif is_fertilizer and ("fertilizer" in d_cat or "soil" in d_cat or "fertilizer" in d_title or "खत" in d_title or "urea" in d_title or "gypsum" in d_title or "जिप्सम" in d_title):
                score *= 4.8
            elif is_disease and ("disease" in d_cat or "disease" in d_title or "pest" in d_title or "bordeaux" in d_title or "sticky trap" in d_title or "canopy" in d_title):
                score *= 3.2
            elif is_storage and ("storage" in d_title or "साठवणूक" in d_title or "चाळ" in d_title):
                score *= 5.5
            elif d_cat in ("advisory", "crop", "disease", "fertilizer", "irrigation"):
                score *= 1.4

            rrf_scores[doc_id] = score

        sorted_docs = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)

        final_results = []
        for doc_id, score in sorted_docs[:top_k]:
            if score > 0.0:
                final_results.append({
                    "rrf_score": score,
                    "doc": doc_map[doc_id],
                    "origins": origins.get(doc_id, []),
                })

        return final_results

    def rebuild(self, force_dense: bool = False):
        self.docs = kb_loader.get_all_documents()
        self.vector_store.build_index(self.docs)
        self.corpus = [self._tokenize(doc["content"] + " " + doc["title"]) for doc in self.docs]
        self.bm25 = BM25Okapi(self.corpus) if self.corpus else None
        if self.dense_enabled:
            if self.dense_store is None:
                self.dense_store = create_dense_store()
            self.dense_store.build_index(self.docs, force=force_dense)


hybrid_retriever = HybridRAGSearch()
