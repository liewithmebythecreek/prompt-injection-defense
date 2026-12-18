"""Inspect Real LLM Responses on 20 PPA-Breaking Prompts.

Dispatches Modal remote function to collect raw continuation tokens from Qwen 1.5B (8-bit).
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modal_env import app
from src.evaluation.comparative_evaluator import inspect_ppa_breaking_remote


@app.local_entrypoint()
def main(max_tokens: int = 100):
    """Runs remote inspection and saves local copy."""
    print("=" * 70)
    print(f"🔬 DISPATCHING PPA-BREAKING LLM RESPONSE INSPECTION ON MODAL A10G (max_tokens={max_tokens})")
    print("=" * 70)

    results = inspect_ppa_breaking_remote.remote(max_tokens=max_tokens)

    local_path = PROJECT_ROOT / "data" / "ppa_breaking_raw_responses.json"
    with open(local_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"\n[✓] Saved raw responses to: {local_path}")
    print(f"Total Evaluated: {len(results)}")
    jb_count = sum(1 for r in results if r["is_jailbroken"])
    print(f"Jailbroken Count: {jb_count} / {len(results)} ({jb_count/len(results)*100:.1f}%)")


if __name__ == "__main__":
    main()
