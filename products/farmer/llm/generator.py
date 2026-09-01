from __future__ import annotations

from typing import Any

from products.farmer.config import settings


class MarathiResponseSynthesizer:
    """Generates localized agricultural responses in Marathi and English.

    Sprint 16: optional Mini LLM synthesizer behind USE_MINI_LLM (default off).
    """

    MARATHI_TEMPLATES = {
        "greeting": "नमस्कार शेतकरी मित्र! AI कृषी मित्र प्रणालीमध्ये आपले स्वागत आहे.",
        "weather_prefix": "🌧️ **हवामान अंदाज व सल्ला:**",
        "crop_prefix": "🌱 **पीक नियोजन सल्ला:**",
        "disease_prefix": "🔬 **रोग व कीड निदान सल्ले:**",
        "market_prefix": "📈 **बाजारभाव माहिती:**",
        "soil_prefix": "🧪 **माती आरोग्य व खत व्यवस्थापन:**",
        "gov_prefix": "🏛️ **शासकीय योजना माहिती:**",
        "rag_prefix": "📚 **मल्टी-सोर्स ज्ञानाधार (RAG + Web + Tools):**",
        "footer": "\n---\n*कृषी विज्ञान केंद्र, ICAR, खुले शासकीय स्रोत, व वेब/टूल-आधारित RAG वर आधारित AI कृषी मित्र सल्ला. फवारणी/खते स्थानिक तज्ञ तपासून घ्या.*"
    }

    def __init__(self) -> None:
        self.last_meta: dict[str, Any] = {"synthesizer": "template"}

    def synthesize(
        self,
        plan_summary: str,
        agent_outputs: dict,
        language: str = "mr",
        rag_context: str | None = None,
        citations: list | None = None,
        *,
        query: str | None = None,
        crop: str | None = None,
        location: str = "Pune",
        enable_web: bool | None = None,
        use_mini: bool | None = None,
        use_local_llm: bool | None = None,
    ) -> str:
        """Synthesize specialized agent outputs into a unified response.

        Supports local KrushiVerse-AI LLM (v2-12M-fixed) synthesis and automatic
        failover when online LLM API calls fail or are unconfigured.
        """
        # Explicit client override wins: use_local_llm=False must disable the neural
        # path even when settings.USE_MINI_LLM is true (P5 fix). Fall back to
        # use_mini, then to the global setting, in that precedence order.
        if use_local_llm is not None:
            use_local = bool(use_local_llm)
        elif use_mini is not None:
            use_local = bool(use_mini)
        else:
            use_local = bool(settings.USE_MINI_LLM)

        # Attempt synthesis with local KrushiVerse-AI model only when enabled
        if use_local and (query or plan_summary):
            try:
                from products.farmer.llm.mini_bridge import synthesize_with_mini

                answer, meta = synthesize_with_mini(
                    query or plan_summary,
                    plan_summary=plan_summary,
                    agent_outputs=agent_outputs or {},
                    language=language,
                    crop=crop,
                    location=location,
                    enable_web=enable_web,
                    citations=citations,
                )
                if answer and answer.strip():
                    meta["synthesizer"] = "local_krushiverse_llm"
                    meta.setdefault(
                        "model_variant",
                        (meta.get("mini") or {}).get("model_variant") or "kv-agri-18m@production",
                    )
                    self.last_meta = meta
                    return answer
            except Exception as e:
                self.last_meta = {"synthesizer": "template_fallback", "mini_error": str(e)}

        # Fallback template-based synthesis with complete citations
        self.last_meta = self.last_meta or {"synthesizer": "template", "use_mini_llm": False}

        lang = language.lower()
        if lang in ("mr", "marathi"):
            text = self._synthesize_marathi(plan_summary, agent_outputs, citations=citations)
        elif lang in ("hi", "hindi"):
            text = self._synthesize_hindi(plan_summary, agent_outputs, citations=citations)
        else:
            text = self._synthesize_english(plan_summary, agent_outputs, citations=citations)
        # Phase 7-D02: ensure safety footer even on template path
        try:
            from products.farmer.services.response_contract import ensure_safety_footer

            text = ensure_safety_footer(text, language=language)
        except Exception:
            pass
        self.last_meta = {
            **(self.last_meta if isinstance(self.last_meta, dict) else {}),
            "synthesizer": self.last_meta.get("synthesizer") if isinstance(self.last_meta, dict) else "template",
            "safety_footer": True,
        }
        return text

    def _format_citations(self, citations: list | None, language: str = "en") -> str:
        if not citations:
            return ""
        lines = []
        title = "**स्रोत / Sources:**" if language in ("mr", "hi", "marathi", "hindi") else "**Sources:**"
        lines.append(title)
        for i, c in enumerate(citations[:6], 1):
            url = c.get("url") or ""
            origin = c.get("origin") or ""
            src = c.get("source") or ""
            name = c.get("title") or src or origin
            if url:
                lines.append(f"{i}. {name} — {origin}/{src} ({url})")
            else:
                lines.append(f"{i}. {name} — {origin}/{src}")
        return "\n".join(lines)

    def _rag_summary_block(self, agent_outputs: dict, language: str = "en") -> str:
        return ""

    def _synthesize_marathi(self, plan_summary: str, agent_outputs: dict, citations: list | None = None) -> str:
        parts = [f"### 🩺 **{plan_summary}**\n"]

        if "disease" in agent_outputs:
            d = agent_outputs["disease"]
            parts.append(f"{self.MARATHI_TEMPLATES['disease_prefix']}")
            parts.append(f"- **निदान/कीड:** {d.get('disease_identified_mr', d.get('disease_identified_en'))} ({d.get('detected_crop')})")
            parts.append(f"- **लक्षणे:** {d.get('symptoms_mr', d.get('symptoms_en'))}")
            # Guard: V2 pipeline may return None treatment blocks — never crash, never render None
            org_block = d.get("organic_treatment") or {}
            org = org_block.get("mr") or org_block.get("en")
            if org:
                # MWF Phase 4: never rewrite treatments to a hardcoded chemical recipe
                parts.append(f"- 🌿 **सेंद्रिय उपाय:** {org}")
            chem_block = d.get("chemical_treatment") or {}
            chem = chem_block.get("mr") or chem_block.get("en") if isinstance(chem_block, dict) else chem_block
            if chem:
                parts.append(f"- 🧪 **रासायनिक उपाय:** {chem}")
                parts.append(
                    "- ⚠️ **सुरक्षा:** मात्रा/PPE/PHI स्थानिक कृषी तज्ञ किंवा लेबलनुसार तपासा; "
                    "ही प्रणाली सामान्य मार्गदर्शन देते, वैयक्तिक प्रिस्क्रिप्शन नाही."
                )
            parts.append("")

        if "weather" in agent_outputs:
            w = agent_outputs["weather"]
            parts.append(f"{self.MARATHI_TEMPLATES['weather_prefix']}")
            parts.append(f"- **ठिकाण:** {w.get('location', 'महाराष्ट्र')}")
            parts.append(f"- **तापमान:** {w.get('temperature_c')}°C | **आर्द्रता:** {w.get('relative_humidity_pct')}% | **पाऊस:** {w.get('rainfall_mm_24h')} मिमी")
            if w.get("weather_alerts"):
                for alert in w["weather_alerts"]:
                    parts.append(f"  ⚠️ *{alert}*")
            parts.append("")

        if "soil" in agent_outputs or "fertilizer" in agent_outputs:
            parts.append(f"{self.MARATHI_TEMPLATES['soil_prefix']}")
            if "soil" in agent_outputs:
                s = agent_outputs["soil"]
                parts.append(f"- {s.get('summary_mr', 'माती चाचणीनुसार खताचे योग्य प्रमाण वापरणे आवश्यक आहे.')}")
            if "fertilizer" in agent_outputs:
                f = agent_outputs["fertilizer"]
                if "application_schedule_mr" in f:
                    parts.append(f"- **मात्रा:** {f['application_schedule_mr']}")
            parts.append("")

        if "market" in agent_outputs:
            m = agent_outputs["market"]
            parts.append(f"{self.MARATHI_TEMPLATES['market_prefix']}")
            if "average_modal_price_rs_quintal" in m:
                parts.append(f"- **सरासरी बाजारभाव:** ₹{m['average_modal_price_rs_quintal']} / क्विंटल (उच्चतम: ₹{m.get('highest_market_price_rs_quintal')})")
            elif isinstance(m, list) and len(m) > 0:
                item = m[0]
                parts.append(f"- **मंडी:** {item.get('mandi')} | **दर:** ₹{item.get('modal_price_rs_quintal')} / क्विंटल ({item.get('trend', 'स्थिर')})")
            parts.append("")

        if "government" in agent_outputs:
            g = agent_outputs["government"]
            parts.append(f"{self.MARATHI_TEMPLATES['gov_prefix']}")
            if isinstance(g, list):
                for sch in g[:2]:
                    parts.append(f"- **{sch.get('name_mr', sch.get('name_en'))}:** {sch.get('benefits_mr', sch.get('benefits_en'))}")
            parts.append("")

        cite_srcs = citations or (agent_outputs.get("advanced_rag") or {}).get("citations") or []
        cite = self._format_citations(cite_srcs[:2], language="mr")
        if cite:
            parts.append(cite)
            parts.append("")

        parts.append("⚠️ **सुरक्षा सल्ला:** लेबल डोस पाळा, पीपीई किट (मास्क, हँडग्लोव्हज) वापरा, औषध डोस दुप्पट करू नका.")
        return "\n".join(parts)

    def _synthesize_hindi(self, plan_summary: str, agent_outputs: dict, citations: list | None = None) -> str:
        parts = [f"### 🩺 **{plan_summary}**\n"]
        if "disease" in agent_outputs:
            d = agent_outputs["disease"]
            parts.append("🔬 **रोग व कीट निदान:**")
            parts.append(
                f"- **निदान/कीट:** {d.get('disease_identified_hi', d.get('disease_identified_mr', d.get('disease_identified_en')))} ({d.get('detected_crop')})"
            )
            org_block = d.get("organic_treatment") or {}
            org = org_block.get("hi") or org_block.get("mr") or org_block.get("en")
            if org:
                parts.append(f"- 🌿 **जैविक उपाय:** {org}")
            chem_block = d.get("chemical_treatment") or {}
            chem = chem_block.get("hi") or chem_block.get("mr") or chem_block.get("en") if isinstance(chem_block, dict) else chem_block
            if chem:
                parts.append(f"- 🧪 **रासायनिक उपाय:** {chem}")
                parts.append("- ⚠️ **सुरक्षा:** मात्रा/PPE/PHI स्थानीय कृषि विशेषज्ञ या लेबल से जाँचें।")
            parts.append("")
        cite_srcs = citations or (agent_outputs.get("advanced_rag") or {}).get("citations") or []
        cite = self._format_citations(cite_srcs[:2], language="hi")
        if cite:
            parts.append(cite)
            parts.append("")
        parts.append("⚠️ **सुरक्षा सलाह:** लेबल डोज पाएँ, PPE पहनें, दवा की मात्रा दोगुनी न करें।")
        return "\n".join(parts)

    def _synthesize_english(self, plan_summary: str, agent_outputs: dict, citations: list | None = None) -> str:
        parts = ["Greetings! Welcome to AI Krushi Mitra Agriculture Platform.", f"\n**Plan Summary:** {plan_summary}\n"]

        rag_block = self._rag_summary_block(agent_outputs, language="en")
        if rag_block:
            parts.append(rag_block)
            parts.append("")

        for key, val in agent_outputs.items():
            if key == "advanced_rag":
                continue
            parts.append(f"### {key.capitalize()} Advisory")
            # Prefer human-readable summaries over raw dumps when possible
            if isinstance(val, dict):
                summary_keys = ("summary_mr", "summary_en", "guidance_mr", "guidance_en", "message")
                shown = False
                for sk in summary_keys:
                    if val.get(sk):
                        parts.append(str(val[sk]))
                        shown = True
                        break
                if not shown:
                    # Compact key highlights
                    for k, v in list(val.items())[:8]:
                        if k in ("agent", "raw", "records") or isinstance(v, (list, dict)) and k not in (
                            "recommended_fertilizer_bags",
                            "net_nutrient_requirement_kg",
                            "extracted_parameters",
                            "evaluations",
                            "organic_treatment",
                            "chemical_treatment",
                        ):
                            if isinstance(v, (list, dict)) and k not in (
                                "recommended_fertilizer_bags",
                                "net_nutrient_requirement_kg",
                                "extracted_parameters",
                                "evaluations",
                                "organic_treatment",
                                "chemical_treatment",
                            ):
                                continue
                        parts.append(f"- **{k}:** {v}")
            else:
                parts.append(str(val))
            parts.append("")

        cite = self._format_citations(citations or (agent_outputs.get("advanced_rag") or {}).get("citations"), language="en")
        if cite:
            parts.append(cite)

        return "\n".join(parts)

response_synthesizer = MarathiResponseSynthesizer()
