"""Adversarial Attack Modules for DataSentinel Minimax Training.

Provides Greedy Coordinate Gradient (GCG) inner-loop attack optimization against
both Stage 1 edge guard classifiers and Stage 2 PPA sanitizers.
"""

from src.adversarial.gcg_attacker import (
    GCGConfig,
    GCGAttacker,
    run_gcg_attack_remote,
)

__all__ = [
    "GCGConfig",
    "GCGAttacker",
    "run_gcg_attack_remote",
]
