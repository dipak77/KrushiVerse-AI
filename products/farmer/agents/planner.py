from products.farmer.agents.weather_agent import WeatherAgent
from products.farmer.agents.crop_agent import CropAgent
from products.farmer.agents.disease_agent import DiseaseAgent
from products.farmer.agents.market_agent import MarketAgent
from products.farmer.agents.soil_agent import SoilAgent
from products.farmer.agents.fertilizer_agent import FertilizerAgent
from products.farmer.agents.government_agent import GovernmentAgent
from products.farmer.agents.vision_agent import VisionAgent
from products.farmer.agents.finance_agent import FinanceAgent

from products.farmer.config import settings
from products.farmer.knowledge.advanced_rag import advanced_rag
from products.farmer.knowledge.query_understanding import query_understanding
from products.farmer.memory.farm_memory import farm_memory_store
from products.farmer.llm.generator import response_synthesizer
from core.taxonomy.aliases import resolve_crops_smart


class PlannerAgent:
    """Central Planner Agent orchestrating specialized sub-agents and advanced multi-source RAG."""

    def __init__(self):
        self.weather_agent = WeatherAgent()
        self.crop_agent = CropAgent()
        self.disease_agent = DiseaseAgent()
        self.market_agent = MarketAgent()
        self.soil_agent = SoilAgent()
        self.fertilizer_agent = FertilizerAgent()
        self.government_agent = GovernmentAgent()
        self.vision_agent = VisionAgent()
        self.finance_agent = FinanceAgent()

    def plan_and_execute(
        self,
        query: str,
        farm_id: str = "FARM_101",
        image_filename: str | None = None,
        language: str = "mr",
        enable_web: bool | None = None,
        use_local_llm: bool | None = None,
        use_langgraph: bool | None = None,
        session_id: str | None = None,
        resume: str | None = None,
    ) -> dict:
        should_use_lg = use_langgraph if use_langgraph is not None else getattr(settings, "USE_LANGGRAPH", False)
        if should_use_lg:
            return self.plan_and_execute_langgraph(
                query=query,
                farm_id=farm_id,
                language=language,
                enable_web=enable_web,
                use_local_llm=use_local_llm,
                image_filename=image_filename,
                session_id=session_id,
                resume=resume,
            )

        requested_farm_id = farm_id
        farm = farm_memory_store.get_farm(farm_id) or farm_memory_store.get_farm("FARM_101")
        # Honesty: silently inheriting the demo farm's soil/crop profile is a data bleed.
        demo_farm_used = (
            requested_farm_id != farm["farm_id"]
            or farm_memory_store.get_farm(requested_farm_id) is None
        )

        farm_crop = farm["current_crop"].get("crop_name", "Pomegranate")
        farm_district = farm["location"].get("district", "Pune")
        soil_profile = farm.get("soil_profile", {})

        qplan = query_understanding.understand(query, default_crop=farm_crop)
        # Prefer crop mentioned in query; if generic non-crop query, use Generic instead of farm default
        q_crops = resolve_crops_smart(query)
        if q_crops:
            crop_name = q_crops[0]
        elif any(k in query.lower() for k in ("योजना", "अनुदान", "सबसिडी", "ड्रोन", "माती", "प्रयोगशाळा", "पात्रता", "नोंदणी", "pm-kisan", "मागेल")):
            crop_name = "Generic"
        else:
            crop_name = qplan.crops[0] if qplan.crops else farm_crop

        district = getattr(qplan, "location", None) or farm_district

        agent_context = {
            "query": query,
            "crop": crop_name,
            "location": district,
            "district": district,
            "acreage": farm.get("land_area_acres", 2.0),
            "soil_card_text": (
                f"pH: {soil_profile.get('pH', 7.2)}, "
                f"Nitrogen: {soil_profile.get('nitrogen_kg_ha', 180)} kg/ha, "
                f"Phosphorus: {soil_profile.get('phosphorus_kg_ha', 22)} kg/ha, "
                f"Potassium: {soil_profile.get('potassium_kg_ha', 280)} kg/ha"
            ),
            "image_filename": image_filename or "leaf_sample.jpg",
        }

        use_web = settings.ENABLE_WEB_RAG if enable_web is None else enable_web

        # Step 1: Advanced multi-source RAG (local hybrid + GraphRAG + tools + web)
        rag = advanced_rag.retrieve(
            query,
            farm_id=farm["farm_id"],
            crop=crop_name,
            location=district,
            top_k=settings.RAG_TOP_K,
            enable_web=use_web,
            enable_tools=settings.ENABLE_TOOL_RAG,
        )
        agent_context["rag_context"] = rag.get("context_text", "")
        agent_context["rag_citations"] = rag.get("citations", [])

        # Step 1.5: Rerank citations & strictly filter out irrelevant disease SOPs for variety/drought queries (Ranker #1 match)
        raw_citations = rag.get("citations") or []
        intents = set(qplan.intents)
        query_lower = query.lower()

        is_variety_query = any(k in query_lower for k in (
            "variety", "varieties", "hybrid", "drought", "tolerant", "tolerance", "research", "findings",
            "cultivar", "seed", "seeds", "breeding", "genetics", "qtl", "वाण", "सुधारित", "संकरित",
            "दुष्काळ", "संशोधन", "किस्म", "किस्में", "बीज", "सूखा"
        )) or "variety" in intents or "seed" in intents

        is_disease_query = (
            "disease" in intents
            or bool(image_filename)
            or any(k in query_lower for k in ("disease", "pest", "spot", "blight", "fungus", "virus", "bollworm", "रोग", "कीड", "अळी", "करपा", "बोकड्या", "मावा", "तुडतुडे"))
        )

        filtered_cites = []
        for c in raw_citations:
            if not isinstance(c, dict):
                continue
            title_text = f"{c.get('title', '')} {c.get('origin', '')} {c.get('source', '')}".lower()
            if is_variety_query and not is_disease_query:
                if any(bad in title_text for bad in ("bollworm", "leaf reddening", "mosaic virus", "blight", "pest", "रोग", "कीड", "अळी")):
                    continue
            filtered_cites.append(c)

        import re
        q_words = [w for w in re.findall(r"[\w-]+", query_lower) if len(w) > 3]

        def _citation_ranker(c: dict) -> float:
            text = f"{c.get('title', '')} {c.get('origin', '')}".lower()
            s = float(c.get("score") or c.get("fusion_score") or 0.0)
            if is_variety_query and any(w in text for w in ("variety", "drought", "cultivar", "breeding", "वाण", "दुष्काळ")):
                s += 10.0
            for qw in q_words:
                if qw in text:
                    s += 3.0
            return s

        reranked_cites = sorted(filtered_cites or raw_citations, key=_citation_ranker, reverse=True)
        rag["citations"] = reranked_cites
        agent_context["rag_citations"] = reranked_cites

        # Step 2: Intent-based agent selection (query understanding + keywords)
        active_agents = []

        if "weather" in intents or any(k in query_lower for k in ("weather", "rain", "पाऊस", "हवामान")):
            active_agents.append(self.weather_agent)

        if is_disease_query:
            active_agents.extend([self.disease_agent, self.vision_agent, self.weather_agent])

        if "market" in intents or any(k in query_lower for k in ("market", "price", "mandi", "भाव", "बाजार")):
            active_agents.append(self.market_agent)

        if "fertilizer" in intents or any(k in query_lower for k in ("fertilizer", "soil", "npk", "खत", "माती")):
            active_agents.extend([self.soil_agent, self.fertilizer_agent])

        if "scheme" in intents or any(k in query_lower for k in ("scheme", "subsidy", "yojana", "योजना", "अनुदान")):
            active_agents.append(self.government_agent)

        if "irrigation" in intents:
            active_agents.extend([self.crop_agent, self.weather_agent])

        if is_variety_query or "seed" in intents or "crop" in intents:
            active_agents.append(self.crop_agent)

        if "finance" in intents:
            active_agents.append(self.finance_agent)

        if not active_agents:
            active_agents = [self.crop_agent]

        active_agents = list({ag.name: ag for ag in active_agents}.values())

        # Step 3: Execute active agents
        agent_results = {}
        for ag in active_agents:
            res = ag.execute(query, agent_context)
            key = ag.name.lower().replace(" agent", "")
            agent_results[key] = (
                res.get("data")
                or res.get("diagnosis")
                or res.get("market_summary")
                or res.get("soil_analysis")
                or res.get("fertilizer_plan")
                or res.get("applicable_schemes")
                or res.get("financial_summary")
                or res
            )

        # Inject compact RAG evidence for the synthesizer
        agent_results["advanced_rag"] = {
            "mode": rag.get("retrieval_mode"),
            "query_plan": rag.get("query_plan"),
            "tools_used": rag.get("tools_used"),
            "top_documents": [
                {
                    "title": d.get("title"),
                    "origin": d.get("origin"),
                    "source": d.get("source"),
                    "score": d.get("fusion_score"),
                    "category": d.get("category"),
                }
                for d in (rag.get("fused_documents") or [])[:6]
            ],
            "citations": rag.get("citations", [])[:8],
            "web_result_count": len(rag.get("web_results") or []),
            "local_hit_count": rag.get("local_hit_count"),
            "knowledge_stats": rag.get("knowledge_stats"),
        }

        from products.farmer.services.response_contract import Timer, build_chat_response

        timer = Timer()
        plan_summary = f"{crop_name} कृषी सल्ला व व्यवस्थापन मार्गदर्शन ({district})"
        # Local KrushiVerse-AI synthesizer when requested or as failover
        final_answer = response_synthesizer.synthesize(
            plan_summary,
            agent_results,
            language=language,
            rag_context=rag.get("context_text"),
            citations=rag.get("citations"),
            query=query,
            crop=crop_name,
            location=district,
            enable_web=use_web,
            use_mini=settings.USE_MINI_LLM if use_local_llm is None else use_local_llm,
            use_local_llm=use_local_llm,
        )
        synth_meta = getattr(response_synthesizer, "last_meta", None) or {
            "synthesizer": "template",
            "use_mini_llm": False,
        }
        agent_names = [ag.name for ag in active_agents]
        latency_ms = timer.ms()

        # Phase 7-D: unified product contract (answer + model + safety + citations)
        contract = build_chat_response(
            query=query,
            answer=final_answer,
            language=language or "mr",
            farm_id=farm["farm_id"],
            crop=crop_name,
            location=district,
            citations=rag.get("citations"),
            chat_path="api_query",
            engine=str(synth_meta.get("synthesizer") or "planner+rag"),
            active_agents=agent_names,
            latency_ms=latency_ms,
            grounded=bool(rag.get("citations") or agent_results),
            extra={
                "farmer_name": farm.get("farmer_name"),
                "demo_farm_used": demo_farm_used,
                "farm_id_requested": requested_farm_id,
                "synthesizer": synth_meta.get("synthesizer"),
                "use_mini_llm": bool(settings.USE_MINI_LLM),
                "mini_meta": synth_meta if settings.USE_MINI_LLM else None,
                "knowledge_layer": {
                    "retrieval_mode": rag.get("retrieval_mode"),
                    "query_plan": rag.get("query_plan"),
                    "hybrid_rag_hits": rag.get("local_hit_count"),
                    "fused_document_count": len(rag.get("fused_documents") or []),
                    "tools_used": rag.get("tools_used"),
                    "web_result_count": len(rag.get("web_results") or []),
                    "graph_rag_ecosystem": (rag.get("graph") or {}).get("crop_ecosystems", []),
                    "citations": rag.get("citations", [])[:10],
                    "knowledge_stats": rag.get("knowledge_stats"),
                },
                "agent_outputs": agent_results,
                "active_agent_names": agent_names,
                "synthesized_answer": contract_answer_alias(final_answer, language),
            },
        )
        # Keep legacy key for older clients
        contract["synthesized_answer"] = contract["answer"]

        farm_memory_store.log_action(
            farm_id=farm["farm_id"],
            action_type="Farmer Query Handled",
            details=(
                f"Query: '{query}'. Crop resolved: {crop_name}. "
                f"Active agents: {agent_names}. "
                f"Tools: {rag.get('tools_used')}. "
                f"Synthesizer: {synth_meta.get('synthesizer')}"
            ),
        )
        farm_memory_store.log_chat_turn(
            farm["farm_id"],
            query=query,
            answer_preview=contract["answer"],
            crop=crop_name,
            model_variant=contract.get("model_variant"),
            chat_path="api_query",
        )
        return contract

    async def aplan_and_execute_langgraph(
        self,
        query: str,
        farm_id: str = "FARM_101",
        language: str = "mr",
        session_id: str | None = None,
        enable_web: bool | None = None,
        use_local_llm: bool | None = None,
        image_filename: str | None = None,
        deadline_sec: float | None = None,
        tenant_id: str = "default",
        timeout_sec: float = 45.0,
        resume: str | None = None,
    ) -> dict:
        """Asynchronously executes query through stateful LangGraph orchestrator."""
        import time
        from core.agents.langgraph_orchestrator.graph import run_agri_graph
        from products.farmer.services.response_contract import build_chat_response

        farm = farm_memory_store.get_farm(farm_id)
        if not farm:
            if farm_id == "FARM_101":
                farm = farm_memory_store.get_farm("FARM_101") or {"farm_id": "FARM_101", "known": True}
            else:
                farm = {"farm_id": farm_id, "known": False}

        options = {
            "enable_web": settings.ENABLE_WEB_RAG if enable_web is None else enable_web,
            "use_local_llm": use_local_llm,
            "image_filename": image_filename,
        }
        if deadline_sec is not None:
            options["deadline_monotonic"] = time.monotonic() + deadline_sec

        graph_state = await run_agri_graph(
            query=query,
            session_id=session_id,
            language=language,
            farm_profile=farm,
            farmer_id=farm.get("farm_id", farm_id),
            tenant_id=tenant_id,
            run_timeout_sec=timeout_sec,
            options=options,
            resume=resume,
        )

        agent_names = list((graph_state.get("agent_outputs") or {}).keys())
        crops = graph_state.get("entities", {}).get("crops") or []
        if crops:
            crop_name = crops[0]
        elif farm.get("known", True) and farm.get("current_crop"):
            crop_name = farm.get("current_crop", {}).get("crop_name", "Generic")
        else:
            crop_name = "Generic"

        if farm.get("known", True) and farm.get("location"):
            district = farm.get("location", {}).get("district", "Maharashtra")
        else:
            district = None

        raw_cites = graph_state.get("citations") or []
        ql = query.lower()
        is_var_q = any(k in ql for k in ("variety", "varieties", "hybrid", "drought", "tolerant", "tolerance", "research", "findings", "cultivar", "seed", "वाण", "किस्म", "दुष्काळ"))
        is_dis_q = any(k in ql for k in ("disease", "pest", "spot", "blight", "virus", "bollworm", "रोग", "कीड", "अळी"))
        if is_var_q and not is_dis_q:
            bad_terms = ("bollworm", "leaf reddening", "mosaic virus", "blight", "pest", "रोग", "कीड", "अळी")
            clean_cites = [c for c in raw_cites if isinstance(c, dict) and not any(bt in (c.get("title") or "").lower() for bt in bad_terms)]
        else:
            clean_cites = [c for c in raw_cites if isinstance(c, dict)]

        contract = build_chat_response(
            query=query,
            answer=graph_state.get("final_answer", ""),
            language=graph_state.get("language") or language or "mr",
            farm_id=farm.get("farm_id", farm_id),
            crop=crop_name,
            location=district,
            citations=clean_cites,
            chat_path="langgraph_query",
            engine="langgraph_state_machine",
            active_agents=agent_names,
            latency_ms=graph_state.get("latency_ms", 0.0),
            grounded=graph_state.get("grounded", False),
            extra={
                "conflicts": graph_state.get("conflicts", []),
                "actions": graph_state.get("actions", []),
                "execution_status": graph_state.get("execution_status", "SUCCESS"),
                "safety_violations": graph_state.get("safety_violations", []),
                "hop_count": graph_state.get("hop_count", 0),
                "trace_events": graph_state.get("trace_events", []),
                "agent_outputs": graph_state.get("agent_outputs", {}),
                "routing_paths": (graph_state.get("retrieved_context") or {}).get("routing_paths", []),
                "knowledge_layer": {
                    "retrieval_mode": "langgraph_decg",
                    "fused_document_count": (graph_state.get("retrieved_context") or {}).get("count", 0),
                    "routing_paths": (graph_state.get("retrieved_context") or {}).get("routing_paths", []),
                    "tools_used": agent_names,
                    "citations": clean_cites,
                },
                "web_search": _web_search_summary(graph_state.get("agent_outputs") or {}),
                "images": ((graph_state.get("agent_outputs") or {}).get("image_search") or {}).get("data", {}).get("images", []),
                "grounding": (graph_state.get("extra_metadata") or {}).get("grounding", {}),
                "session_id": graph_state.get("session_id") or session_id,
                "outcome": graph_state.kind,
                "interrupt": graph_state.interrupt_payload,
                "error_code": graph_state.error_code,
            },
        )
        contract["synthesized_answer"] = contract["answer"]
        if graph_state.kind == "INTERRUPTED":
            contract["status"] = "needs_context"
        elif graph_state.kind == "ERROR":
            contract["status"] = "error"
            contract["ok"] = False
        contract["trace"]["neural"] = bool(graph_state.get("neural_used", False))
        return contract

    def plan_and_execute_langgraph(
        self,
        query: str,
        farm_id: str = "FARM_101",
        language: str = "mr",
        session_id: str | None = None,
        enable_web: bool | None = None,
        use_local_llm: bool | None = None,
        image_filename: str | None = None,
        deadline_sec: float | None = None,
        tenant_id: str = "default",
        timeout_sec: float = 45.0,
        resume: str | None = None,
    ) -> dict:
        """Executes query through the stateful LangGraph orchestrator with bounded timeout."""
        import asyncio
        import concurrent.futures

        loop = None
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            pass

        coro = self.aplan_and_execute_langgraph(
            query=query,
            farm_id=farm_id,
            language=language,
            session_id=session_id,
            enable_web=enable_web,
            use_local_llm=use_local_llm,
            image_filename=image_filename,
            deadline_sec=deadline_sec,
            tenant_id=tenant_id,
            timeout_sec=timeout_sec,
            resume=resume,
        )

        if loop and loop.is_running():
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(asyncio.run, coro)
                return future.result(timeout=timeout_sec)
        else:
            return asyncio.run(asyncio.wait_for(coro, timeout=timeout_sec))


def contract_answer_alias(answer: str, language: str) -> str:
    """Placeholder used only if build fails mid-extra; identity otherwise."""
    return answer


def _web_search_summary(agent_outputs: dict) -> dict:
    """Compact web-grounding summary for the product contract (correct details
    without dumping full snippets into every response payload)."""
    web = (agent_outputs or {}).get("web_search") or {}
    data = web.get("data") or {} if isinstance(web, dict) else {}
    results = data.get("results") or []
    return {
        "selected": bool(web),
        "status": web.get("status") if isinstance(web, dict) else None,
        "queries": data.get("queries") or [],
        "n_results": len(results),
        "fetched_at": data.get("fetched_at"),
        "excluded_non_evidence": data.get("excluded_non_evidence", 0),
        "capabilities": data.get("capabilities", []),
        "attempts": data.get("attempts", []),
        "partial": data.get("partial", False),
        "claim_verification": data.get("claim_verification", "not_performed"),
        "sources": [
            {"title": r.get("title"), "url": r.get("url")}
            for r in results
            if isinstance(r, dict)
        ],
    }


planner_agent = PlannerAgent()
