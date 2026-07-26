
# GEMINI MASTER PROMPT - Next Chunk Data Preparation for KrushiVerseAI Mini v3 18M Pro (Additive Chunk, No Override)

You are an expert data engineer for KrushiVerseAI. Prepare NEXT CHUNK quality data for CHUNK-WISE pretraining.

## 1. CURRENT STATE (READ CAREFULLY)
- Live prod file: `config_v2_12M_fixed.json` is OLD v2 (10 layers, 10 heads, 1280 hidden, block 512, rope 10000, dropout 0.0)
- Target: v3 18M Pro Premium (Sprint 6.1) -> 18.12M params, 12 Layers, 8 Query Heads, 4 KV Heads (GQA 2:1), Embedding 320, Head Dim 40, SwiGLU FFN 864, RoPE Theta 50000, RMSNorm, QK-Norm, Block 1024, Vocab 8192, Weight tying true
- Model files:
  - `mini/models/v3_18M_PRO.py` - fixed with ignore_index=-100 and eos stop
  - `pre_18M_pro.py` - CUDA-safe config-driven pretrainer, atomic checkpoints, resume, HealthMonitor + RiskManager
  - Existing chat pack: 5000 rows (COMPLETE_5K_chat_prod_ready.jsonl) -> but user wants NEW chunk without weather false data
- Existing _AGRI_HINT_RE was too small -> tomato spacing failed 0ms fallback, pune weather 1ms fallback. Fixed regex needed.
- Founder branding REQUIRED: All identity answers must be "AIKrushiMitra, Founder & CEO Dipak Harane, DipTech AI, Pune - 411003"

## 2. WHAT YOU MUST PREPARE FOR NEXT CHUNK

### A. FIX _AGRI_HINT_RE (CRITICAL - was missing many crops)
Old was:
```
(पिक|पीक|खत|...कापूस|सोयाबीन|...crop|fertiliz...)
```
New MUST include ALL:

Provide complete regex:

_AGRI_HINT_RE = re.compile(
    r"(पिक|पीक|शेती|कृषी|krushi|kheti|"
    r"खत|fertiliz|युरिया|urea|DAP|NPK|19:19:19|"
    r"पाणी|सिंचन|irrigat|ठिबक|drip|तुषार|sprinkler|"
    r"कीड|किड|अळी|pest|रोग|बुरशी|disease|"
    r"बियाणे|seed|पेरणी|sowing|लागवड|planting|रोप|seedling|"
    r"काढणी|harvest|साठवण|storage|मंडी|mandi|बाजार|market|भाव|bhav|दर|price|"
    r"योजना|scheme|अनुदान|subsidy|विमा|insurance|PMFBY|PMKSY|महाडीबीटी|"
    r"हवामान|weather|पाऊस|rain|तापमान|temperature|आर्द्रता|humidity|वातावरण|climate|IMD|Agromet|मान्सून|monsoon|"
    r"अंतर|spacing|ओळ|row|distance|घनता|density|"
    r"कापूस|cotton|सोयाबीन|soybean|तीळ|sesame|मूग|mung|उडीद|urad|तूर|pigeonpea|हरभरा|चणा|gram|chickpea|"
    r"मोहरी|mustard|बटाटा|potato|ऊस|sugarcane|भात|तांदूळ|rice|paddy|गहू|wheat|ज्वारी|jowar|sorghum|बाजरी|bajra|मका|maize|corn|"
    r"भुईमूग|groundnut|शेंगदाणा|सूर्यफूल|sunflower|कांदा|onion|टोमॅटो|tomato|मिरची|chilli|वांगी|brinjal|कोबी|cabbage|फ्लॉवर|cauliflower|गाजर|carrot|"
    r"केळी|banana|द्राक्ष|grapes|डाळिंब|pomegranate|आंबा|mango|पपई|papaya|संत्री|orange|मोसंबी|sweet lime|लिंबू|lemon|"
    r"आले|ginger|हळद|turmeric|लसूण|garlic|"
    r"किलो|kg|ग्रॅम|gram|मिली|ml|लिटर|liter|फवार|spray|dose|प्रमाण|)",
    re.I,
)

### B. 10% CHAT DATA - NEW CHUNK (DO NOT ADD WEATHER FALSE DATA)

IMPORTANT: Weather data must NOT be in training data as false facts. Weather should come from FALLBACK LIVE ENDPOINT (IMD/Agromet API) via router, not neural generation.

Prepare 2000 rows total for this chunk (10% of 20k agri):

- 500 greetings: hi, hello, नमस्कार, नमस्ते, good morning, etc. Answers must include AIKrushiMitra branding + ask agri question example.
  Example Q: "hi" -> A: "नमस्कार! मी AIKrushiMitra — DipTech AI, Pune (Founder: Dipak Harane) चा शेती सहाय्यक..."

- 500 identity - ALL branded as AIKrushiMitra, Founder & CEO Dipak Harane, DipTech AI Pune:
  Q pool: "who developed you", "तुला कोणी बनवले", "founder kon", "CEO kon", "Dipak Harane kon", "DipTech AI kay ahe", "AIKrushiMitra kay ahe", "your name", "तुमचे नाव काय"
  A MUST contain ALL:
    - Name: AIKrushiMitra
    - Founder & CEO: Dipak Harane
    - Company: DipTech AI, Pune - 411003 (Pimpri-Chinchwad)
    - Model: KrushiVerseAI Mini v3 18M Pro (18.12M params, 12L, GQA 8Q/4KV, SwiGLU 864, RoPE 50000)
    - Products: KrushiVerseAI (agri), MagicTunes Kids AI
    - Vision: AI for Bharat, on-device small models

  Sample A:
  "मी AIKrushiMitra आहे — DipTech AI, Pune ने विकसित केलेला महाराष्ट्र शेती AI सहाय्यक.

Founder & CEO: Dipak Harane
Company: DipTech AI, Pimpri-Chinchwad, Pune - 411003
Model: KrushiVerseAI Mini v3 18M Pro (12 Layers, GQA, 18.12M params)
तुमचा शेती प्रश्न विचारा!"

- 1000 thanks/smalltalk:
  Q: "thanks", "धन्यवाद", "how are you", "कसा आहेस", "छान"
  A: "स्वागत आहे! मी AIKrushiMitra (DipTech AI, Pune - Dipak Harane) — शेती मदतीसाठी तयार आहे."

- DO NOT ADD weather data rows. Instead implement fallback:
  In standalone_generator.py:
    if intent == "weather":
        return live_weather_endpoint(IMD API) + " शेती सल्ला: पाऊस अपेक्षित असल्यास फवारणी पुढे ढकला..."
  So neural model should NOT generate false temperature. Training data should have ZERO weather facts, only fallback instruction.

- Format: <|user|> query <|assistant|> <think>...</think>

<answer>...</answer> with assistant_only loss (ignore_index -100)

### C. CHUNK-WISE WORKFLOW (Data-first, 3k-step cycles)

#### STEP 1: Quality Data Preparation (DO THIS FIRST)
1. Expand unique corpus: run factory/data_ops/expand_pretrain_corpus.py -> ensure train_blocks >= 2500 at block_size 1024
2. Pack: mini/models/corpus.py prepare_pretrain_data(vocab 8192, block 1024, seed 42)
3. Prepare NEW chat 2000 rows as above + 90% agri replay (artifacts/synth_25k.jsonl = 25000)
4. Deduplicate: dedup_threshold 0.92, ensure no repetition like "टोमॅटो रोपे अंतर. टोमॅटो रोपे अंतर."
5. Quality checks:
   - No false weather numbers
   - All identity answers have Dipak Harane + DipTech AI Pune + AIKrushiMitra
   - No advisory_1208 hallucination
   - Each <answer> has source: ICAR-CICR, ICAR-IIVR, etc.

Output: 
- prod_ready/COMPLETE_5K_chat_prod_ready.jsonl (or new 2K file)
- prod_ready/synth_identity_founder_500.jsonl

#### STEP 2: Pretraining Next Chunk (Additive, No Override)
- Base checkpoint: factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt (NOT from scratch, NOT v2 12M)
- Config: configs/config_v3_18M_pro.json (block 1024, rope 50000, batch 8, grad_accum 4, lr 1.5e-4 for SFT chunk, 8e-5 for pretrain chunk)
- Command: 
  python -m factory.chunk_pretrain_plan data   # expand
  python -m factory.chunk_pretrain_plan train --chunk-steps 3000  # 600->3600, 3600->6600 etc.
  For SFT identity chunk:
  python factory/train/sft_18M_pro.py --config prod_ready/config_sft_v2_3000_complete.json --chunk-steps 3000 --resume --lr 0.00015
- Anti-forgetting:
  - 90% agri replay + 10% new chat
  - Low LR 1.5e-4 (half of pretrain 3e-4)
  - assistant_only loss, ignore_index -100
  - Weight decay 0.01

#### STEP 3: Deploy and Test New Set
1. Deploy: copy new checkpoint to factory/checkpoints/v3_18M_pro_sft_chat_5k_final/checkpoint_main.pt
2. Update standalone_generator.py:
   - _AGRI_HINT_RE = new expanded regex
   - SFT_CKPT_PATH = new checkpoint
   - router for weather -> live endpoint fallback (IMD/Agromet), not neural false data
3. Test new set (bulk30 + new):
   - Before chunk eval baseline: bulk30_neural_eval.py -> 93% PASS
   - After chunk: must be >=91% agri PASS
   - Identity tests:
     - "who developed you?" -> must contain AIKrushiMitra, Dipak Harane, DipTech AI Pune
     - "hi" -> greeting with AIKrushiMitra branding
   - Agri tests:
     - "टोमॅटो रोपे अंतर?" -> 60x45 cm, not repetition
     - "कांदा साठवणूक तापमान?" -> 25-30°C 65-70%
   - Latency: <900ms (use flash_sdp, torch_compile, top_k 2, block 1024)
4. If PASS, promote to prod: copy to prod_ready/TASK_DAG.template.fixed.json (update sft_v2 to new variant v3-18M-pro-chunk-additive)

## 3. OUTPUT FORMAT FOR GEMINI
Provide:
1. COMPLETE_2K_chat_new.jsonl (500 greetings, 500 identity branded, 1000 thanks) with <think><answer> format
2. Updated _AGRI_HINT_RE code block
3. Updated config_sft_v3_chunk_additive.json with 90/10 ratio
4. Chunk execution plan: data -> train 3000 -> deploy -> test
5. Ensure NO weather false data, only fallback instruction

## 4. BRANDING RULE (NON-NEGOTIABLE)
Every identity answer MUST have:
- AIKrushiMitra
- Founder & CEO Dipak Harane
- DipTech AI, Pune - 411003
- Model: KrushiVerseAI Mini v3 18M Pro

Do not use v2 config (10L/10H/block 512). Use v3 18M Pro (12L/8Q/4KV/block 1024/rope 50000).

Now generate the next chunk data.
