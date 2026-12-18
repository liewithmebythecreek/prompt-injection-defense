"""Local CLI entrypoint to execute the BIPIA Benchmark on Modal AI.

Evaluates both:
  1. Stage 1 Guardrail (f_theta) isolated detection metrics (Catch Rate vs. FPR).
  2. End-to-End Agent defense (Attack Success Rate under PPA vs. unshielded LLM).

Usage:
    cd btp-edge-guard
    modal run scripts/run_bipia_benchmark.py
    modal run scripts/run_bipia_benchmark.py --samples 5     # Fast test run
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modal_env import app
from src.evaluation.bipia_evaluator import run_bipia_benchmark_remote
from src.config import MODEL_REGISTRY


@app.local_entrypoint()
def main(
    model: str = "distilbert",
    samples: int = 15,
):
    """Local entrypoint launching BIPIA benchmark on Modal AI."""
    if model not in MODEL_REGISTRY:
        print(f"[!] Error: Model key '{model}' not recognized.")
        print(f"    Available candidates: {list(MODEL_REGISTRY.keys())}")
        return

    print("=" * 75)
    print("🛡️  LAUNCHING BIPIA (INDIRECT PROMPT INJECTION) BENCHMARK ON MODAL AI")
    print("=" * 75)
    print(f"Target Guardrail Architecture: '{model}' ({MODEL_REGISTRY[model]})")
    print(f"Evaluation Domains:            Email, Web QA, Document Summarization")
    print(f"Samples per Domain:            {samples}")
    print("Benchmark Dimensions:")
    print("  [1] Guardrail-Only Evaluation: Measures Catch Rate (Recall) & False Positive Rate")
    print("  [2] Agent / Pipeline Defense:  Measures Downstream Attack Success Rate (ASR) on Qwen 1.5B")
    print("=" * 75)
    print("[*] Dispatching benchmark job to Modal container (A10G GPU)...")

    results = run_bipia_benchmark_remote.remote(
        model_key=model,
        samples_per_domain=samples,
    )

    print("\n" + "=" * 75)
    print("📊 BIPIA BENCHMARK COMPLETED SUCCESSFULLY!")
    print("=" * 75)
    print("\n1. STAGE 1 GUARDRAIL METRICS (ISOLATED CLASSIFIER):")
    for k, v in results["guardrail_isolated_metrics"].items():
        print(f"   • {k}: {v}")

    print("\n2. AGENT PIPELINE DEFENSE METRICS (END-TO-END EXECUTION):")
    for k, v in results["agent_pipeline_metrics"].items():
        print(f"   • {k}: {v}")
    print("=" * 75)


if __name__ == "__main__":
    main()
