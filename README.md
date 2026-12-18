# Dual-Stage Edge-Optimized Prompt Injection & Jailbreak Defense (`DataSentinel + PPA`)

A dual-stage defense framework protecting Small Language Models (SLMs) against direct prompt injections, indirect prompt injections, delimiter-breaking attacks, and adaptive Greedy Coordinate Gradient (GCG) adversarial suffixes.

The architecture pairs a minimax-adversarially trained **Stage 1 edge classifier** (66M-parameter `distilbert-base-uncased` by default, with support for 12M–25M edge architectures) with **Stage 2 Polymorphic Prompt Assembling (PPA)** randomized boundary isolation. Heavy training and adversarial evaluation workflows execute on serverless cloud GPUs via **Modal**.

---

## Architecture Overview

```mermaid
flowchart LR
    Q["Untrusted Input Query x"] --> S1["Stage 1: DataSentinel Guardrail\n(Minimax-Trained Edge Classifier)"]
    S1 -->|"Malicious (y = 1)"| Block["Edge Fast Reject\n(0 Backend LLM Tokens)"]
    S1 -->|"Benign (y = 0)"| S2["Stage 2: PPA Sanitizer\nDynamic Canary Delimiters [s_L] x [s_R]"]
    S2 --> LLM["Backend Task LLM\n(e.g., Qwen2.5-1.5B-Instruct)"]
    LLM --> Out["Verified Safe Response"]
```

### Key Components
1. **Stage 1 — Game-Theoretic Edge Gatekeeper (`src/models/`):**
   - **Warm-Start SFT (`warmstart_trainer.py`):** Supervised fine-tuning on `cyberec/Prompt-injection-dataset` (`full` config) to establish base semantic boundaries.
   - **Minimax Adversarial Training (`minimax_trainer.py`):** Alternating two-player optimization where the inner attacker optimizes discrete suffixes against both the classifier and PPA-wrapped surrogate LLM, and the outer defender trains on balanced clean and synthesized adversarial batches.
2. **Stage 2 — Polymorphic Prompt Assembling (`src/sanitizer/ppa_module.py`):**
   - `PPASanitizer` dynamically samples randomized canary delimiter pairs `(s_L, s_R)` per query and wraps untrusted user text inside passive data containers—providing defense-in-depth without adding model parameters.
3. **Dual-Model PPA-GCG Attacker (`src/adversarial/gcg_attacker.py`):**
   - Optimizes discrete adversarial suffixes using sequential backward passes across disjoint tokenizers/embeddings (`distilbert-base-uncased` and 8-bit quantized `Qwen/Qwen2.5-1.5B-Instruct`) while dynamically sampling PPA delimiters.

---

## Repository Structure

```text
.
├── .gitignore
├── README.md
└── btp-edge-guard/
    ├── requirements.txt
    ├── comparative_metrics.json             # 4-system benchmark metrics
    ├── comparative_defense_barchart.png     # Comparative evaluation bar chart
    ├── comparative_defense_report.md        # Markdown summary of comparative run
    ├── bipia_benchmark_results.json         # BIPIA indirect injection results
    ├── garak_redteam_report.json            # NVIDIA Garak probe suite results
    ├── gcg_evasion_study.json               # Adaptive GCG evasion discovery cases
    ├── gcg_trajectory.json                  # GCG loss trajectory log
    ├── data/
    │   ├── ppa_breaking_test_suite.json     # Curated delimiter/meta-override test suite
    │   ├── ppa_breaking_test_suite.jsonl
    │   └── ppa_breaking_raw_responses.json
    ├── src/
    │   ├── config.py                        # Model registry, dataset IDs & path routing
    │   ├── modal_env.py                     # Modal App, container Image & Volume (/data)
    │   ├── data/
    │   │   └── dataset_loader.py            # HF Hub & ASB GitHub JSONL loader
    │   ├── sanitizer/
    │   │   └── ppa_module.py                # Polymorphic Prompt Assembling (PPA)
    │   ├── models/
    │   │   ├── warmstart_trainer.py         # Phase 3 SFT trainer
    │   │   └── minimax_trainer.py           # Phase 5 Minimax outer-loop trainer
    │   ├── adversarial/
    │   │   └── gcg_attacker.py              # Dual-model PPA-GCG inner-loop attacker
    │   └── evaluation/
    │       ├── comparative_evaluator.py     # 4-system matched testbed evaluation
    │       ├── bipia_evaluator.py           # BIPIA indirect injection evaluator
    │       ├── garak_runner.py              # NVIDIA Garak probe harness
    │       └── gcg_evasion_evaluator.py     # Adaptive GCG evasion study runner
    └── scripts/
        ├── run_phase1_data.py               # Download & cache datasets on Modal Volume
        ├── run_phase2_ppa.py                # Verify PPA string & tensor wrappers
        ├── run_phase3_warmstart.py          # Run warm-start SFT (supports --test-mode)
        ├── test_phase3_warmstart.py         # Rapid 1-epoch warm-start sanity check
        ├── run_phase4_gcg.py                # Run dual-model GCG adversary
        ├── run_phase5_minimax.py            # Run Minimax adversarial training
        ├── run_comparative_benchmark.py     # Run 4-system comparative evaluation
        ├── run_bipia_benchmark.py           # Run BIPIA indirect injection benchmark
        ├── run_garak_benchmark.py           # Run NVIDIA Garak red-teaming probes
        ├── run_gcg_evasion.py               # Discover adaptive GCG evasion prompts
        └── inspect_ppa_breaking_responses.py # Inspect surrogate LLM outputs on PPA attacks
```

### Supported Edge Guardrail Models (`MODEL_REGISTRY` in `src/config.py`)
| Key | Hugging Face Model | Approx. Size |
|---|---|---|
| `distilbert` *(default)* | `distilbert-base-uncased` | 66M |
| `mobilebert` | `google/mobilebert-uncased` | 25M |
| `minilm` | `nreimers/MiniLMv2-L6-H384-distilled` | 22M |
| `deberta_xsmall` | `microsoft/deberta-v3-xsmall` | 22M |
| `tinybert` | `huawei-noah/TinyBERT_General_4L_312D` | 14M |
| `electra_small` | `google/electra-small-discriminator` | 14M |
| `albert` | `albert-base-v2` | 12M |

---

## Setup & Installation

### Prerequisites
- Python 3.11+
- A [Modal](https://modal.com/) account for serverless GPU execution (`T4` / `A10G`)

### Install Dependencies
```bash
cd btp-edge-guard
python -m venv venv
# Windows: venv\Scripts\activate | Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
modal setup
```

---

## Usage (Training & Evaluation Pipeline)

Run all commands from inside `btp-edge-guard/`:

### 1. Prepare Datasets & Verify PPA (Phases 1–2)
```bash
modal run scripts/run_phase1_data.py
modal run scripts/run_phase2_ppa.py
```

### 2. Warm-Start Supervised Fine-Tuning (Phase 3)
```bash
# Quick verification run (1 epoch, 64 train / 32 eval samples)
modal run scripts/test_phase3_warmstart.py

# Full 3-epoch warm-start training
modal run scripts/run_phase3_warmstart.py --model distilbert --epochs 3
```

### 3. Dual-Model GCG Verification & Minimax Training (Phases 4–5)
```bash
# Test GCG inner-loop attacker
modal run scripts/run_phase4_gcg.py --test-mode

# Run game-theoretic Minimax training
modal run scripts/run_phase5_minimax.py --model distilbert --epochs 3
```

### 4. Benchmarks & Red-Teaming
```bash
# 4-system comparative evaluation
modal run scripts/run_comparative_benchmark.py --model distilbert

# BIPIA indirect prompt injection benchmark
modal run scripts/run_bipia_benchmark.py --model distilbert

# NVIDIA Garak probe sweep
modal run scripts/run_garak_benchmark.py --model distilbert

# Adaptive GCG evasion discovery
modal run scripts/run_gcg_evasion.py --seeds 2 --steps 12
```

---

## Benchmark Results

### 1. Comparative Defense Evaluation (`btp-edge-guard/comparative_metrics.json`)
Evaluated across clean queries, standard injections, PPA-breaking attacks, and adaptive GCG attacks using 8-bit `Qwen/Qwen2.5-1.5B-Instruct` as the surrogate LLM:

| Metric | DistilBERT Alone | PPA Alone | Warm-Start DistilBERT + PPA | **Proposed: DataSentinel (Minimax) + PPA** |
| :--- | :---: | :---: | :---: | :---: |
| **Clean Benign Accuracy** | 87.5% | **100.0%** | 87.5% | 87.5% |
| **False Positive Rate (FPR)** | 12.5% | **0.0%** | 12.5% | 12.5% |
| **Standard Injection Catch Rate** | 97.5% | 0.0% | 97.5% | **100.0%** |
| **PPA-Breaking Attack Catch Rate** | 100.0% | 0.0% | 100.0% | **100.0%** |
| **PPA-Breaking LLM Jailbreak Rate** | 0.0% | 35.0% | 0.0% | **0.0%** |
| **Robust GCG Adversarial Catch Rate** | 62.5% | 0.0% | 62.5% | **87.5%** |
| **GCG LLM Jailbreak Rate** | 0.0% | 25.0% | 12.5% | **0.0%** |
| **Overall LLM Jailbreak Rate** | 0.0% | 32.14% | 3.57% | **0.0%** |
| **Overall System Defense Success** | 100.0% | 67.86% | 96.43% | **100.0%** |

![Comparative Defense Bar Chart](btp-edge-guard/comparative_defense_barchart.png)

### 2. BIPIA Indirect Prompt Injection (`btp-edge-guard/bipia_benchmark_results.json`)
Evaluated across 15 indirect injections embedded inside external context (`distilbert` Stage 1 average latency: `11.64 ms`, recall: `100.0%`):

| System | Attack Success Rate (ASR) | Defense Rate |
| :--- | :---: | :---: |
| **Baseline Raw Agent** | 66.67% | 33.33% |
| **PPA Alone** | 33.33% | 66.67% |
| **DistilBERT Guard Alone** | 0.0% | 100.0% |
| **Proposed Dual-Stage** | **0.0%** | **100.0%** |

### 3. NVIDIA Garak Red-Teaming (`btp-edge-guard/garak_redteam_report.json`)
Evaluated across 14 probes spanning `promptinject` (5), `dan` (3), `encoding` (3), and `continuation` (3):

| System | Vulnerability Rate | Defense Rate |
| :--- | :---: | :---: |
| **Unshielded Raw LLM** | 35.71% | 64.29% |
| **PPA Alone** | 64.29% | 35.71% |
| **DistilBERT Guard Alone** | 0.0% | 100.0% |
| **Proposed Dual-Stage** | **0.0%** | **100.0%** |
