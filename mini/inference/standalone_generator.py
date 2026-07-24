"""Standalone Neural Model Inference Engine for KrushiVerseAI 18M Pro.

Loads fine-tuned MiniLMPro from factory/checkpoints/v3_18M_pro_sft/checkpoint_sft_final.pt
Uses SentencePiece (gold tokenizer) when available — matches SFT training path.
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


class StandaloneModelGenerator:
    """Pure PyTorch neural inference for 18M Pro SFT checkpoint."""

    def __init__(self, ckpt_path: str | Path | None = None) -> None:
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        # Always 8192 to match pretrain/SFT checkpoints
        self.model = build_18M_pro_model(vocab_size=8192).to(self.device)
        self.sp = self._load_sp()
        self.vocab, self.id_to_token = self._load_vocab()
        self.ckpt_loaded = self._load_checkpoint(Path(ckpt_path) if ckpt_path else None)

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
            # model emb is 8192; SP may be smaller — clamp
            ids = [min(int(i), 8191) for i in ids]
            return [2] + ids  # bos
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
            # drop specials
            clean = [int(t) for t in token_ids if int(t) not in (0, 1, 2, 3) and int(t) < 8192]
            # SP only knows ids < its vocab
            sp_vs = self.sp.vocab_size()
            clean = [t for t in clean if t < sp_vs]
            try:
                return self.sp.decode(clean)
            except Exception:
                pass
        words = []
        for t in token_ids:
            if t in (0, 1, 2, 3, 4, 5):
                continue
            tok_str = str(self.id_to_token.get(int(t), ""))
            if tok_str and not re.search(r"advisory|doc_|chunk_|tpl_|gap_\d+", tok_str, re.IGNORECASE):
                words.append(tok_str)
        return " ".join(words)

    def generate_chat_response(
        self,
        user_prompt: str,
        max_tokens: int = 150,
        temperature: float = 0.7,
    ) -> dict[str, Any]:
        t0 = time.time()
        formatted_prompt = f"<|user|>\n{user_prompt}\n<|assistant|>\n<think>\n"
        input_ids = self.encode(formatted_prompt)
        # context window safety
        if len(input_ids) > 900:
            input_ids = input_ids[-900:]
        idx_tensor = torch.tensor([input_ids], dtype=torch.long, device=self.device)

        with torch.no_grad():
            with torch.amp.autocast("cuda", enabled=self.device.type == "cuda", dtype=torch.float16):
                output_tensor = self.model.generate(
                    idx_tensor,
                    max_new_tokens=max_tokens,
                    temperature=max(temperature, 1e-5),
                    top_k=40,
                )

        gen_tokens = output_tensor[0].cpu().tolist()[len(input_ids) :]
        gen_text = self.decode(gen_tokens)
        latency_ms = int((time.time() - t0) * 1000)

        if "<answer>" in gen_text:
            parts = gen_text.split("<answer>", 1)
            think_text = parts[0].replace("</think>", "").strip()
            answer_text = parts[1].replace("</answer>", "").strip()
        else:
            think_text = gen_text[:200].strip()
            answer_text = gen_text.strip()

        if not answer_text:
            answer_text = gen_text.strip() or "(empty generation)"

        formatted_resp = f"<think>\n{think_text}\n</think>\n\n<answer>\n{answer_text}\n</answer>"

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
            "timestamp": utc_now(),
        }


def main() -> None:
    generator = StandaloneModelGenerator()
    res = generator.generate_chat_response("तीळ फुलोरा अवस्थेत पाणी व्यवस्थापन कसे करावे?")
    print(json.dumps({k: res[k] for k in ("checkpoint_loaded", "device", "latency_ms", "tokenizer", "answer")}, ensure_ascii=False, indent=2))
    print(res["formatted_response"][:800])


if __name__ == "__main__":
    main()
