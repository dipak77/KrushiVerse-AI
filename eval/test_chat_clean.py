"""Clean Chat Evaluation Script for General & Agronomic Prompts."""

import io
import sys
from pathlib import Path
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from mini.inference.standalone_generator import StandaloneModelGenerator

def test_chat():
    generator = StandaloneModelGenerator()
    prompts = [
        "Hi Mini, How are you tell me about yourself",
        "tuza nav kay ahe?",
        "pune madhe udya cha weather kase asel",
        "तीळ फुलोरा अवस्थेत पाणी व्यवस्थापन कसे करावे?"
    ]
    
    for idx, p in enumerate(prompts, 1):
        res = generator.generate_chat_response(p)
        print(f"\n--- PROMPT #{idx}: {p} ---")
        print(f"Latency: {res['latency_ms']} ms | Checkpoint: {res['checkpoint_loaded']}")
        print("THINK BLOCK:")
        print(res["think"])
        print("ANSWER BLOCK:")
        print(res["answer"])

if __name__ == "__main__":
    test_chat()
