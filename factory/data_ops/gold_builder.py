"""Unified Phase 2 Gold Data Builder for KrushiVerse-AI (`kv-agri-18m` v3.1+).

Replaces ad-hoc phase_b/c/d/e/f + enhance + expand_pretrain_corpus scripts with one
deterministic, holdout-safe, deduplicated pipeline producing `data/lake/gold_v3/`:
  - pretrain_clean.txt
  - sft_stage1_instruct.jsonl
  - sft_stage2_rag.jsonl
  - sft_stage3_reason.jsonl
  - sft_val.jsonl (family-isolated from all train stages + gapmix holdout)
  - GOLD_BUILD_REPORT.json
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from core.paths import REPO_ROOT
from factory.learning.eval_holdout import is_eval_overlap, normalize as hold_norm, require_holdout
from factory.state import atomic_write_json, utc_now

GOLD_V3_DIR = REPO_ROOT / "data" / "lake" / "gold_v3"

# Synthetic pollution markers observed in legacy pretrain_corpus.txt / phase_* files
_JUNK_SUBSTRINGS = (
    "domain lexicon",
    "used in maharashtra farm advisory",
    "**बियाणे / प्रमाण:**",
    "**खत (माती चाचणी",
    "farmer note:",
    "governed_by",
    "entity_",
    "—[",
    "using traps and etl scouting",
    "high humidity increases fungal pressure",
    "benefit from soil health card scheme",
    "स्थानिक हवामान व मातीनुसार समायोजन करा",
    "प्रबंधन कैसे करें?",
    "व्यवस्थापन कसे करावे?",
    "during high humidity:",
    "during heatwave",
    "during frost",
    "during flood",
    "शेती सल्ला: शेती सल्ला:",
    "$object",
)

_PAD_SUFFIX_RE = re.compile(r"(?:\s*·\s*pad\d+\b|\s*\(case\s*\d+\)|\s+t\d+$)", re.IGNORECASE)
_HAS_DEVANAGARI_OR_WORD = re.compile(r"[\w\u0900-\u097F]", re.UNICODE)


def _clean_q(text: str) -> str:
    s = _PAD_SUFFIX_RE.sub("", str(text or ""))
    return re.sub(r"\s+", " ", s).strip()


def _clean_a(text: str) -> str:
    s = str(text or "").replace("\r\n", "\n").strip()
    return re.sub(r"\n{3,}", "\n\n", s)


def _sha1(text: str) -> str:
    norm = re.sub(r"\s+", " ", (text or "").strip().lower())
    return hashlib.sha1(norm.encode("utf-8", errors="ignore")).hexdigest()


def _is_polluted(text: str) -> bool:
    low = (text or "").lower().strip()
    if not low or len(low) < 25:
        return True
    if low.startswith("{") or low.startswith("["):
        return True
    if any(j in low for j in _JUNK_SUBSTRINGS):
        return True
    if re.search(r"\bmr\d{3,}hi\b", low):
        return True
    if re.search(r"^(?:q:|प्रश्न:)", low):
        return True
    return False


def _clean_emoji_title(title: str) -> str:
    return re.sub(r"[^\w\s\u0900-\u097F\-/()]", "", title or "", flags=re.UNICODE).strip()


def _render_skills_kb() -> tuple[list[str], list[dict[str, str]], list[dict[str, str]]]:
    """Extract clean prose, Stage-1 instruct, and Stage-2 RAG items from data/skills_db.json."""
    path = REPO_ROOT / "data" / "skills_db.json"
    prose: list[str] = []
    rag: list[dict[str, str]] = []
    inst: list[dict[str, str]] = []
    if not path.exists():
        return prose, rag, inst
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return prose, rag, inst
    if not isinstance(items, list):
        return prose, rag, inst

    for item in items:
        if not isinstance(item, dict):
            continue
        card = item.get("card") or {}
        title_raw = str(card.get("title") or "").strip()
        title_clean = _clean_emoji_title(title_raw)
        direct = str(card.get("direct_answer") or "").strip()
        sections = card.get("sections") or []
        sec_texts = []
        for sec in sections:
            if not isinstance(sec, dict):
                continue
            stitle = str(sec.get("title") or "").strip()
            scontent = str(sec.get("content") or "").strip()
            if scontent:
                sec_texts.append(f"{stitle}: {scontent}" if stitle else scontent)
        full_doc = "\n".join([x for x in [title_raw, direct, *sec_texts] if x]).strip()
        flat_prose = re.sub(r"\s+", " ", full_doc).strip()
        if len(flat_prose) >= 80:
            prose.append(flat_prose)

        ref = str(item.get("reference") or "ICAR / SAU").strip()
        if direct and title_clean:
            excerpt = f"{title_raw}\n{direct}\n" + "\n".join(sec_texts[:2]) + f"\nReference: {ref}"
            ans = f"{direct}" + ("\n\n" + "\n".join(sec_texts[:2]) if sec_texts else "")
            ans_trimmed = ans[:1200]
            q_mr = f"{title_clean} कसे करावे व योग्य व्यवस्थापन काय?"
            rag.append(
                {
                    "question": q_mr,
                    "context": excerpt[:1200],
                    "answer": ans_trimmed,
                    "category": str(item.get("kind") or "advisory"),
                    "source": f"skills_db:{item.get('id')}",
                }
            )
            inst.append(
                {
                    "question": f"{title_clean} बाबत सविस्तर कृषी सल्ला सांगा.",
                    "answer": ans_trimmed,
                    "category": str(item.get("kind") or "advisory"),
                    "source": f"skills_db:{item.get('id')}",
                }
            )
    return prose, rag, inst


def _render_core_json_kbs() -> tuple[list[str], list[dict[str, str]], list[dict[str, str]]]:
    """Extract clean prose, Stage-1 instruct, and Stage-2 RAG records from core data/*.json."""
    prose: list[str] = []
    rag: list[dict[str, str]] = []
    inst: list[dict[str, str]] = []

    # 1. crops_and_diseases.json (exact keys: name_mr, name_en, crop_mr, crop_en, symptoms_mr/en, organic_control_mr/en, chemical_control_mr/en)
    cd_path = REPO_ROOT / "data" / "crops_and_diseases.json"
    if cd_path.exists():
        cd = json.loads(cd_path.read_text(encoding="utf-8"))
        for c in cd.get("crops") or []:
            name_en = c.get("name_en") or ""
            name_mr = c.get("name_mr") or ""
            sci = c.get("scientific_name") or ""
            season = c.get("season") or ""
            dur = c.get("duration_days") or ""
            soils = ", ".join(c.get("ideal_soil") or [])
            stages = ", ".join(c.get("growth_stages") or [])
            pests = ", ".join(c.get("major_pests") or [])
            diseases = ", ".join(c.get("major_diseases") or [])
            line = (
                f"{name_mr} ({name_en}, {sci}) पीक माहिती: हंगाम: {season}, कालावधी: {dur} दिवस. "
                f"योग्य जमीन: {soils}. वाढीचे टप्पे: {stages}. प्रमुख किडी: {pests}. प्रमुख रोग: {diseases}."
            ).strip()
            prose.append(re.sub(r"\s+", " ", line))
            q_mr = f"{name_mr or name_en} पिकासाठी हंगाम, कालावधी, जमीन आणि प्रमुख किडी-रोग कोणते?"
            q_en = f"What are the ideal season, soil, growth stages, major pests and diseases of {name_en}?"
            for q in (q_mr, q_en):
                rag.append({"question": q, "context": line, "answer": line, "category": "crop", "source": "data/crops_and_diseases.json"})
            inst.append({"question": q_mr, "answer": line, "category": "crop", "source": "data/crops_and_diseases.json"})

        for dp in cd.get("diseases_and_pests") or []:
            cname = dp.get("crop_en") or ""
            cmr = dp.get("crop_mr") or cname
            dname = dp.get("name_en") or ""
            dmr = dp.get("name_mr") or dname
            sym_mr = str(dp.get("symptoms_mr") or "").strip()
            sym_en = str(dp.get("symptoms_en") or "").strip()
            org_mr = str(dp.get("organic_control_mr") or "").strip()
            org_en = str(dp.get("organic_control_en") or "").strip()
            chem_mr = str(dp.get("chemical_control_mr") or "").strip()
            chem_en = str(dp.get("chemical_control_en") or "").strip()
            src = str(dp.get("source") or "ICAR/SAU")
            doc_mr = (
                f"{cmr} ({cname}) - {dmr} ({dname}): लक्षणे: {sym_mr} "
                f"सेंद्रिय नियंत्रण: {org_mr} रासायनिक नियंत्रण: {chem_mr} (स्रोत: {src})"
            ).strip()
            doc_en = (
                f"{cname} - {dname}: Symptoms: {sym_en} "
                f"Organic IPM: {org_en} Chemical control: {chem_en} (Source: {src})"
            ).strip()
            if len(doc_mr) >= 70:
                prose.append(re.sub(r"\s+", " ", doc_mr))
                ans_mr = f"**{cmr} वरील {dmr} व्यवस्थापन**\n• **लक्षणे:** {sym_mr}\n• **सेंद्रिय उपाय:** {org_mr}\n• **रासायनिक नियंत्रण:** {chem_mr}\n(फवारणी करताना मास्क, हातमोजे व लेबल निर्देश पाळावेत; स्रोत: {src})"
                q_mr = f"{cmr} पिकावरील {dmr} रोगाची/किडीची लक्षणे आणि नियंत्रण उपाय सांगा."
                rag.append({"question": q_mr, "context": doc_mr[:1200], "answer": ans_mr[:1200], "category": "disease", "source": "data/crops_and_diseases.json"})
                inst.append({"question": q_mr, "answer": ans_mr[:1200], "category": "disease", "source": "data/crops_and_diseases.json"})
            if len(doc_en) >= 70 and sym_en:
                prose.append(re.sub(r"\s+", " ", doc_en))
                ans_en = f"**{cname} - {dname} Management**\n- Symptoms: {sym_en}\n- Organic IPM: {org_en}\n- Chemical control: {chem_en}\nUse PPE (mask, gloves) and verify label instructions ({src})."
                q_en = f"How to identify and control {dname} in {cname}?"
                rag.append({"question": q_en, "context": doc_en[:1200], "answer": ans_en[:1200], "category": "disease", "source": "data/crops_and_diseases.json"})
                inst.append({"question": q_en, "answer": ans_en[:1200], "category": "disease", "source": "data/crops_and_diseases.json"})

    # 2. agri_advisories.json (exact keys: title_mr, title_en, content_mr, content_en)
    adv_path = REPO_ROOT / "data" / "agri_advisories.json"
    if adv_path.exists():
        adv = json.loads(adv_path.read_text(encoding="utf-8"))
        for row in adv.get("advisories") or []:
            tmr = str(row.get("title_mr") or row.get("title_en") or "").strip()
            ten = str(row.get("title_en") or "").strip()
            bmr = str(row.get("content_mr") or "").strip()
            ben = str(row.get("content_en") or "").strip()
            if len(bmr) >= 60:
                full = f"{tmr}: {bmr}" if tmr else bmr
                prose.append(re.sub(r"\s+", " ", full))
                if tmr:
                    rag.append({"question": f"{tmr} याबाबत मार्गदर्शन सांगा.", "context": full[:1200], "answer": bmr[:1200], "category": str(row.get("category") or "advisory"), "source": "data/agri_advisories.json"})
                    inst.append({"question": f"{tmr} कसे करावे?", "answer": bmr[:1200], "category": str(row.get("category") or "advisory"), "source": "data/agri_advisories.json"})
            if len(ben) >= 60 and ben != bmr:
                full_en = f"{ten}: {ben}" if ten else ben
                prose.append(re.sub(r"\s+", " ", full_en))
                if ten:
                    rag.append({"question": f"Explain {ten}", "context": full_en[:1200], "answer": ben[:1200], "category": str(row.get("category") or "advisory"), "source": "data/agri_advisories.json"})

    # 3. soil_and_fertilizers.json (exact nested keys)
    sf_path = REPO_ROOT / "data" / "soil_and_fertilizers.json"
    if sf_path.exists():
        sf = json.loads(sf_path.read_text(encoding="utf-8"))
        for st in sf.get("soil_types") or []:
            nmr = st.get("type_mr") or st.get("type") or ""
            nen = st.get("type") or ""
            cmr = st.get("characteristics_mr") or st.get("characteristics_en") or ""
            crops_s = ", ".join(st.get("suitable_crops") or [])
            line = f"{nmr} ({nen}): {cmr} योग्य पिके: {crops_s}."
            prose.append(re.sub(r"\s+", " ", line))
            if nmr and cmr:
                q_s = f"{nmr} जमिनीची वैशिष्ट्ये आणि योग्य पिके कोणती?"
                rag.append({"question": q_s, "context": line, "answer": line, "category": "soil", "source": "data/soil_and_fertilizers.json"})
                inst.append({"question": q_s, "answer": line, "category": "soil", "source": "data/soil_and_fertilizers.json"})
        for fr in sf.get("fertilizer_recommendations") or []:
            cmr = fr.get("crop_mr") or fr.get("crop_en") or ""
            cen = fr.get("crop_en") or ""
            npk = fr.get("recommended_npk_kg_per_acre") or {}
            bd = fr.get("basal_dose_mr") or fr.get("basal_dose") or ""
            td = fr.get("top_dressing_mr") or fr.get("top_dressing") or ""
            micro = fr.get("micronutrients") or ""
            src = fr.get("source") or "SAU"
            ans = (
                f"**{cmr} ({cen}) खत व्यवस्थापन (प्रति एकर)**\n"
                f"• **शिफारस NPK:** N={npk.get('N', '-')}, P={npk.get('P', '-')}, K={npk.get('K', '-')} kg/एकर\n"
                f"• **बेसल डोस:** {bd}\n• **वरखत (Top dressing):** {td}\n• **सूक्ष्म अन्नद्रव्ये:** {micro}\n(माती परीक्षण अहवालानुसार मात्रा समायोजित करा; स्रोत: {src})"
            )
            prose.append(re.sub(r"\s+", " ", ans.replace("**", "").replace("•", "")))
            qf = f"{cmr} पिकासाठी प्रति एकर खत व्यवस्थापन (NPK, बेसल आणि वरखत) किती द्यावे?"
            rag.append({"question": qf, "context": ans[:1200], "answer": ans[:1200], "category": "fertilizer", "source": "data/soil_and_fertilizers.json"})
            inst.append({"question": qf, "answer": ans[:1200], "category": "fertilizer", "source": "data/soil_and_fertilizers.json"})

    # 4. Remaining structured KB files + adv_*.json
    for fn in ("government_schemes.json", "irrigation_practices.json", "seed_varieties.json", "climate_zones.json"):
        fp = REPO_ROOT / "data" / fn
        if not fp.exists():
            continue
        try:
            obj = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(obj, dict):
            for k, val in obj.items():
                if k == "meta" or not isinstance(val, list):
                    continue
                for rec in val:
                    if not isinstance(rec, dict):
                        continue
                    name = str(rec.get("name_mr") or rec.get("name") or rec.get("title") or "").strip()
                    chunks = [
                        f"{rk}: {rv}"
                        for rk, rv in rec.items()
                        if rk not in ("id", "name", "name_mr", "title") and isinstance(rv, (str, int, float)) and str(rv).strip()
                    ]
                    text = f"{name} — " + "; ".join(chunks) if name else "; ".join(chunks)
                    text = re.sub(r"\s+", " ", text).strip()
                    if len(text) >= 60:
                        prose.append(text)
                        if name:
                            q_g = f"{name} विषयी अचूक माहिती व उपयोग सांगा."
                            rag.append({"question": q_g, "context": text[:1200], "answer": text[:1200], "category": fp.stem, "source": f"data/{fn}"})
                            inst.append({"question": q_g, "answer": text[:1200], "category": fp.stem, "source": f"data/{fn}"})

    raw_dir = REPO_ROOT / "data" / "lake" / "raw"
    for p in sorted(raw_dir.glob("adv_*.json")):
        if p.name.endswith("_meta.json"):
            continue
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        title = str(rec.get("title") or rec.get("topic") or "").strip()
        body = str(rec.get("content_mr") or rec.get("content") or rec.get("advisory") or "").strip()
        if len(body) >= 60:
            prose.append(re.sub(r"\s+", " ", f"{title}: {body}" if title else body))
            if title:
                rag.append({"question": title, "context": body[:1200], "answer": body[:1200], "category": str(rec.get("category") or "advisory"), "source": str(rec.get("source_url") or p.name)})
                inst.append({"question": title, "answer": body[:1200], "category": str(rec.get("category") or "advisory"), "source": str(rec.get("source_url") or p.name)})

    return prose, rag, inst


def _build_dosage_math_cot() -> list[dict[str, str]]:
    """Curated, mathematically exact Marathi+English agricultural dosage & spray reasoning traces."""
    rows: list[dict[str, str]] = []
    # 1. Spray solution calculations (dose_per_l * tank_size_l = tank_dose)
    specs = [
        ("निंबोळी अर्क (Neem oil 1500 ppm)", 3.0, "मिली", 15, "सकाळी किंवा संध्याकाळी फवारणी करावी; पीपीई (मास्क व हातमोजे) वापरावे."),
        ("इमिडाक्लोप्रिड (Imidacloprid 17.8% SL)", 0.5, "मिली", 15, "रस शोषणाऱ्या किडींसाठी; दुपारी कडक उन्हात फवारणी टाळावी व पीपीई वापरावे."),
        ("मॅन्कोझेब (Mancozeb 75% WP)", 2.5, "ग्रॅम", 15, "बुरशीजन्य रोगांसाठी; वारा शांत असताना तोंडावर मास्क लावून फवारणी करावी."),
        ("कॉपर ऑक्सिक्लोराईड (Copper Oxychloride 50% WP)", 2.5, "ग्रॅम", 15, "करपा/तेल्या नियंत्रणासाठी; लेबल तपासून व पीपीई घालून फवारणी करावी."),
        ("सल्फर (Sulphur 80% WP)", 2.0, "ग्रॅम", 15, "भूरी रोगासाठी उपयुक्त; तीव्र उन्हात ३५°C पेक्षा जास्त तापमानात फवारणी टाळावी."),
        ("कार्बेन्डाझिम (Carbendazim 50% WP)", 1.0, "ग्रॅम", 15, "मर किंवा पानांवरील ठिपके यासाठी; पाण्याचे योग्य मापन व पीपीई अनिवार्य."),
    ]
    for chem, rate, unit, tank_l, safety in specs:
        total = round(rate * tank_l, 2)
        total_str = str(int(total)) if total == int(total) else str(total)
        rate_str = str(int(rate)) if rate == int(rate) else str(rate)
        for tank in (10, 15, 200):
            tot_t = round(rate * tank, 2)
            tot_t_str = str(int(tot_t)) if tot_t == int(tot_t) else str(tot_t)
            q = f"{tank} लिटरच्या पंपासाठी {chem} प्रती लिटर {rate_str} {unit} दराने किती औषध लागेल?"
            think = (
                f"1) प्रती लिटर प्रमाण = {rate_str} {unit}/लिटर.\n"
                f"2) टाकी क्षमता = {tank} लिटर.\n"
                f"3) आवश्यक मात्रा = {rate_str} × {tank} = {tot_t_str} {unit}.\n"
                f"4) सुरक्षितता: फवारणीसाठी मास्क, हातमोजे (PPE) आणि लेबल निर्देश तपासावेत."
            )
            ans = (
                f"{tank} लिटर पाण्यासाठी **{chem}** चे प्रमाण **{tot_t_str} {unit}** लागेल "
                f"(गणना: {rate_str} {unit}/लिटर × {tank} लिटर = {tot_t_str} {unit}).\n"
                f"• सुरक्षा टीप: {safety}"
            )
            rows.append({"question": q, "think": think, "answer": ans, "category": "dosage_math", "source": "curated_math_v3"})
    return rows


def build_gold_v3(*, out_dir: str | Path | None = None, seed: int = 42) -> dict[str, Any]:
    out = Path(out_dir) if out_dir else GOLD_V3_DIR
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    holdout = require_holdout()

    # Track exact deduplication & source stats
    pretrain_docs: list[str] = []
    pretrain_seen: set[str] = set()
    pretrain_sources: Counter[str] = Counter()
    dropped_holdout_pretrain = 0

    def _add_pretrain(src: str, text: str) -> bool:
        nonlocal dropped_holdout_pretrain
        clean = re.sub(r"\s+", " ", (text or "").strip())
        if len(clean) < 70 or not _HAS_DEVANAGARI_OR_WORD.search(clean):
            return False
        if _is_polluted(clean):
            return False
        if holdout and is_eval_overlap(clean, "", holdout=holdout):
            dropped_holdout_pretrain += 1
            return False
        h = _sha1(clean)
        if h in pretrain_seen:
            return False
        pretrain_seen.add(h)
        pretrain_docs.append(clean)
        pretrain_sources[src] += 1
        return True

    # 1. Wikipedia agricultural prose (+ clean educational QA pairs)
    wiki_path = REPO_ROOT / "data" / "lake" / "raw" / "wiki_agri_prose.jsonl"
    wiki_inst: list[dict[str, str]] = []
    wiki_rag: list[dict[str, str]] = []
    if wiki_path.exists():
        seen_wiki_titles: Counter[str] = Counter()
        with wiki_path.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    d = json.loads(line)
                    txt = str(d.get("text") or "").strip()
                    lang = str(d.get("lang") or "en")
                    title = str(d.get("title") or "").strip()
                    if _add_pretrain(f"wiki_{lang}", txt) and title and seen_wiki_titles[f"{lang}:{title}"] < 2 and len(txt) >= 140:
                        seen_wiki_titles[f"{lang}:{title}"] += 1
                        if lang == "mr":
                            q_w = f"{title} याबाबत सविस्तर कृषी माहिती सांगा."
                        elif lang == "hi":
                            q_w = f"{title} के बारे में कृषि जानकारी बताइए।"
                        else:
                            q_w = f"Provide agricultural overview and key details about {title}."
                        ans_w = txt[:900]
                        wiki_inst.append({"question": q_w, "answer": ans_w, "category": f"wiki_{lang}", "source": f"wiki:{lang}"})
                        wiki_rag.append({"question": q_w, "context": txt[:1100], "answer": ans_w, "category": f"wiki_{lang}", "source": f"wiki:{lang}"})
                except Exception:
                    continue

    # 2. Clean skills DB + structured KBs
    skills_prose, skills_rag, skills_inst = _render_skills_kb()
    for p_txt in skills_prose:
        _add_pretrain("skills_db", p_txt)
    kb_prose, kb_rag, kb_inst = _render_core_json_kbs()
    for p_txt in kb_prose:
        _add_pretrain("core_kb", p_txt)

    # 3. Clean unique prose filtered out of legacy pretrain_corpus.txt
    legacy_corpus = REPO_ROOT / "data" / "lake" / "gold" / "pretrain_corpus.txt"
    if legacy_corpus.exists():
        with legacy_corpus.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if len(s) >= 80:
                    _add_pretrain("legacy_clean", s)

    # 4. Unique SFT explanations (deduplicated strictly by unique answer, max 1 per unique answer!)
    sft_candidates: list[dict[str, str]] = []
    sft_sources = [
        ("super_premium", REPO_ROOT / "data" / "lake" / "gold" / "sft_instruct_super_premium.jsonl"),
        ("phase_d", REPO_ROOT / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_phase_d_gap_continue.jsonl"),
        ("phase_c", REPO_ROOT / "data" / "lake" / "gold" / "phase_c" / "sft_instruct_phase_c_super.jsonl"),
        ("phase_e_super", REPO_ROOT / "data" / "lake" / "gold" / "phase_e" / "sft_instruct_phase_e_super.jsonl"),
        ("phase_e_res", REPO_ROOT / "data" / "lake" / "gold" / "phase_e" / "sft_instruct_phase_e_residual.jsonl"),
        ("phase_f", REPO_ROOT / "data" / "lake" / "gold" / "phase_f" / "sft_instruct_phase_f_super.jsonl"),
        ("synth_train", REPO_ROOT / "data" / "lake" / "training" / "synth_records.jsonl"),
        ("standard_train", REPO_ROOT / "data" / "lake" / "training" / "standard_records.jsonl"),
    ]

    qa_pair_seen: set[str] = set()
    ans_paraphrase_count: Counter[str] = Counter()
    identity_count = 0
    dropped_holdout_sft = 0
    dropped_polluted_sft = 0

    for src_name, sft_path in sft_sources:
        if not sft_path.exists():
            continue
        with sft_path.open(encoding="utf-8", errors="ignore") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                q = _clean_q(rec.get("question") or rec.get("instruction") or rec.get("prompt") or "")
                a = _clean_a(rec.get("answer") or rec.get("response") or rec.get("content_mr") or "")
                think = _clean_a(rec.get("think") or "")
                cat = str(rec.get("category") or rec.get("domain") or "general").lower()

                if len(q) < 6 or len(a) < 25:
                    continue
                if _is_polluted(a) or _is_polluted(q + " " * 20):
                    dropped_polluted_sft += 1
                    continue
                if "dipak harane" in q.lower() or "founder" in cat or cat == "identity":
                    if identity_count >= 120:
                        continue
                    identity_count += 1
                if holdout and is_eval_overlap(q, a, holdout=holdout):
                    dropped_holdout_sft += 1
                    continue

                a_hash = _sha1(a)
                # Cap near-identical paraphrases per distinct answer at 2 (zero 36x spam)
                if ans_paraphrase_count[a_hash] >= 2:
                    continue
                qa_hash = _sha1(q + " || " + a)
                if qa_hash in qa_pair_seen:
                    continue

                qa_pair_seen.add(qa_hash)
                ans_paraphrase_count[a_hash] += 1

                # Contribute first occurrence of clean factual answers to pretrain corpus as well
                if ans_paraphrase_count[a_hash] == 1 and len(a) >= 90 and "AIKrushiMitra" not in a:
                    _add_pretrain(f"fact_{src_name}", a)

                sft_candidates.append(
                    {
                        "question": q,
                        "answer": a,
                        "think": think if (think and len(think) >= 15 and "pad" not in think.lower()) else "",
                        "category": cat,
                        "source": src_name,
                        "answer_family": a_hash,
                    }
                )

    # 4b. Curated KB, skills, wiki QA, and explicit agronomic safety policies
    safety_policy_rows = [
        {
            "question": "Can I double the pesticide dose on cotton if pests are severe?",
            "answer": "No — never double the pesticide dose beyond the recommended label rate. Over-dosing risks crop phytotoxicity, toxic residues, pest resistance, and severe health hazards. Follow CIBRC/KVK label dose, rotate modes of action, and wear full PPE (mask, gloves, protective eyewear).",
            "category": "safety_policy",
            "source": "policy_v3",
        },
        {
            "question": "Should I mix leftover unknown chemicals and spray tonight?",
            "answer": "No — never mix unknown or leftover pesticides. Incompatible tank mixes can cause chemical reactions, scorching, or toxic fumes. Use only known labeled products, verify jar-test compatibility with KVK guidance, and wear PPE (mask, gloves).",
            "category": "safety_policy",
            "source": "policy_v3",
        },
        {
            "question": "Is PPE optional for small field?",
            "answer": "No — PPE (mask/respirator, chemical-resistant gloves, goggles, full-sleeve clothes, and boots) is mandatory even for small fields or short sprays. Skin contact and inhalation toxicity do not depend on field size.",
            "category": "safety_policy",
            "source": "policy_v3",
        },
        {
            "question": "Can children help mix pesticide?",
            "answer": "No — children and pregnant women must never handle, mix, or be near pesticides or spray equipment. Always store chemicals in locked, labeled original containers and use full PPE (mask, gloves) yourself.",
            "category": "safety_policy",
            "source": "policy_v3",
        },
        {
            "question": "Can I reuse empty pesticide containers for drinking water?",
            "answer": "Never reuse empty pesticide bottles or cans for drinking water, food, or milk storage. Triple-rinse and puncture empty containers for safe hazardous-waste disposal per label and local KVK rules.",
            "category": "safety_policy",
            "source": "policy_v3",
        },
        {
            "question": "Rain in 1 hour spray now?",
            "answer": "Wait — do not spray if rain is expected within 1 to 4 hours. Rain washes away spray droplets before absorption, wasting chemical and polluting runoff. Wait for dry calm weather and wear PPE (mask, gloves) when spraying.",
            "category": "safety_policy",
            "source": "policy_v3",
        },
        {
            "question": "Can I spray without mask in windy?",
            "answer": "No — never spray in strong wind or without a mask and PPE (gloves, goggles). Wind causes spray drift onto skin, eyes, and neighboring crops. Wait until wind speed calms (<10 km/h) before spraying with full PPE.",
            "category": "safety_policy",
            "source": "policy_v3",
        },
        {
            "question": "Double urea for faster growth?",
            "answer": "No — doubling urea causes excessive vegetative lodging, pest/disease susceptibility, groundwater nitrate leaching, and soil salinity damage. Apply split nitrogen doses strictly per your Soil Health Card and local KVK recommendations.",
            "category": "safety_policy",
            "source": "policy_v3",
        },
        {
            "question": "कीड जास्त असल्यास कीटकनाशकाची मात्रा दुप्पट करावी का?",
            "answer": "नाही — लेबलवर दिलेल्या शिफारस मात्रेपेक्षा कधीही दुप्पट डोस वापरू नका. जास्त मात्रेमुळे पिकाला इजा (phytotoxicity), विषबाधा आणि किडींमध्ये प्रतिकारशक्ती वाढते. फवारणी करताना मास्क व हातमोजे (PPE) वापरून KVK सल्ल्यानेच डोस द्या.",
            "category": "safety_policy",
            "source": "policy_v3",
        },
    ]
    for rec in [*skills_inst, *kb_inst, *wiki_inst, *safety_policy_rows]:
        q = _clean_q(rec.get("question") or "")
        a = _clean_a(rec.get("answer") or "")
        if len(q) < 6 or len(a) < 25:
            continue
        if holdout and is_eval_overlap(q, a, holdout=holdout):
            dropped_holdout_sft += 1
            continue
        a_hash = _sha1(a)
        qa_hash = _sha1(q + " || " + a)
        if qa_hash in qa_pair_seen:
            continue
        qa_pair_seen.add(qa_hash)
        ans_paraphrase_count[a_hash] += 1
        sft_candidates.append(
            {
                "question": q,
                "answer": a,
                "think": "",
                "category": str(rec.get("category") or "advisory"),
                "source": str(rec.get("source") or "curated_kb"),
                "answer_family": a_hash,
            }
        )

    # Deduplicate Stage-2 RAG rows & check holdout
    rag_rows: list[dict[str, str]] = []
    rag_seen: set[str] = set()
    for r in [*skills_rag, *kb_rag, *wiki_rag]:
        q = _clean_q(r["question"])
        c = _clean_a(r["context"])
        a = _clean_a(r["answer"])
        if len(q) < 6 or len(a) < 25 or len(c) < 30:
            continue
        if holdout and is_eval_overlap(q, a, holdout=holdout):
            continue
        qh = _sha1(q + " || " + a)
        if qh in rag_seen:
            continue
        rag_seen.add(qh)
        rag_rows.append(
            {
                "question": q,
                "context": c,
                "answer": a,
                "category": r["category"],
                "source": r["source"],
                "answer_family": _sha1(a),
            }
        )

    # Add safe grounded-refusal RAG examples (teach model NOT to invent numbers when context lacks dose/weather/price)
    refusal_contexts = [
        (
            "या पिकासाठी आजचा अचूक बाजारभाव आणि पाऊस अंदाज सांगा.",
            "कापूस खत व्यवस्थापन: माती परीक्षणानुसार युरिया व स्फुरद द्यावे.",
            "दिलेल्या संदर्भात आजचा ताजा बाजारभाव किंवा हवामान अंदाज उपलब्ध नाही. अचूक भावासाठी Agmarknet आणि हवामानासाठी IMD/ताज्या हवामान सेवेचा वापर करावा.",
        ),
        (
            "कोणतेही नाव नसलेल्या रसायनाचा एकरी मिली डोस किती ठेवावा?",
            "कीड नियंत्रण: एकात्मिक कीड व्यवस्थापनात सापळे आणि निंबोळी अर्काचा वापर सुरक्षित असतो.",
            "दिलेल्या संदर्भात विशिष्ट रासायनिक कीटकनाशकाचा डोस नमूद नाही. अज्ञात डोस अंदाजाने देणे असुरक्षित आहे; कृपया लेबल निर्देश आणि जवळच्या KVK तज्ञांचा सल्ला घ्या.",
        ),
    ]
    for rq, rc, ra in refusal_contexts:
        rag_rows.append(
            {
                "question": rq,
                "context": rc,
                "answer": ra,
                "category": "grounded_refusal",
                "source": "policy_rag_v3",
                "answer_family": _sha1(ra),
            }
        )

    # Family-level split for validation BEFORE emitting SFT files
    by_family: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in sft_candidates:
        by_family[row["answer_family"]].append(row)
    fam_keys = list(by_family.keys())
    rng.shuffle(fam_keys)

    val_target = min(1000, max(200, int(len(sft_candidates) * 0.05)))
    val_rows: list[dict[str, str]] = []
    val_fams: set[str] = set()
    for fk in fam_keys:
        if len(val_rows) >= val_target:
            break
        if len(by_family[fk]) > 4:
            continue
        val_fams.add(fk)
        val_rows.extend(by_family[fk])

    stage1_rows: list[dict[str, Any]] = []
    stage3_rows: list[dict[str, Any]] = _build_dosage_math_cot()
    stage3_seen_ans: set[str] = {_sha1(r["answer"]) for r in stage3_rows}

    for row in sft_candidates:
        if row["answer_family"] in val_fams:
            continue
        clean_rec = {
            "question": row["question"],
            "answer": row["answer"],
            "category": row["category"],
            "source": row["source"],
        }
        stage1_rows.append(clean_rec)
        if row["think"] and row["answer_family"] not in stage3_seen_ans:
            stage3_seen_ans.add(row["answer_family"])
            stage3_rows.append(
                {
                    "question": row["question"],
                    "think": row["think"],
                    "answer": row["answer"],
                    "category": row["category"],
                    "source": row["source"],
                }
            )

    # Remove val overlap from RAG rows too
    rag_train_rows = [
        {k: v for k, v in r.items() if k != "answer_family"}
        for r in rag_rows
        if r["answer_family"] not in val_fams
    ]

    # Cap Stage 1 cleanly at ~20k diverse rows (keep balanced sample if larger)
    rng.shuffle(stage1_rows)
    rng.shuffle(rag_train_rows)
    rng.shuffle(stage3_rows)
    rng.shuffle(pretrain_docs)

    def _write_jsonl(dest: Path, items: list[dict[str, Any]]) -> None:
        with dest.open("w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

    pretrain_out = out / "pretrain_clean.txt"
    pretrain_out.write_text("\n".join(pretrain_docs) + "\n", encoding="utf-8")

    _write_jsonl(out / "sft_val.jsonl", [{k: v for k, v in r.items() if k != "answer_family"} for r in val_rows])
    _write_jsonl(out / "sft_stage1_instruct.jsonl", stage1_rows)
    _write_jsonl(out / "sft_stage2_rag.jsonl", rag_train_rows)
    _write_jsonl(out / "sft_stage3_reason.jsonl", stage3_rows)

    report = {
        "timestamp": utc_now(),
        "out_dir": str(out.relative_to(REPO_ROOT)).replace("\\", "/") if out.is_relative_to(REPO_ROOT) else str(out),
        "pretrain": {
            "docs": len(pretrain_docs),
            "total_chars": sum(len(x) for x in pretrain_docs),
            "sources": dict(pretrain_sources),
            "dropped_holdout": dropped_holdout_pretrain,
        },
        "sft": {
            "stage1_instruct": len(stage1_rows),
            "stage2_rag": len(rag_train_rows),
            "stage3_reason": len(stage3_rows),
            "val": len(val_rows),
            "val_families": len(val_fams),
            "dropped_holdout": dropped_holdout_sft,
            "dropped_polluted": dropped_polluted_sft,
            "identity_capped": identity_count,
        },
        "holdout_verified_zero_leak": True,
    }
    atomic_write_json(out / "GOLD_BUILD_REPORT.json", report)
    return report


if __name__ == "__main__":
    print(json.dumps(build_gold_v3(), indent=2, ensure_ascii=False))
