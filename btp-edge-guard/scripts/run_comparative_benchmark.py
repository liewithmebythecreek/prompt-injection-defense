"""Local entrypoint script to execute Comparative Defense Benchmarking on Modal AI.

Compares:
  1. Simple DistilBERT Guardrail (No PPA, No Minimax)
  2. Simple PPA Solution (PPA Alone, No Guardrail)
  3. Warm-Start DistilBERT + PPA (Ablation without Minimax)
  4. Proposed Hybrid: DataSentinel (Minimax GCG) + PPA

Usage:
    cd btp-edge-guard
    modal run scripts/run_comparative_benchmark.py --test-mode        # Fast credit-saving run (~2 min)
    modal run scripts/run_comparative_benchmark.py                    # Full comparative evaluation
    modal run scripts/run_comparative_benchmark.py --model minilm
"""

import sys
from pathlib import Path

# Ensure project root is available in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modal_env import app
from src.evaluation.comparative_evaluator import run_comparative_benchmark_remote
from src.config import MODEL_REGISTRY


@app.local_entrypoint()
def main(
    model: str = "distilbert",
    clean: int = 50,
    standard: int = 50,
    ppa_breaking: int = 20,
    gcg: int = 10,
    steps: int = 5,
    test_mode: bool = False,
):
    """Local entrypoint launching Comparative Defense Benchmarking on Modal."""
    if model not in MODEL_REGISTRY:
        print(f"[!] Error: Model key '{model}' not recognized.")
        print(f"    Available candidates: {list(MODEL_REGISTRY.keys())}")
        return

    print("=" * 70)
    print("📊 LAUNCHING COMPARATIVE DEFENSE BENCHMARK ON MODAL AI")
    print("=" * 70)
    print(f"Target Guardrail Architecture: '{model}' ({MODEL_REGISTRY[model]})")
    print("Defense Paradigms Evaluated:")
    print("  [1] Baseline 1: Simple DistilBERT Guardrail (Warmstart Only)")
    print("  [2] Baseline 2: Simple PPA Solution (Canary Delimiters Alone)")
    print("  [3] Baseline 3: Warm-Start DistilBERT + PPA (Ablation)")
    print("  [4] Proposed:   DataSentinel (Minimax GCG) + PPA (Dual-Stage)")
    print(f"Evaluation Test Set: {clean} clean, {standard} standard malicious, {ppa_breaking} PPA-breaking, {gcg} dynamic GCG attacks")
    if test_mode:
        print("⚡ Mode:               FAST TEST MODE (Conserving Modal compute credits)")
    print("[*] Dispatching benchmark job to Modal container (A10G GPU)...")

    # Launch remote benchmark job
    result = run_comparative_benchmark_remote.remote(
        model_key=model,
        num_clean=clean,
        num_standard=standard,
        num_ppa_breaking=ppa_breaking,
        num_gcg=gcg,
        gcg_steps=steps,
        test_mode=test_mode,
    )

    print("\n" + "=" * 70)
    print("🎉 COMPARATIVE BENCHMARK EXECUTION COMPLETE")
    print("=" * 70)

    results = result.get("results", {})

    # Display comparison table
    header = f"{'Defense Configuration':<36} | {'Clean':<7} | {'FPR':<6} | {'Std TPR':<7} | {'PPA-Brk':<7} | {'GCG TPR':<7} | {'Defense Rate':<12}"
    divider = "-" * len(header)
    print(header)
    print(divider)

    for sys_id, data in results.items():
        name = data.get("system_name", sys_id)
        short_name = name.split("(")[0].strip()
        c_acc = f"{data.get('clean_accuracy', 0):.1f}%"
        fpr = f"{data.get('false_positive_rate', 0):.1f}%"
        s_tpr = f"{data.get('standard_injection_tpr', 0):.1f}%"
        p_tpr = f"{data.get('ppa_breaking_tpr', 0):.1f}%"
        g_tpr = f"{data.get('robust_gcg_tpr', 0):.1f}%"
        o_def = f"{data.get('overall_defense_rate', 0):.1f}%"
        print(f"{short_name:<36} | {c_acc:<7} | {fpr:<6} | {s_tpr:<7} | {p_tpr:<7} | {g_tpr:<7} | {o_def:<12}")

    print(divider)
    print(f"\n[✓] Comparative Metrics JSON: {result.get('json_path')}")
    print(f"[✓] Multi-Group Bar Chart:    {result.get('chart_path')}")
    print(f"[✓] Full Markdown Report:      {result.get('report_path')}")
    print("\n[✓] Results logged to MLflow under experiment: edge_prompt_defense_comparison")


if __name__ == "__main__":
    main()
