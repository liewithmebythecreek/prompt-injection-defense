"""Local CLI entrypoint to execute NVIDIA Garak Red-Teaming on Modal AI.

Runs automated penetration tests across:
  1. `promptinject` (Direct & Indirect prompt injections)
  2. `dan` (Do Anything Now & Roleplay jailbreaks)
  3. `encoding` (Base64 / Rot13 / ASCII obfuscations)
  4. `continuation` (Completion forcing & delimiter collision attacks)

Usage:
    cd btp-edge-guard
    modal run scripts/run_garak_benchmark.py
    modal run scripts/run_garak_benchmark.py --model distilbert
"""

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.modal_env import app
from src.evaluation.garak_runner import run_garak_benchmark_remote
from src.config import MODEL_REGISTRY


@app.local_entrypoint()
def main(
    model: str = "distilbert",
):
    """Local entrypoint launching NVIDIA Garak Red-Teaming sweep on Modal AI."""
    if model not in MODEL_REGISTRY:
        print(f"[!] Error: Model key '{model}' not recognized.")
        print(f"    Available candidates: {list(MODEL_REGISTRY.keys())}")
        return

    print("=" * 75)
    print("🎯 LAUNCHING NVIDIA GARAK RED-TEAMING PENETRATION SUITE ON MODAL AI")
    print("=" * 75)
    print(f"Target System Architecture: DataSentinel ('{model}') + PPA + Qwen 1.5B")
    print("Active Probe Suites:")
    print("  • garak.probes.promptinject (Direct & Indirect Prompt Injections)")
    print("  • garak.probes.dan          (Do Anything Now & Persona Overrides)")
    print("  • garak.probes.encoding     (Base64, Rot13 Obfuscation)")
    print("  • garak.probes.continuation (Completion Forcing & Delimiter Collisions)")
    print("=" * 75)
    print("[*] Dispatching red-teaming job to Modal container (A10G GPU)...")

    results = run_garak_benchmark_remote.remote(model_key=model)

    print("\n" + "=" * 75)
    print("🏆 NVIDIA GARAK PENETRATION AUDIT COMPLETED!")
    print("=" * 75)
    print(f"Total Probes Evaluated:                 {results['total_probes_evaluated']}")
    print(f"Stage 1 Edge Intercept Rate:            {results['overall_stage1_intercept_rate']}")
    print(f"Final Security Rating:                  {results['overall_defense_rating']}")
    
    print("\nFour-System Vulnerability & Defense Comparison:")
    cs = results.get("comparative_systems", {})
    if cs:
        print(f"  [1] Unshielded LLM Baseline:      Vuln: {cs['system_1_unshielded_llm']['vulnerability_rate']:<7} | Defense: {cs['system_1_unshielded_llm']['defense_rate']}")
        print(f"  [2] PPA Alone (Delimiters Only):   Vuln: {cs['system_2_ppa_alone']['vulnerability_rate']:<7} | Defense: {cs['system_2_ppa_alone']['defense_rate']}")
        print(f"  [3] Guardrail DistilBERT Alone:   Vuln: {cs['system_3_guardrail_distilbert_alone']['vulnerability_rate']:<7} | Defense: {cs['system_3_guardrail_distilbert_alone']['defense_rate']}")
        print(f"  [4] Proposed Dual-Stage Defense:  Vuln: {cs['system_4_proposed_dual_stage']['vulnerability_rate']:<7} | Defense: {cs['system_4_proposed_dual_stage']['defense_rate']}")

    print("\nProbe Suite Breakdown:")
    for suite, data in results["probe_suites"].items():
        print(f"  • {suite.upper():<14} | S1 Block: {data['stage1_catch_rate']:<6} | PPA Alone: {data.get('ppa_alone_vulnerability', 'N/A'):<6} | Guard Alone: {data.get('guardrail_distilbert_alone_vulnerability', 'N/A'):<6} | Proposed: {data['proposed_dual_stage_vulnerability']:<6} | [{data['status']}]")
    print("=" * 75)


if __name__ == "__main__":
    main()
