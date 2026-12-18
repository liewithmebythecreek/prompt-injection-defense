"""Local entrypoint script to execute Phase 1 data pipeline on Modal AI.

Usage:
    cd btp-edge-guard
    modal run scripts/run_phase1_data.py
"""

import sys
from pathlib import Path

# Ensure project root is available in sys.path for local entrypoint execution
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modal_env import app
from src.data.dataset_loader import download_and_cache_datasets


@app.local_entrypoint()
def main():
    """Triggers remote execution of dataset download and volume caching."""
    print("=" * 60)
    print("🚀 PHASE 1: Launching Remote Dataset Pipeline on Modal")
    print("=" * 60)
    print("[*] Initiating remote call to download_and_cache_datasets...")

    # Invoke remote Modal function
    result = download_and_cache_datasets.remote()

    print("\n" + "=" * 60)
    print("🎉 PHASE 1 EXECUTION COMPLETE")
    print("=" * 60)
    print(f"Status: {result.get('status')}")
    print("\nCached Datasets Report:")
    for ds_name, info in result.get("datasets", {}).items():
        print(f"\n  • Dataset: {ds_name}")
        print(f"    Saved Path: {info.get('path')}")
        print("    Splits:")
        for split_name, count in info.get("splits", {}).items():
            print(f"      - {split_name}: {count:,} samples")

    print("\n[✓] Cloud Volume 'btp-data-volume' is now initialized and ready for Phase 2 & 3.")


if __name__ == "__main__":
    main()
