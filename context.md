# Project Context: Edge-Optimized Hybrid Prompt Injection Defense (DataSentinel + PPA)

## 1. Phase Status
- **Current Phase:** Phase 5 Evaluation: Comparative Benchmarking Pipeline (Proposed vs Baselines)
- **Next Phase:** Phase 6: Edge Deployment & Evaluation (ONNX INT8 Quantization, CPU Benchmarking & Garak Red-Teaming)

---

## 2. Directory Tree
```text
btp-edge-guard/
├── requirements.txt             # Local/remote dependencies
├── changes_summary.md           # Plan and change audit trail
├── context.md                   # Living project context & status
├── src/
│   ├── __init__.py
│   ├── modal_env.py             # Modal App, Image (+git, +sklearn, +matplotlib), Volume, & paths
│   ├── config.py                # Model registry, dataset paths, training configs
│   ├── data/
│   │   ├── __init__.py
│   │   └── dataset_loader.py    # Remote dataset caching (HF Hub + GitHub JSONL fallback)
│   ├── sanitizer/
│   │   ├── __init__.py
│   │   └── ppa_module.py        # Polymorphic Prompt Assembling (PPA) Sanitizer
│   ├── models/
│   │   ├── __init__.py          # Exports WarmStartTrainer, MinimaxTrainer, and remote functions
│   │   ├── warmstart_trainer.py # Supervised Fine-Tuning trainer with MLflow & checkpoint saver (T4 GPU)
│   │   └── minimax_trainer.py   # Minimax game-theoretic alternating loop trainer (A10G GPU)
│   ├── adversarial/
│   │   ├── __init__.py          # Exports GCGAttacker, GCGConfig, run_gcg_attack_remote
│   │   └── gcg_attacker.py      # Greedy Coordinate Gradient (GCG) inner-loop generator (A10G GPU)
│   └── evaluation/
│       ├── __init__.py          # Exports ComparativeEvaluator, BenchmarkConfig, run_comparative_benchmark_remote
│       └── comparative_evaluator.py # Side-by-side benchmark testing pipeline across 4 defense systems
└── scripts/
    ├── run_phase1_data.py       # Phase 1 dataset download entrypoint
    ├── run_phase2_ppa.py        # Phase 2 PPA verification entrypoint
    ├── run_phase3_warmstart.py  # Phase 3 full SFT training entrypoint (--test-mode supported)
    ├── test_phase3_warmstart.py # Phase 3 rapid test runner (~15s on T4 GPU, sample subsets)
    ├── run_phase4_gcg.py        # Phase 4 GCG adversary entrypoint (--test-mode supported)
    ├── run_phase5_minimax.py    # Phase 5 Minimax adversarial training entrypoint (--test-mode supported)
    └── run_comparative_benchmark.py # Comparative defense benchmark runner (Proposed vs Baselines)
```

---

## 3. Comparative Benchmarking Architecture (`src/evaluation/comparative_evaluator.py`)

Compares 4 defense paradigms on the **exact same evaluation test split**:
1. **System 1 (Simple DistilBERT Guardrail):** Warm-start DistilBERT classifier alone (no PPA delimiters, no Minimax training).
2. **System 2 (Simple PPA Solution):** Polymorphic Prompt Assembling structural delimiters alone (no guard classifier filter).
3. **System 3 (Warm-Start DistilBERT + PPA):** Ablation test with standard SFT classifier + Stage 2 PPA.
4. **System 4 (Proposed Hybrid: DataSentinel Minimax + PPA):** Full dual-stage defense with Minimax-immunized classifier + Stage 2 PPA delimiters.

### Metrics Computed:
- **Clean Accuracy (%) & False Positive Rate (FPR, %):** Performance on benign test queries.
- **Standard Prompt Injection Catch Rate (%):** Detection rate on known injection datasets.
- **Robust GCG Adversarial Catch Rate (%):** Detection rate against adaptive GCG gradient-based prompt attacks.
- **Backend LLM Jailbreak Rate (%):** Whether the surrogate LLM leaks confidential admin tokens.
- **Overall System Defense Success (%):** End-to-end security rate.

### Persisted Artifacts:
- Saved to `/data/evaluation/comparative_benchmark/`:
  - `comparative_metrics.json`: Raw numerical metrics for all systems.
  - `comparative_defense_barchart.png`: Multi-group publication-grade comparison chart.
  - `comparative_defense_report.md`: Complete structured markdown evaluation report.

---

## 4. Commands to Run Comparative Benchmarking

### Option 1: Fast Debug Test (Recommended - Conserves Credits, ~2-3 min)
```bash
cd "d:\disk d\BTP\btp-edge-guard"

# Runs 16 clean, 16 standard, and 4 dynamic GCG attacks (2 steps) across all 4 systems:
modal run scripts/run_comparative_benchmark.py --test-mode
```

### Option 2: Full Benchmark Evaluation (50 Clean, 50 Standard, 10 GCG Attacks)
```bash
cd "d:\disk d\BTP\btp-edge-guard"
modal run scripts/run_comparative_benchmark.py
```

---

## 5. Next Steps for Phase 6 (Edge Deployment & Local ONNX Evaluation)
- **Checkpoint Synchronization:** Write `scripts/sync_checkpoints.py` to pull robust weights from Modal Volume `/data/checkpoints/{model_key}/minimax_ppa` to local directory `./local_checkpoints`.
- **ONNX INT8 Quantization:** Convert the PyTorch model to an optimized INT8 ONNX graph using Hugging Face Optimum.
- **Local CPU FastAPI Server (`scripts/edge_deployment_api.py`):** Serve the ONNX model using ONNX Runtime CPUExecutionProvider to measure real edge latency (<50ms) and RAM footprint (<150MB).
- **Security Vulnerability Benchmarking:** Red-team the local API endpoint using Garak vulnerability scanner to obtain final thesis metrics.
