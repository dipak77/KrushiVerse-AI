"""
Local Model Exploration & QA Eval Script
KrushiVerse-AI — 18M Pro SFT Checkpoint Exploration
"""

import sys
import io
from pathlib import Path

# Force UTF-8 output encoding on Windows console
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.inference.standalone_generator import StandaloneModelGenerator

def main():
    print("=" * 70)
    print("🌿 AI Krushi Mitra — Local Model & QA Evaluation Explorer")
    print("=" * 70)

    print("\n⏳ Initializing local StandaloneModelGenerator (18M Pro SFT)...")
    gen = StandaloneModelGenerator()
    print("✅ Model & Gold Tokenizer loaded successfully.\n")

    test_queries = [
        "कापसावरील गुलाबी बोंड अळीसाठी कोणती फवारणी करावी?",
        "सोयाबीन पिवळा मोझॅक आणि पांढरी माशी नियंत्रण उपाय सांगा",
        "पावसामुळे पाणी देणे थांबवावे का?",
        "ऊस पिकाला चिकण मातीत पाणी किती दिवसांनी द्यावे?",
        "बियाणे प्रक्रिया (Seed Treatment) कशी करावी?",
        "What is the best NPK fertilizer ratio for wheat?"
    ]

    for i, q in enumerate(test_queries, 1):
        print(f"\n{'─' * 70}")
        print(f"🌾 [Query {i}/6]: {q}")
        print(f"{'─' * 70}")
        
        res = gen.generate_chat_response(q, max_tokens=220, temperature=0.3)
        
        print("\n🧠 [CoT Reasoning / Think Step]:")
        print(res.get("think", "N/A"))
        
        print("\n🌱 [Model Direct Advisory Answer]:")
        print(res.get("answer", "N/A"))
        
        meta = res.get("meta", {})
        print(f"\n📊 [Meta]: Intent={meta.get('intent')} | Anchored={res.get('is_anchored')} | Latency={meta.get('latency_ms', 'N/A')}ms")

    print("\n" + "=" * 70)
    print("🎉 Exploration complete! Model generated all 6 responses locally.")
    print("=" * 70)

if __name__ == "__main__":
    main()
