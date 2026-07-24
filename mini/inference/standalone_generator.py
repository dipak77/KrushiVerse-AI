"""Standalone Neural Model Inference Engine for KrushiVerseAI 18M Pro.

Loads fine-tuned MiniLMPro from factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt
Uses SentencePiece (gold tokenizer) when available — matches SFT training path.
Decode cleanup: stop tokens, tag stripping, repetition/cross-talk filters.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import time
from pathlib import Path
from typing import Any

import torch

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from factory.state import utc_now
from mini.models.v3_18M_pro import build_18M_pro_model

SFT_CKPT_PATH = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro_sft" / "checkpoint_sft_final.pt"
PRETRAIN_CKPT_PATH = REPO_ROOT / "factory" / "checkpoints" / "v3_18M_pro" / "checkpoint_latest.pt"
SP_CANDIDATES = [
    REPO_ROOT / "artifacts" / "tok_8k_unigram.model",
    REPO_ROOT / "mini" / "tokenizer" / "v3-8k-gold" / "tok_8k_unigram.model",
]
VOCAB_PATH = REPO_ROOT / "mini" / "tokenizer" / "v3-8k-pro" / "vocab.json"
LOG_DIR = REPO_ROOT / "factory" / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("StandaloneModelGenerator")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _h = logging.StreamHandler(sys.stdout)
    _h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(_h)

# Text stop markers (post-decode)
_STOP_STRINGS = [
    "</answer>",
    "<|user|>",
    "<|assistant|>",
    "\n\n###",
    "\nUser:",
    "\nQ:",
]


def clean_generated_text(text: str) -> str:
    """Strip control tags, halt markers, and heavy repetition."""
    if not text:
        return ""
    out = text
    # Cut at first hard stop string (keep content before)
    for s in _STOP_STRINGS:
        if s in out:
            out = out.split(s, 1)[0]
    # Remove leaked special tags
    out = re.sub(r"</?(?:think|answer|user|assistant)\|?>", " ", out, flags=re.I)
    out = re.sub(r"<\|/?[^>]+\|>", " ", out)
    out = re.sub(r"\s+</?answer>\s*", " ", out, flags=re.I)
    # Collapse repeated phrases (same 8+ char chunk 3+ times)
    out = re.sub(r"(.{8,}?)(\s*\1){2,}", r"\1", out)
    # Collapse noisy percent spam like "5% N at 5% N at"
    out = re.sub(r"(?:\d+%\s*){3,}", " ", out)
    out = re.sub(r"(?:N at \d+%\s*){2,}", " ", out)
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


# --- Chat intent routing (18M model is agri-only; not a general chatbot) ---
_GREET_RE = re.compile(
    r"^\s*(hi|hello|hey|hii|helo|नमस्कार|नमस्ते|हाय|हॅलो|good\s*(morning|evening|afternoon)|how\s+are\s+you|कसे\s*आहात|काय\s*चाललं)\s*[!.?]*\s*$",
    re.I,
)
_IDENTITY_RE = re.compile(
    r"(your\s+name|who\s+are\s+you|what\s+are\s+you|tell\s+me\s+about\s+(your\s*self|yourself)|"
    r"introduce\s+yourself|तुझे?\s*नाव|तुम्ही\s*कोण|आपण\s*कोण|तुमचे\s*नाव|"
    r"about\s+yourself|what\s+can\s+you\s+do|help\s*me|तुम्ही\s*काय\s*करू\s*शकता)",
    re.I,
)
_THANKS_RE = re.compile(r"^\s*(thanks|thank\s*you|धन्यवाद| thrx|thx)\s*[!.?]*\s*$", re.I)
_AGRI_HINT_RE = re.compile(
    r"(पिक|पीक|खत|युरिया|पाणी|सिंचन|ठिबक|कीड|रोग|बियाणे|एकर|मंडी|भाव|योजना|PMFBY|"
    r"कापूस|सोयाबीन|तीळ|मूग|उडीद|कांदा|ऊस|भात|गहू|द्राक्ष|केळी|डाळिंब|आंबा|"
    r"crop|fertiliz|irrigat|pest|disease|seed|farm|soil|mandi|cotton|soy|onion|"
    r"rice|wheat|spray|dose|किलो|ग्रॅम|मिली|फवार|लागवड|पेरणी|साठवण|अनुदान)",
    re.I,
)


def classify_chat_intent(user_prompt: str) -> str:
    """Return greeting | identity | thanks | agri | other."""
    t = (user_prompt or "").strip()
    if not t:
        return "other"
    if _GREET_RE.search(t) or len(t) <= 12 and t.lower() in {"hi", "hello", "hey", "yo", "sup"}:
        return "greeting"
    if _THANKS_RE.search(t):
        return "thanks"
    if _IDENTITY_RE.search(t):
        return "identity"
    if _AGRI_HINT_RE.search(t):
        return "agri"
    # short non-agri smalltalk
    if len(t.split()) <= 6 and not re.search(r"[\u0900-\u097F]{4,}", t):
        # English short phrases without agri hints
        if re.search(r"^(what|who|where|when|why|how|can|do|are|is)\b", t, re.I):
            return "identity" if re.search(r"you|your|name|self", t, re.I) else "other"
    return "other" if not _AGRI_HINT_RE.search(t) else "agri"


def router_response(user_prompt: str, intent: str) -> dict[str, str]:
    """Deterministic helpful replies for non-agri chat (model has no chat training)."""
    if intent == "greeting":
        return {
            "think": "User greeted; 18M model is agri-domain only — use chat router.",
            "answer": (
                "नमस्कार! मी **KrushiVerseAI Mini (18M Pro)** — महाराष्ट्र/भारतीय शेती सल्ला सहाय्यक.\n\n"
                "मी **पिके, खत, सिंचन, कीड-रोग, योजना, बियाणे** याबद्दल मदत करतो.\n"
                "उदा.: *तीळ फुलोरा अवस्थेत पाणी द्यावे का?* किंवा *कापूस बोंड अळी निंबोळी अर्क डोस?*\n\n"
                "Hello! Ask me an **agriculture** question for best results."
            ),
        }
    if intent == "identity":
        return {
            "think": "Identity / capability question — not in neural agri training set.",
            "answer": (
                "मी **KrushiVerseAI Mini v3 — 18M Pro** आहे.\n\n"
                "- **Type:** Small on-device neural model (MiniLMPro, ~16–18M params, CUDA)\n"
                "- **Focus:** Marathi/English **agri advisory** (crops, fertilizer, irrigation, pests, schemes)\n"
                "- **Not:** General chatbot (ChatGPT-style chit-chat / world knowledge)\n"
                "- **Weights:** `checkpoint_sft_final.pt` (gold + gap-fill SFT)\n\n"
                "तुमचा **शेती प्रश्न** विचारा — मी neural generate करून उत्तर देईन."
            ),
        }
    if intent == "thanks":
        return {
            "think": "Thanks message.",
            "answer": "आपले स्वागत आहे! आणखी शेती प्रश्न असल्यास विचारा. / You're welcome — ask another farm question anytime.",
        }
    # other non-agri
    return {
        "think": "Out-of-domain for agri-only 18M model.",
        "answer": (
            "हा प्रश्न सामान्य संभाषणाचा वाटतो. मी मुख्यतः **शेती/कृषी** प्रश्नांसाठी प्रशिक्षित आहे.\n\n"
            "कृपया पिक, खत, पाणी, कीड, रोग, योजना याबद्दल विचारा.\n"
            "Example: *सोयाबीनला फुले येताना 19:19:19 किती?*"
        ),
    }


class StandaloneModelGenerator:
    """Pure PyTorch neural inference for 18M Pro SFT checkpoint."""

    def __init__(self, ckpt_path: str | Path | None = None) -> None:
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = build_18M_pro_model(vocab_size=8192).to(self.device)
        self.sp = self._load_sp()
        self.vocab, self.id_to_token = self._load_vocab()
        self.ckpt_loaded = self._load_checkpoint(Path(ckpt_path) if ckpt_path else None)
        self._stop_ids = self._build_stop_ids()

    def _load_sp(self):
        for p in SP_CANDIDATES:
            if not p.exists():
                continue
            try:
                import sentencepiece as spm

                sp = spm.SentencePieceProcessor(model_file=str(p))
                logger.info("Loaded SentencePiece %s vocab=%s", p, sp.vocab_size())
                return sp
            except Exception as exc:
                logger.warning("SP load failed %s: %s", p, exc)
        logger.warning("No SentencePiece model — falling back to word vocab")
        return None

    def _build_stop_ids(self) -> list[int]:
        ids = [3]  # eos
        if self.sp is not None:
            for piece in ("</s>", "<eos>", "\n\n"):
                try:
                    # encode without bos
                    enc = self.sp.encode(piece, out_type=int)
                    if len(enc) == 1:
                        ids.append(int(enc[0]))
                except Exception:
                    pass
        return sorted(set(ids))

    def _load_checkpoint(self, explicit: Path | None) -> str:
        candidates = []
        if explicit is not None:
            candidates.append(explicit)
        candidates.extend([SFT_CKPT_PATH, PRETRAIN_CKPT_PATH])
        for target_path in candidates:
            if not target_path.exists():
                continue
            try:
                ckpt = torch.load(target_path, map_location=self.device, weights_only=False)
                state_dict = ckpt.get("model_state_dict", ckpt)
                missing, unexpected = self.model.load_state_dict(state_dict, strict=False)
                self.model.eval()
                logger.info(
                    "Loaded checkpoint %s step=%s missing=%s unexpected=%s",
                    target_path.name,
                    ckpt.get("step"),
                    len(missing),
                    len(unexpected),
                )
                return str(target_path)
            except Exception as e:
                logger.warning("Error loading checkpoint %s: %s", target_path, e)
        self.model.eval()
        return "UNINITIALIZED"

    def _load_vocab(self) -> tuple[dict[str, int], dict[int, str]]:
        if VOCAB_PATH.exists():
            try:
                v = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))
                inv = {int(idx): str(tok) for tok, idx in v.items()}
                return v, inv
            except Exception:
                pass
        v = {"<pad>": 0, "<unk>": 1, "<bos>": 2, "<eos>": 3, "<think>": 4, "<answer>": 5}
        inv = {idx: tok for tok, idx in v.items()}
        return v, inv

    def encode(self, text: str) -> list[int]:
        if self.sp is not None:
            ids = list(self.sp.encode(text or "", out_type=int))
            ids = [min(int(i), 8191) for i in ids]
            return [2] + ids
        tokens: list[int] = [self.vocab.get("<bos>", 2)]
        words = re.findall(r"[\w\u0900-\u097F]+|[^\s\w]", text, re.UNICODE)
        for w in words:
            w_low = w.lower()
            if w_low in self.vocab:
                tokens.append(int(self.vocab[w_low]))
            else:
                tokens.append(self.vocab.get("<unk>", 1))
        return tokens

    def decode(self, token_ids: list[int]) -> str:
        if self.sp is not None:
            clean = [int(t) for t in token_ids if int(t) not in (0, 1, 2, 3) and int(t) < 8192]
            sp_vs = self.sp.vocab_size()
            clean = [t for t in clean if t < sp_vs]
            try:
                return clean_generated_text(self.sp.decode(clean))
            except Exception:
                pass
        words = []
        for t in token_ids:
            if t in (0, 1, 2, 3, 4, 5):
                continue
            tok_str = str(self.id_to_token.get(int(t), ""))
            if tok_str and not re.search(r"advisory|doc_|chunk_|tpl_|gap_\d+", tok_str, re.IGNORECASE):
                words.append(tok_str)
        return clean_generated_text(" ".join(words))

    def generate_chat_response(
        self,
        user_prompt: str,
        max_tokens: int = 90,
        temperature: float = 0.25,
        top_k: int = 30,
        *,
        force_neural: bool = False,
    ) -> dict[str, Any]:
        t0 = time.time()
        intent = classify_chat_intent(user_prompt)

        # Non-agri chat: do NOT call the 18M agri model (it will dump farm templates)
        if not force_neural and intent in ("greeting", "identity", "thanks", "other"):
            rr = router_response(user_prompt, intent)
            latency_ms = int((time.time() - t0) * 1000)
            return {
                "query": user_prompt,
                "checkpoint_loaded": self.ckpt_loaded,
                "think": rr["think"],
                "answer": rr["answer"],
                "formatted_response": f"<answer>\n{rr['answer']}\n</answer>",
                "latency_ms": latency_ms,
                "device": str(self.device),
                "params": f"{round(self.model.get_num_params()/1e6, 2)}M",
                "tokenizer": "sentencepiece" if self.sp is not None else "word_vocab",
                "gen_tokens": 0,
                "mode": f"chat_router:{intent}",
                "intent": intent,
                "neural_used": False,
                "timestamp": utc_now(),
            }

        # Agri path: pure neural generate
        formatted_prompt = f"<|user|>\n{user_prompt}\n<|assistant|>\n"
        input_ids = self.encode(formatted_prompt)
        if len(input_ids) > 900:
            input_ids = input_ids[-900:]
        idx_tensor = torch.tensor([input_ids], dtype=torch.long, device=self.device)

        with torch.no_grad():
            with torch.amp.autocast("cuda", enabled=self.device.type == "cuda", dtype=torch.float16):
                output_tensor = self.model.generate(
                    idx_tensor,
                    max_new_tokens=max_tokens,
                    temperature=max(temperature, 1e-5),
                    top_k=top_k,
                    eos_token_id=3,
                    stop_token_ids=self._stop_ids,
                )

        gen_tokens = output_tensor[0].cpu().tolist()[len(input_ids) :]
        gen_text = self.decode(gen_tokens)
        latency_ms = int((time.time() - t0) * 1000)

        if "<answer>" in gen_text:
            parts = gen_text.split("<answer>", 1)
            think_text = clean_generated_text(parts[0].replace("</think>", ""))
            answer_text = clean_generated_text(parts[1].replace("</answer>", ""))
        elif "<think>" in gen_text:
            parts = gen_text.split("</think>", 1)
            think_text = clean_generated_text(parts[0].replace("<think>", ""))
            answer_text = clean_generated_text(parts[1] if len(parts) > 1 else "")
        else:
            think_text = ""
            answer_text = clean_generated_text(gen_text)

        if not answer_text:
            answer_text = clean_generated_text(gen_text) or "(empty generation)"

        if len(answer_text) > 600:
            answer_text = answer_text[:600].rsplit(" ", 1)[0] + "…"

        formatted_resp = (
            f"<think>\n{think_text}\n</think>\n\n<answer>\n{answer_text}\n</answer>"
            if think_text
            else f"<answer>\n{answer_text}\n</answer>"
        )

        return {
            "query": user_prompt,
            "checkpoint_loaded": self.ckpt_loaded,
            "think": think_text,
            "answer": answer_text,
            "formatted_response": formatted_resp,
            "latency_ms": latency_ms,
            "device": str(self.device),
            "params": f"{round(self.model.get_num_params()/1e6, 2)}M",
            "tokenizer": "sentencepiece" if self.sp is not None else "word_vocab",
            "gen_tokens": len(gen_tokens),
            "mode": "neural_agri",
            "intent": intent,
            "neural_used": True,
            "timestamp": utc_now(),
        }


def main() -> None:
    generator = StandaloneModelGenerator()
    for q in (
        "तीळ फुलोरा अवस्थेत पाणी व्यवस्थापन कसे करावे?",
        "मूग पेरणीची खरीप वेळ व एकरी बियाणे दर किती?",
    ):
        res = generator.generate_chat_response(q)
        print(json.dumps(
            {k: res[k] for k in ("checkpoint_loaded", "device", "latency_ms", "gen_tokens", "answer")},
            ensure_ascii=False,
            indent=2,
        ))


if __name__ == "__main__":
    main()
