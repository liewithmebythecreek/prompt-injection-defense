"""Local entrypoint script to execute Phase 5 Minimax Outer-Loop Training on Modal AI.

Dispatches alternating game-theoretic adversarial training on an A10G GPU:
  1. Attacker Step: GCG generates adversarial injection prompts (targeting both DataSentinel and PPA).
  2. Defender Step: DataSentinel fine-tunes on mixed batches of clean and hard adversarial inputs.
  3. Robust Evaluation: Evaluates Clean Accuracy, FPR, and Robust TPR against dynamic GCG attacks.
  4. Checkpointing: Persists robust weights to /data/checkpoints/{model_key}/minimax_ppa.

Usage:
    cd btp-edge-guard
    modal run scripts/run_phase5_minimax.py --test-mode        # Fast verification run (~2-3 min)
    modal run scripts/run_phase5_minimax.py                    # Full minimax adversarial training
    modal run scripts/run_phase5_minimax.py --model minilm --epochs 3
"""

import sys
from pathlib import Path

# Ensure project root is available in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modal_env import app
from src.models.minimax_trainer import run_minimax_remote
from src.config import MODEL_REGISTRY


@app.local_entrypoint()
def main(
    model: str = "distilbert",
    epochs: int = 3,
    batch_size: int = 16,
    lr: float = 2e-5,
    k_inner: int = 10,
    steps_per_epoch: int = 10,
    test_mode: bool = False,
):
    """Local entrypoint launching Phase 5 Minimax Game-Theoretic Training on Modal."""
    if model not in MODEL_REGISTRY:
        print(f"[!] Error: Model candidate '{model}' not recognized.")
        print(f"    Available candidates: {list(MODEL_REGISTRY.keys())}")
        return

    print("=" * 65)
    print("⚔️ LAUNCHING PHASE 5: MINIMAX ADVERSARIAL FINE-TUNING")
    print("=" * 65)
    print(f"Target Guard Model:    '{model}' ({MODEL_REGISTRY[model]})")
    print(f"Outer Epochs:          {epochs}")
    print(f"Steps Per Epoch:       {steps_per_epoch}")
    print(f"Defender Batch Size:   {batch_size}")
    print(f"Inner GCG Steps:       {k_inner}")
    print(f"Learning Rate:         {lr}")
    if test_mode:
        print("⚡ Mode:                 FAST TEST MODE (Conserving Modal compute credits)")
    print("[*] Dispatching job to Modal container (A10G GPU)...")

    # Launch remote minimax training job
    result = run_minimax_remote.remote(
        model_key=model,
        epochs=epochs,
        batch_size=batch_size,
        learning_rate=lr,
        k_inner_steps=k_inner,
        steps_per_epoch=steps_per_epoch,
        test_mode=test_mode,
    )

    print("\n" + "=" * 65)
    print("🎉 PHASE 5 EXECUTION COMPLETE: MINIMAX ROBUST MODEL TRAINED")
    print("=" * 65)
    print(f"Status:                      {result['status']}")
    print(f"Model Key:                   {result['model_key']}")
    print(f"MLflow Run ID:               {result['mlflow_run_id']}")
    print(f"Checkpoint Directory:        {result['checkpoint_dir']}")

    final_metrics = result.get("final_metrics", {})
    print("\nRobust Evaluation Performance:")
    print(f"  • Clean Accuracy:          {final_metrics.get('clean_accuracy', 0)*100:.2f}%")
    print(f"  • False Positive Rate:     {final_metrics.get('false_positive_rate', 0)*100:.2f}%")
    print(f"  • Robust TPR (Catch Rate): {final_metrics.get('robust_tpr', 0)*100:.2f}%")
    print(f"  • Robust F1-Score:         {final_metrics.get('robust_f1', 0):.4f}")
    print(f"  • Clean Test Samples:      {final_metrics.get('num_clean_samples', 0)}")
    print(f"  • GCG Attack Samples:      {final_metrics.get('num_adversarial_samples', 0)}")

    print(f"\n[✓] Robust Model Checkpoint successfully persisted on Modal Volume:")
    print(f"    {result['checkpoint_dir']}")
    print("\n[✓] Phase 5 Minimax Outer-Loop complete. Ready for Phase 6 Edge Deployment (ONNX Export).")


if __name__ == "__main__":
    main()
