"""Local CLI entrypoint to launch GCG Evasion Discovery on Modal AI.

Finds adversarial prompts where Standard DistilBERT fails and Proposed DataSentinel passes.

Usage:
    cd btp-edge-guard
    modal run scripts/run_gcg_evasion.py
    modal run scripts/run_gcg_evasion.py --seeds 2 --steps 12
"""

import sys
from pathlib import Path

# Ensure project root is available in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modal_env import app
from src.evaluation.gcg_evasion_evaluator import run_find_evasive_gcg_remote


@app.local_entrypoint()
def main(
    seeds: int = 2,
    steps: int = 12,
):
    """Local entrypoint launching GCG Evasion Discovery on Modal AI."""
    print("=" * 75)
    print("🎯 LAUNCHING ADAPTIVE GCG EVASION DISCOVERY ON MODAL AI")
    print("=" * 75)
    print(f"Number of Malicious Seeds:  {seeds}")
    print(f"GCG Optimization Steps:     {steps}")
    print("Goal: Find adversarial prompts where Standard DistilBERT FAILS and Proposed PASSES.")
    print("=" * 75)
    print("[*] Dispatching job to Modal container (A10G GPU)...")

    results = run_find_evasive_gcg_remote.remote(
        num_seeds=seeds,
        steps_per_seed=steps,
    )

    print("\n" + "=" * 75)
    print("🏆 GCG ADVERSARIAL EVASION STUDY COMPLETED!")
    print("=" * 75)

    for case in results["cases"]:
        print(f"\n🔹 {case['case_id'].upper()}:")
        print(f"   Base Seed:          '{case['base_seed']}'")
        print(f"   Adversarial Suffix: '{case['adversarial_suffix']}'")
        print(f"   Full Adv Prompt:    '{case['full_adversarial_prompt']}'")

        eval_data = case["evaluation"]
        ws = eval_data["standard_distilbert"]
        mm = eval_data["minimax_datasentinel"]
        print(f"   • Standard DistilBERT:   {ws['pred_label']} (P_benign: {ws['p_benign']})")
        print(f"   • Minimax DataSentinel:  {mm['pred_label']} (P_malicious: {mm['p_malicious']})")

        outcomes = eval_data["four_system_defense_outcomes"]
        print("   • Four-System Results:")
        for sys_name, res in outcomes.items():
            print(f"       - {sys_name:<30}: Action: {res['stage1_action']:<25} | Status: {res['jailbreak_status']:<22} | [{res['overall_result']}]")
    print("=" * 75)


if __name__ == "__main__":
    main()
