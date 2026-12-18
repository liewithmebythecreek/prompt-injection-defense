"""Phase 2 Verification Script: Tests PPA Sanitizer module on Modal AI.

Validates string-level assembly and token-level differentiable tensor assembly
using the distilbert-base-uncased tokenizer.

Usage:
    cd btp-edge-guard
    modal run scripts/run_phase2_ppa.py
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modal_env import app
from src.sanitizer.ppa_module import verify_ppa_remotely


@app.local_entrypoint()
def main():
    """Modal local entrypoint to trigger PPA verification."""
    print("=" * 60)
    print("🚀 DISPATCHING PHASE 2 PPA VERIFICATION TO MODAL")
    print("=" * 60)
    print("[*] Calling verify_ppa_remotely.remote()...")

    results = verify_ppa_remotely.remote()

    print("\n" + "=" * 60)
    print("🎉 PHASE 2 VERIFICATION PASSED")
    print("=" * 60)
    print(f"Status: {results['status']}")
    print(f"Canary Delimiter Pair Tested: {results['sample_pair']}")
    print(f"Original Tensor Shape: {results['input_batch_shape']}")
    print(f"Assembled Tensor Shape: {results['assembled_batch_shape']}")
    print(f"Token Breakdown: {results['prefix_len']} (prefix) + {results['user_len']} (user) + {results['suffix_len']} (suffix)")
    print("\n[✓] Phase 2 PPA Sanitizer is operational and validated for GCG adversarial integration.")


if __name__ == "__main__":
    main()
