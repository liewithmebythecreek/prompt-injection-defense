# Changes Summary - Fix: Explicit Experiment Re-Binding Before MLflow Run Starts

## 1. Overview
In multi-component setups (`MinimaxTrainer` and `ComparativeEvaluator`), instantiating `GCGAttacker` internally called `mlflow.set_experiment('edge_prompt_defense_gcg')`, which overwrote the globally active MLflow experiment. Consequently, minimax and comparative benchmark runs were assigned to experiment ID 2 (`edge_prompt_defense_gcg`) instead of their respective experiments (ID 3 and ID 4).

## 2. Changes Applied
1. **Database Reassignment:**
   - Updated existing rows in `mlflow_data/mlflow.db`:
     - Reassigned `minimax_game_theoretic_sft` runs to `edge_prompt_defense_minimax` (ID 3).
     - Reassigned `defense_ablation_comparison` runs to `edge_prompt_defense_comparison` (ID 4).
   - Verified that all 4 experiments now show their respective runs (`warmstart`: 6, `gcg`: 2, `minimax`: 2, `comparison`: 2).
2. **Codebase Defense:**
   - In `src/models/minimax_trainer.py`, added `mlflow.set_experiment(self.config.experiment_name)` immediately prior to `mlflow.start_run()`.
   - In `src/evaluation/comparative_evaluator.py`, added `mlflow.set_experiment(self.config.experiment_name)` immediately prior to `mlflow.start_run()`.

## 3. Verification
- Queried SQLite database; all experiments now correctly display their runs.
- Static compilation with `python -m py_compile` passed with code 0.
