from __future__ import annotations

from typing import Any
import contextvars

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
        "finance_prefix": "💰 **कृषी वित्त व कर्ज सहाय्य:**",
        "rag_prefix": "📚 **मल्टी-सोर्स ज्ञानाधार (RAG + Web + Tools):**",
        "footer": "\n---\n*कृषी विज्ञान केंद्र, ICAR, खुले शासकीय स्रोत, व वेब/टूल-आधारित RAG वर आधारित AI कृषी मित्र सल्ला. फवारणी/खते स्थानिक तज्ञ तपासून घ्या.*",
    }

    HINDI_TEMPLATES = {
        "greeting": "नमस्कार किसान भाई! AI कृषि मित्र प्रणाली में आपका स्वागत है।",
        "weather_prefix": "🌧️ **मौसम पूर्वानुमान व सलाह:**",
        "crop_prefix": "🌱 **फसल नियोजन सलाह:**",
        "disease_prefix": "🔬 **रोग व कीट निदान सलाह:**",
        "market_prefix": "📈 **मंडी भाव जानकारी:**",
        "soil_prefix": "🧪 **मृदा स्वास्थ्य एवं उर्वरक प्रबंधन:**",
        "gov_prefix": "🏛️ **सरकारी योजना जानकारी:**",
        "finance_prefix": "💰 **कृषि वित्त व ऋण सहायता:**",
        "rag_prefix": "📚 **ज्ञान स्रोत (RAG + Web + Tools):**",
        "footer": "\n---\n*कृषि विज्ञान केंद्र, ICAR, सरकारी स्रोत व RAG आधारित AI कृषि मित्र सलाह। छिड़काव/उर्वरक स्थानीय विशेषज्ञ से जांच लें।*",
    }

    _meta_var: contextvars.ContextVar[dict[str, Any]] = contextvars.ContextVar(
        "marathi_synthesizer_meta", default={"synthesizer": "template"}
    )

    def __init__(self) -> None:
        self._default_meta: dict[str, Any] = {"synthesizer": "template"}

    @property
    def last_meta(self) -> dict[str, Any]:
        return self._meta_var.get()

    @last_meta.setter
    def last_meta(self, value: dict[str, Any]) -> None:
        self._meta_var.set(value)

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
        from core.inference.language_policy import resolve_response_language, language_matches
        language = resolve_response_language(query or plan_summary, language)
        self.last_meta = {}  # Metadata is per synthesis, including sequential turns.
        # path even when settings.USE_MINI_LLM is true (P5 fix). Fall back to
        # use_mini, then to the global setting, in that precedence order.
        if use_local_llm is not None:
            use_local = bool(use_local_llm)
        elif use_mini is not None:
            use_local = bool(use_mini)
        else:
            use_local = bool(settings.USE_MINI_LLM)

        # Market rates with APMC data require exact numbers and tables, not mini LLM hallucinations
        is_pure_market = isinstance(agent_outputs, dict) and "market" in agent_outputs and not any(k in agent_outputs for k in ("disease", "vision"))

        # Attempt synthesis with local KrushiVerse-AI model only when enabled
        if use_local and not is_pure_market and (query or plan_summary):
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
                    rag_context=rag_context,
                )
                if answer and answer.strip() and language_matches(answer, language):
                    # If market data is present, require that mini actually rendered price data
                    if isinstance(agent_outputs, dict) and "market" in agent_outputs:
                        m_data = agent_outputs["market"]
                        has_records = bool(isinstance(m_data, dict) and (m_data.get("records") or m_data.get("summaries")))
                        if has_records and ("₹" not in answer and "|" not in answer):
                            answer = None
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

        # Check if query is about varieties / drought / research findings / seeds
        q_text = (query or plan_summary or "").lower()
        is_variety_drought = any(k in q_text for k in (
            "variety", "varieties", "hybrid", "drought", "tolerant", "tolerance", "research", "findings",
            "cultivar", "seed", "seeds", "breeding", "genetics", "qtl", "वाण", "सुधारित", "संकरित",
            "दुष्काळ", "संशोधन", "किस्म", "किस्में", "बीज", "सूखा"
        ))
        if is_variety_drought:
            # A static variety card cannot substantiate new research findings.
            # The graph appends retrieved evidence with stable citations separately.
            self.last_meta = {"synthesizer": "evidence_required", "use_mini_llm": False}
            return {
                "en": "Research findings require relevant source evidence. Any retrieved excerpts below remain in their source language and have not been independently verified.",
                "hi": "शोध निष्कर्षों के लिए संबंधित स्रोत आवश्यक हैं। नीचे दिए गए अंश मूल स्रोत की भाषा में हैं और उनका स्वतंत्र सत्यापन नहीं हुआ है।",
                "mr": "संशोधन निष्कर्षांसाठी संबंधित स्रोत आवश्यक आहेत. खालील उतारे मूळ स्रोताच्या भाषेत आहेत आणि त्यांची स्वतंत्र पडताळणी झालेली नाही.",
            }[language]

        # Fallback template-based synthesis with complete citations
        self.last_meta = self.last_meta or {"synthesizer": "template", "use_mini_llm": False}

        lang = language.lower()
        if lang in ("mr", "marathi"):
            text = self._synthesize_marathi(plan_summary, agent_outputs, citations=citations)
        elif lang in ("hi", "hindi"):
            text = self._synthesize_hindi(plan_summary, agent_outputs, citations=citations)
        else:
            text = self._synthesize_localized(agent_outputs, "en")
        # Phase 7-D02: ensure safety footer even on template path
        try:
            from products.farmer.services.response_contract import ensure_safety_footer, infer_response_kind

            inferred_k = infer_response_kind(query or plan_summary or "", list(agent_outputs.keys()) if isinstance(agent_outputs, dict) else None)
            text = ensure_safety_footer(text, language=language, kind=inferred_k)
        except Exception:
            pass
        self.last_meta = {
            **(self.last_meta if isinstance(self.last_meta, dict) else {}),
            "synthesizer": self.last_meta.get("synthesizer") if isinstance(self.last_meta, dict) else "template",
            "safety_footer": True,
        }
        return text

    def _synthesize_localized(self, outputs: dict, language: str) -> str:
        """Select actual language-specific fields; never relabel Marathi as English/Hindi."""
        from core.inference.language_policy import language_matches
        labels = {
            "en": {"title": "Agricultural guidance", "missing": "No advisory text is available in English for this result.",
                   "crop": "Crop planning", "government": "Government schemes", "finance": "Farm finance", "disease": "Crop health", "weather": "Weather", "fertilizer": "Nutrition", "soil": "Soil", "market": "Market", "schemes": "Schemes"},
            "hi": {"title": "कृषि मार्गदर्शन", "missing": "इस परिणाम का सलाह पाठ हिंदी में उपलब्ध नहीं है।",
                   "crop": "फसल नियोजन", "government": "सरकारी योजना", "finance": "कृषि वित्त", "disease": "फसल स्वास्थ्य", "weather": "मौसम पूर्वानुमान", "fertilizer": "उर्वरक प्रबंधन", "soil": "मृदा स्वास्थ्य", "market": "मंडी भाव", "schemes": "योजनाएं"},
        }[language]
        parts = [f"### {labels['title']}"]
        for tool, value in outputs.items():
            if isinstance(value, list):
                texts = [str(row.get(f"name_{language}", "")) + " — " + str(row.get(f"benefits_{language}", "")) for row in value if isinstance(row, dict) and row.get(f"name_{language}")]
                if texts:
                    parts.append(f"**{labels.get(tool, labels['title'])}**")
                    parts.extend(texts)
                continue
            if tool in {"advanced_rag", "web_search", "image_search"} or not isinstance(value, dict):
                continue
            data = value.get("data") if isinstance(value.get("data"), dict) else value
            selected = []
            for stem in ("summary", "guidance", "disease_identified", "symptoms", "crop_advice", "application_schedule"):
                text = data.get(f"{stem}_{language}")
                if isinstance(text, str) and text.strip():
                    selected.append(text.strip())
            for key in ("organic_treatment", "chemical_treatment"):
                treatment = data.get(key)
                if isinstance(treatment, dict) and isinstance(treatment.get(language), str):
                    selected.append(treatment[language])
            for key in ("message", "summary", "guidance"):
                text = data.get(key)
                if isinstance(text, str) and language_matches(text, language):
                    selected.append(text)
            # Numeric values are language-independent, with explicitly localized labels.
            names = {"temperature_c": ("Temperature (°C)", "तापमान (°C)"),
                     "rainfall_mm_24h": ("Rainfall (mm)", "वर्षा (मिमी)"),
                     "relative_humidity_pct": ("Humidity (%)", "आर्द्रता (%)"),
                     "average_modal_price_rs_quintal": ("Average modal price (₹/quintal)", "औसत मंडी भाव (₹/क्विंटल)"),
                     "highest_market_price_rs_quintal": ("Highest price (₹/quintal)", "उच्चतम भाव (₹/क्विंटल)")}
            for key, pair in names.items():
                if isinstance(data.get(key), (int, float)):
                    selected.append(f"{pair[language == 'hi']}: {data[key]}")
            if selected:
                parts.append(f"**{labels.get(tool, labels['title'])}**")
                parts.extend(f"- {text}" for text in dict.fromkeys(selected))
        if len(parts) == 1:
            parts.append(labels["missing"])
        return "\n\n".join(parts)

    def _format_citations(self, citations: list | None, language: str = "en") -> str:
        # Per UX contract: source links belong strictly in the dedicated sources metadata/component,
        # never appended inline inside the response body text.
        return ""

    def _rag_summary_block(self, agent_outputs: dict, language: str = "en") -> str:
        return ""

    def _format_market_section(self, m: Any, language: str = "mr") -> list[str]:
        lines: list[str] = []
        is_hi = language in ("hi", "hindi")
        is_en = language in ("en", "english")

        summaries = []
        if isinstance(m, dict):
            if "summaries" in m and isinstance(m["summaries"], list):
                summaries = m["summaries"]
            elif m.get("found"):
                summaries = [m]
            elif "records" in m or "mandi_prices" in m:
                summaries = [{"records": m.get("records") or m.get("mandi_prices"), "crop": m.get("crop", "")}]
        elif isinstance(m, list):
            summaries = [{"records": m, "crop": ""}]

        if not summaries and isinstance(m, dict):
            s_txt = m.get(f"summary_{language}", m.get("summary_en", m.get("summary_mr", str(m))))
            return [f"- {s_txt}"]

        for s in summaries:
            crop_label = s.get("crop") or ""
            records = s.get("records") or []
            avg = s.get("average_modal_price_rs_quintal")
            high = s.get("highest_market_price_rs_quintal")
            low = s.get("lowest_market_price_rs_quintal")

            if crop_label:
                lines.append(f"#### 🌾 **{crop_label}**")

            if avg:
                if is_hi:
                    lines.append(f"- **औसत मंडी भाव:** ₹{avg} / क्विंटल | **न्यूनतम:** ₹{low} | **अधिकतम:** ₹{high}")
                elif is_en:
                    lines.append(f"- **Average Modal Price:** ₹{avg} / quintal | **Min:** ₹{low} | **Max:** ₹{high}")
                else:
                    lines.append(f"- **सरासरी बाजारभाव:** ₹{avg} / क्विंटल | **किमान:** ₹{low} | **कमाल:** ₹{high}")

            if records:
                lines.append("")
                if is_hi:
                    lines.append("| मंडी (APMC) | किस्म | न्यूनतम दर (₹) | मॉडल दर (₹) | अधिकतम दर (₹) | दिनांक |")
                    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: |")
                elif is_en:
                    lines.append("| Mandi (APMC) | Variety | Min (₹) | Modal (₹) | Max (₹) | Date |")
                    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: |")
                else:
                    lines.append("| बाजार समिती (APMC) | जात / प्रत | किमान भाव (₹) | सर्वसाधारण दर (₹) | कमाल भाव (₹) | दिनांक |")
                    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: |")

                for r in records[:8]:
                    mandi = r.get("mandi") or r.get("market") or "APMC"
                    var = r.get("variety") or "-"
                    min_p = r.get("min_price_rs_quintal") or "-"
                    mod_p = r.get("modal_price_rs_quintal") or "-"
                    max_p = r.get("max_price_rs_quintal") or "-"
                    raw_dt = str(r.get("arrival_date") or r.get("date") or "").strip()
                    dt = raw_dt if raw_dt else ("उपलब्ध नोंद" if not is_en else "Available")
                    lines.append(f"| **{mandi}** | {var} | ₹{min_p} | **₹{mod_p}** | ₹{max_p} | {dt} |")
                lines.append("")

        return lines

    def _synthesize_marathi(self, plan_summary: str, agent_outputs: dict, citations: list | None = None) -> str:
        parts = [f"### 🩺 **{plan_summary}**\n"]

        if "crop" in agent_outputs:
            c = agent_outputs["crop"]
            parts.append(f"{self.MARATHI_TEMPLATES['crop_prefix']}")
            if isinstance(c, dict):
                desc = c.get("summary_mr") or c.get("crop_advice_mr") or c.get("crop_name") or c.get("guidance_mr") or c.get("summary_en")
                if desc:
                    parts.append(f"- {desc}")
            elif isinstance(c, str):
                parts.append(f"- {c}")
            parts.append("")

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
            parts.append(f"- **तापमान:** {w.get('temperature_c')}°C | **आर्द्रता:** {w.get('relative_humidity_pct')}% | **पाऊस:** {w.get('rainfall_mm_24h', w.get('rainfall_mm', 0))} मिमी")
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
                elif "fertilizer_plan" in f:
                    parts.append(f"- **योजना:** {f['fertilizer_plan']}")
            parts.append("")

        if "market" in agent_outputs:
            m = agent_outputs["market"]
            parts.append(f"{self.MARATHI_TEMPLATES['market_prefix']}")
            parts.extend(self._format_market_section(m, language="mr"))
            parts.append("")

        gov_data = agent_outputs.get("government") or agent_outputs.get("scheme")
        if gov_data:
            parts.append(f"{self.MARATHI_TEMPLATES['gov_prefix']}")
            if isinstance(gov_data, list):
                for sch in gov_data[:2]:
                    if isinstance(sch, dict):
                        parts.append(f"- **{sch.get('name_mr', sch.get('name_en', sch.get('scheme_name', 'योजना')))}:** {sch.get('benefits_mr', sch.get('benefits_en', sch.get('details', '')))}")
            elif isinstance(gov_data, dict):
                parts.append(f"- {gov_data.get('summary_mr', gov_data.get('summary_en', str(gov_data)))}")
            parts.append("")

        if "finance" in agent_outputs:
            f = agent_outputs["finance"]
            parts.append(f"{self.MARATHI_TEMPLATES['finance_prefix']}")
            if isinstance(f, dict):
                parts.append(f"- {f.get('summary_mr', f.get('summary_en', f.get('guidance_mr', 'पीक कर्ज व वित्त सहाय्य उपलब्ध आहे.')))}")
            elif isinstance(f, str):
                parts.append(f"- {f}")
            parts.append("")

        cite_srcs = citations or (agent_outputs.get("advanced_rag") or {}).get("citations") or []
        cite = self._format_citations(cite_srcs[:2], language="mr")
        if cite:
            parts.append(cite)
            parts.append("")

        if "disease" in agent_outputs or "fertilizer" in agent_outputs:
            parts.append("⚠️ **सुरक्षा सल्ला:** लेबल डोस पाळा, पीपीई किट (मास्क, हँडग्लोव्हज) वापरा, औषध डोस दुप्पट करू नका.")
        return "\n".join(parts)

    def _synthesize_hindi(self, plan_summary: str, agent_outputs: dict, citations: list | None = None) -> str:
        parts = [f"### 🩺 **{plan_summary}**\n"]

        if "crop" in agent_outputs:
            c = agent_outputs["crop"]
            parts.append(f"{self.HINDI_TEMPLATES['crop_prefix']}")
            if isinstance(c, dict):
                desc = c.get("summary_hi") or c.get("crop_advice_hi") or c.get("crop_advice_mr") or c.get("crop_name") or c.get("summary_en")
                if desc:
                    parts.append(f"- {desc}")
            elif isinstance(c, str):
                parts.append(f"- {c}")
            parts.append("")

        if "disease" in agent_outputs:
            d = agent_outputs["disease"]
            parts.append(f"{self.HINDI_TEMPLATES['disease_prefix']}")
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

        if "weather" in agent_outputs:
            w = agent_outputs["weather"]
            parts.append(f"{self.HINDI_TEMPLATES['weather_prefix']}")
            parts.append(f"- **स्थान:** {w.get('location', 'क्षेत्र')}")
            parts.append(f"- **तापमान:** {w.get('temperature_c')}°C | **आर्द्रता:** {w.get('relative_humidity_pct')}% | **वर्षा:** {w.get('rainfall_mm_24h', w.get('rainfall_mm', 0))} मिमी")
            if w.get("weather_alerts"):
                for alert in w["weather_alerts"]:
                    parts.append(f"  ⚠️ *{alert}*")
            parts.append("")

        if "soil" in agent_outputs or "fertilizer" in agent_outputs:
            parts.append(f"{self.HINDI_TEMPLATES['soil_prefix']}")
            if "soil" in agent_outputs:
                s = agent_outputs["soil"]
                parts.append(f"- {s.get('summary_hi', s.get('summary_mr', 'मृदा परीक्षण के अनुसार उर्वरक की संतुलित मात्रा आवश्यक है।'))}")
            if "fertilizer" in agent_outputs:
                f = agent_outputs["fertilizer"]
                if "application_schedule_hi" in f:
                    parts.append(f"- **मात्रा:** {f['application_schedule_hi']}")
                elif "application_schedule_mr" in f:
                    parts.append(f"- **मात्रा:** {f['application_schedule_mr']}")
                elif "fertilizer_plan" in f:
                    parts.append(f"- **योजना:** {f['fertilizer_plan']}")
            parts.append("")

        if "market" in agent_outputs:
            m = agent_outputs["market"]
            parts.append(f"{self.HINDI_TEMPLATES['market_prefix']}")
            parts.extend(self._format_market_section(m, language="hi"))
            parts.append("")

        gov_data = agent_outputs.get("government") or agent_outputs.get("scheme")
        if gov_data:
            parts.append(f"{self.HINDI_TEMPLATES['gov_prefix']}")
            if isinstance(gov_data, list):
                for sch in gov_data[:2]:
                    if isinstance(sch, dict):
                        parts.append(f"- **{sch.get('name_hi', sch.get('name_en', sch.get('name_mr', 'योजना')))}:** {sch.get('benefits_hi', sch.get('benefits_en', sch.get('benefits_mr', '')))}")
            elif isinstance(gov_data, dict):
                parts.append(f"- {gov_data.get('summary_hi', gov_data.get('summary_en', str(gov_data)))}")
            parts.append("")

        if "finance" in agent_outputs:
            f = agent_outputs["finance"]
            parts.append(f"{self.HINDI_TEMPLATES['finance_prefix']}")
            if isinstance(f, dict):
                parts.append(f"- {f.get('summary_hi', f.get('summary_en', f.get('guidance_hi', 'किसान क्रेडिट कार्ड व फसल ऋण उपलब्ध है।')))}")
            elif isinstance(f, str):
                parts.append(f"- {f}")
            parts.append("")

        cite_srcs = citations or (agent_outputs.get("advanced_rag") or {}).get("citations") or []
        cite = self._format_citations(cite_srcs[:2], language="hi")
        if cite:
            parts.append(cite)
            parts.append("")

        if "disease" in agent_outputs or "fertilizer" in agent_outputs:
            parts.append("⚠️ **सुरक्षा सलाह:** लेबल डोज का पालन करें, पीपीई पहनें, दवा की मात्रा दोगुनी न करें।")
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
