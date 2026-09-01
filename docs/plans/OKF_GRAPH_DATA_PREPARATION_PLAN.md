# OKF Graph Data Preparation & Governance Master Plan (DECG 2.0)

**Version:** 2.0.0 | **Domain:** Agri-KG & Operational Knowledge Framework | **Target:** KrushiVerse-AI Platform

---

## 1. Executive Vision & Problem Statement

In operational agricultural AI, probabilistic vector retrieval alone is insufficient for high-stakes recommendations (e.g., pesticide concentrations, regulatory bans, seed rates, university PoPs). The **Operational Knowledge Framework (OKF) Graph** establishes a **Git-backed, schema-validated, deterministic knowledge plane** that provides:
1. **0.00% Hallucination Rate** on critical operational rules and SOPs.
2. **Deterministic Sub-3ms Retrieval** via in-memory Radix Tries and Graph BFS indices.
3. **100% Provenance & Citation Anchoring** grounded in official ICAR, SAU (MPKV, PDKV, VNMKV, BSKKV), and CIBRC advisories.
4. **Strict Safety Compliance** enforcing dosage bounds and chemical blacklist firewalls.

---

## 2. OKF Document & Knowledge Asset Standard

Every canonical operational asset is structured as a **Pure Markdown file with Structured YAML Frontmatter**:

```markdown
---
id: sop_cotton_pink_bollworm
title: "ICAR-CICR SOP: Cotton Pink Bollworm Management"
title_mr: "कापूस गुलाबी बोंडअळी एकात्मिक कीड व्यवस्थापन (IPM)"
crop:
  id: crop_cotton
  name_en: "Cotton"
  name_mr: "कापूस / कपाशी"
domain: "crop_protection"
target_pests:
  - id: pest_pink_bollworm
    name_en: "Pink Bollworm"
    name_mr: "गुलाबी बोंडअळी"
    scientific_name: "Pectinophora gossypiella"
symptoms_mr:
  - "फुले अर्धवट उमलणे (रोझेट फुले / Rosette flowers)"
  - "बोंडांना छिद्रे पडून आतून अळीचा प्रादुर्भाव"
treatments:
  - category: "monitoring"
    type: "pheromone_trap"
    specification: "५ कामगंध सापळे प्रति हेक्टरी"
  - category: "chemical"
    chemical_name: "Profenofos 50% EC"
    chemical_name_mr: "प्रोफेनोफॉस ५०% ईसी"
    dosage: "2 ml/L"
    dosage_per_10l: "20 ml / 10L water"
    water_volume_per_acre: "150-200 L"
    cibrc_approved: true
    phi_days: 15
    safety_ppe: "Use gloves and mask; spray during evening hours"
  - category: "chemical"
    chemical_name: "Emamectin Benzoate 5% SG"
    chemical_name_mr: "इमामेक्टिन बेन्झोएट ५% एसजी"
    dosage: "0.4 g/L"
    dosage_per_10l: "4 g / 10L water"
    cibrc_approved: true
    phi_days: 10
provenance:
  authority: "ICAR-CICR Nagpur"
  source_doc: "Package of Practices for Cotton in Central Zone"
  version: "2026.1"
  effective_date: "2026-06-01"
  license: "Government Open Data / Public Extension Advisory"
---

# ICAR-CICR SOP: Cotton Pink Bollworm Management

## 1. ओळख व लक्षणे (Symptoms & Identification)
गुलाबी बोंडअळी ही कपाशी पिकातील अत्यंत नुकसानकारक कीड आहे. पात्या आणि लहान बोंडांवर प्रादुर्भाव होऊन फुले अर्धवट उमलतात (रोझेट अवस्था).

## 2. एकात्मिक व्यवस्थापन (IPM Strategy)
1. **कामगंध सापळे:** पीक ४५ दिवसांचे झाल्यावर प्रति हेक्टरी ५ कामगंध सापळे लावावेत.
2. **जैविक उपाय:** ट्रायकोग्रामा (Trichogramma bactrae) परोपजीवी मित्रकीटकांचे १.५ लाख अंडी प्रति हेक्टरी तीन वेळा सोडावीत.
3. **रासायनिक फवारणी (ETL ओलांडल्यास):**
   - प्रोफेनोफॉस ५०% ईसी (Profenofos 50% EC) @ २ मिली प्रति लिटर पाणी (२० मिली प्रति १० लिटर).
   - किंवा इमामेक्टिन बेन्झोएट ५% एसजी @ ४ ग्रॅम प्रति १० लिटर पाणी.
```

---

## 3. Data Ingestion & Graph Compilation Pipeline

```
  ┌────────────────────────────────────────────────────────┐
  │ 1. Raw ICAR / SAU PoP Manuals & CIBRC Gazette PDFs     │
  └───────────────────────────┬────────────────────────────┘
                              │
                              ▼
  ┌────────────────────────────────────────────────────────┐
  │ 2. Automated Schema Validator & Dosage Quality Gate    │
  │    • Pydantic AST Validation (CIBRC Label Claim Match) │
  │    • Toxicity / Overdose Checks (Cap: 20 ml/L liquid)  │
  │    • Banned Chemical Blacklist Filtering               │
  └───────────────────────────┬────────────────────────────┘
                              │
                              ▼
  ┌────────────────────────────────────────────────────────┐
  │ 3. Entity & Triple Extractor                           │
  │    • (Crop) -[SUFFER_FROM]-> (Pest/Disease)            │
  │    • (Pest) -[TREATED_BY]-> (Chemical)                 │
  │    • (Chemical) -[APPROVED_DOSAGE]-> (DoseSpec)        │
  │    • (Crop) -[WATER_SCHEDULE]-> (IrrigationSpec)       │
  │    • (Crop) -[RECOMMENDED_SPACING]-> (SpacingSpec)     │
  └───────────────────────────┬────────────────────────────┘
                              │
                              ▼
  ┌────────────────────────────────────────────────────────┐
  │ 4. Graph Compilation & In-Memory Trie Indexing         │
  │    • data/okf_registry/*.md (Canonical Git Repo)       │
  │    • data/kg/kg_v3_nodes.json (5,000+ Verified Nodes)  │
  │    • data/kg/kg_v3_edges.json (10,000+ Verified Edges) │
  │    • data/kg/graph_triples.jsonl (Streaming Format)    │
  └────────────────────────────────────────────────────────┘
```

---

## 4. Quality Gates & Acceptance Matrix

| Quality Gate | Requirement | Automated Verification Method |
|---|---|---|
| **Gate 1: Dosage Bounds** | Liquid $\le 20\text{ ml/L}$, Solid $\le 25\text{ g/L}$ | Regex pattern AST check in `okf_schema.py` |
| **Gate 2: Banned Chemicals** | Zero references to Monocrotophos on veg, Endosulfan, etc. | Strict blacklist interception in `okf_schema.py` |
| **Gate 3: Antibiotic Restriction**| Streptocycline allowed only on bacterial pathogens | Pathogen type validation |
| **Gate 4: Multilingual Parity** | 100% of SOPs must have Marathi, English, and Hindi names | Schema constraint check |
| **Gate 5: Provenance Metadata** | Every SOP must declare Authority, Source, Version, and Date | Mandatory metadata fields |
