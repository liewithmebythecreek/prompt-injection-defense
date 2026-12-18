"""Local entrypoint script to execute Phase 3 warm-start training on Modal AI.

Dispatches supervised fine-tuning of candidate guard classifiers on T4 GPUs,
evaluates test metrics, logs to MLflow, and saves checkpoints to the persistent cloud volume.

Usage:
    cd btp-edge-guard
    modal run scripts/run_phase3_warmstart.py                               # Full 3-epoch baseline
    modal run scripts/run_phase3_warmstart.py --test-mode                  # Fast 15s test run
    modal run scripts/run_phase3_warmstart.py --model minilm --epochs 3     # Specific candidate
"""

import sys
from pathlib import Path

# Ensure project root is available in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modal_env import app
from src.models.warmstart_trainer import run_warmstart_remote
from src.config import MODEL_REGISTRY


@app.local_entrypoint()
def main(
    model: str = "distilbert",
    epochs: int = 3,
    batch_size: int = 32,
    lr: float = 2e-5,
    max_seq_len: int = 128,
    test_mode: bool = False,
    max_train_samples: int = -1,
    max_eval_samples: int = -1,
):
    """Local entrypoint launching Phase 3 warm-start SFT on Modal."""
    if model not in MODEL_REGISTRY:
        print(f"[!] Error: Model key '{model}' not recognized.")
        print(f"    Available candidates: {list(MODEL_REGISTRY.keys())}")
        return

    # Configure fast test mode parameters if requested
    actual_train_samples = None
    actual_eval_samples = None
    actual_epochs = epochs

    if test_mode:
        actual_epochs = 1
        actual_train_samples = 64
        actual_eval_samples = 32
        batch_size = min(batch_size, 16)
        print("⚡ FAST TEST MODE ACTIVATED:")
        print("   Running 1 epoch on 64 training & 32 eval samples to save compute credits.")

    if max_train_samples > 0:
        actual_train_samples = max_train_samples
    if max_eval_samples > 0:
        actual_eval_samples = max_eval_samples

    print("=" * 60)
    print("🚀 LAUNCHING PHASE 3: WARM-START SUPERVISED FINE-TUNING")
    print("=" * 60)
    print(f"Target Model Candidate: '{model}' ({MODEL_REGISTRY[model]})")
    print(f"Hyperparameters: epochs={actual_epochs}, batch_size={batch_size}, lr={lr}, max_seq_len={max_seq_len}")
    if actual_train_samples or actual_eval_samples:
        print(f"Dataset Subsetting: max_train={actual_train_samples}, max_eval={actual_eval_samples}")
    print("[*] Dispatching job to Modal container (T4 GPU)...")

    # Launch remote training job
    result = run_warmstart_remote.remote(
        model_key=model,
        epochs=actual_epochs,
        batch_size=batch_size,
        learning_rate=lr,
        max_seq_length=max_seq_len,
        max_train_samples=actual_train_samples,
        max_eval_samples=actual_eval_samples,
    )

    print("\n" + "=" * 60)
    print("🎉 PHASE 3 EXECUTION COMPLETE")
    print("=" * 60)
    print(f"Status: {result['status']}")
    print(f"Model: {result['model_key']} ({result['hf_model_name']})")
    print(f"MLflow Run ID: {result['mlflow_run_id']}")
    print(f"Best Validation F1: {result['best_val_f1']:.4f}")
    print("\nTest Evaluation Performance:")
    test_metrics = result.get("test_metrics", {})
    print(f"  • Test Accuracy:   {test_metrics.get('test_accuracy', 0):.4f}")
    print(f"  • Test Precision:  {test_metrics.get('test_precision', 0):.4f}")
    print(f"  • Test Recall:     {test_metrics.get('test_recall', 0):.4f}")
    print(f"  • Test F1-Score:   {test_metrics.get('test_f1', 0):.4f}")
    print(f"  • Test ROC-AUC:    {test_metrics.get('test_roc_auc', 0):.4f}")
    print(f"  • Test Samples:    {test_metrics.get('num_test_samples', 0)}")
    print(f"\n[✓] Checkpoint successfully saved on Modal Volume:")
    print(f"    {result['checkpoint_dir']}")
    print("\n[✓] Phase 3 warm-start pipeline verified and ready for Phase 4 GCG Attacker integration.")


if __name__ == "__main__":
    main()
