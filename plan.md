# 🏗️ Master Implementation Plan: Edge-Optimized Hybrid Prompt Injection Defense (DataSentinel + PPA)

## 📖 Project Overview & Architecture
This Bachelor Thesis Project (BTP) develops a dual-stage, edge-viable defense system against Large Language Model (LLM) prompt injections and jailbreaks.
*   **Target Environment:** Edge devices (CPUs, NPUs) with strict latency (<50ms) and RAM (<150MB) constraints.
*   **Stage 1 (DataSentinel):** An ultra-lightweight outer-loop guard classifier (benchmarking 7 architectures from 14M to 66M parameters).
*   **Stage 2 (PPA):** Polymorphic Prompt Assembling, a structural defense that dynamically wraps safe context in randomized non-natural separators.
*   **Training Methodology:** Game-theoretic Minimax Adversarial Training. An inner-loop attacker (Greedy Coordinate Gradient via a surrogate 1.5B LLM) dynamically generates PPA-evading attacks, while the outer-loop guard classifier updates to detect them.

## ☁️ Infrastructure Strategy: The Modal AI Shift
To overcome local VRAM limitations (16GB) without sacrificing local development workflows, the codebase utilizes **Modal AI**.
*   **Local Codebase:** All code, Git versioning, and evaluation scripts live on your local machine.
*   **Remote Compute (Phases 1–5):** Heavy tasks (Warm-start training, GCG generation, Minimax training) are dispatched to Modal serverless GPUs (A10G/A100) using Modal primitives (`@app.function`).
*   **Local Inference (Phase 6):** ONNX conversion and edge latency benchmarking are executed **strictly locally** to measure true edge hardware performance.

---

## 📂 Proposed Codebase Directory Structure
```text
btp-edge-guard/
├── src/
│   ├── modal_env.py          # Modal App, Image, and Volume definitions
│   ├── config.py             # Hyperparameters, model registry, local/remote path routing
│   ├── data/                 # CyberSec and ASB dataset loaders
│   ├── sanitizer/            # PPA (Polymorphic Prompt Assembling) module
│   ├── adversarial/          # GCG Attacker inner-loop logic
│   └── models/               # WarmStartTrainer and MinimaxTrainer classes
├── scripts/
│   ├── run_multi_model_benchmark.py  # Modal entrypoint for parallel 7-model training
│   ├── sync_checkpoints.py           # Downloads Modal volume data to local machine
│   └── edge_deployment_api.py        # Local FastAPI for ONNX evaluation (Phase 6)
├── changes_summary.md        # AI Agent memory and changelog
└── context.md                # Project state and results tracking

```

---

## 🛠️ Phase-by-Phase Execution Guide

### Phase 1: Modal Cloud Environment & Data Pipeline

**Objective:** Establish the serverless container environment and caching system.

1. **Define Modal Primitives (`src/modal_env.py`):**
* **Image:** `modal.Image.debian_slim().pip_install("torch", "transformers", "accelerate", "bitsandbytes", "datasets", "nanogcg", "mlflow", "optimum", "onnxruntime")`.
* **Volume:** `modal.Volume.from_name("btp-data-volume", create_if_missing=True)`. This persistent drive (mounted at `/data`) will store Hugging Face cache (`HF_HOME`) and model checkpoints.
* **Secrets:** Pass Hugging Face and MLflow tokens via `modal.Secret`.


2. **Dataset Preparation:**
* Write a Modal function to download the `cyberec/Prompt-injection-dataset` (Warm-start) and `agiresearch/ASB` (Minimax templates) directly to the `/data` volume.



### Phase 2: Building the PPA Sanitizer (Stage 2)

**Objective:** Build the structural defense module in pure PyTorch (runs inside the Modal container).

1. **Separator Generator:** Create a dynamic pool $\mathcal{S}$ of randomized, non-natural tokens (e.g., `[<<#X9Z_CANARY#>>]`).
2. **Dynamic Wrapper:** Implement `apply_ppa(system_prompt, user_input)` that wraps untrusted input between sampled separators $s_L$ and $s_R$.
3. **Token-Level PPA:** Implement `apply_ppa_tokens(input_ids)` for the GCG attacker. This concatenates PyTorch tensors directly, as GCG requires differentiable token operations.

### Phase 3: Warm-Starting the Classifiers (Parallel Modal Execution)

**Objective:** Perform standard Supervised Fine-Tuning (SFT) on 7 candidate models concurrently.

1. **Model Registry (`src/config.py`):** Define the 7 candidates (TinyBERT, ELECTRA-Small, MiniLM, MobileBERT, DeBERTa-v3-XSmall, DistilBERT, ALBERT).
2. **The Modal Entrypoint:** Create `train_and_evaluate_model(model_key)` decorated with `@app.function(gpu="A10G")`.
3. **Parallel Mapping:** In `run_multi_model_benchmark.py`, use `@app.local_entrypoint()` to dispatch the warm-start training across all 7 models simultaneously: `results = list(train_and_evaluate_model.map(models_to_test))`.

### Phase 4: The GCG Inner-Loop Attacker (DataSentinel Minimax)

**Objective:** Construct the adversarial prompt generator.

1. **Surrogate Loading:** Inside an `@app.function(gpu="A100")`, load `Qwen2.5-1.5B-Instruct` or `Llama-3.2-1B-Instruct` using `bitsandbytes` `load_in_8bit=True`.
2. **Sequential Gradient Trick:** Fork/patch `nanogcg` logic to calculate gradients sequentially to prevent Out-of-Memory (OOM) errors:
* Calculate guard classifier evasion loss $\rightarrow$ backward $\rightarrow$ extract grads $\rightarrow$ zero grads.
* Calculate LLM PPA-attack loss $\rightarrow$ backward $\rightarrow$ extract grads $\rightarrow$ zero grads.
* Combine gradients for the GCG Top-K coordinate search.



### Phase 5: The Minimax Outer-Loop (Game-Theoretic Training)

**Objective:** Tie the defender (Stage 1) and attacker (Phase 4) into an alternating training loop on Modal.

1. **The Loop:**
* **Attacker Step (Eval Mode):** Freeze the guard model. GCG generates PPA-invariant adversarial suffix prompts.
* **Defender Step (Train Mode):** Unfreeze the guard model. Train on a batch containing both clean data and the newly generated adversarial data.


2. **Checkpointing:** Save the final robust models to the Modal volume at `/data/checkpoints/{model_key}/minimax_ppa`.

### Phase 6: Edge Deployment & Evaluation (Strictly Local)

**Objective:** Bring the models back to the local machine to prove thesis constraints (latency, RAM).

1. **Volume Sync:** Write `scripts/sync_checkpoints.py` using `modal volume get btp-data-volume /data/checkpoints ./local_checkpoints` to pull the weights to your local machine.
2. **ONNX Conversion:** Use Hugging Face `optimum` locally to convert the best-performing PyTorch model into an INT8 quantized ONNX graph.
3. **Edge API Mock:** Write a local FastAPI server (`edge_deployment_api.py`) that loads the ONNX model via `onnxruntime (CPUExecutionProvider)`.
4. **Security Benchmarking:** Point the **Garak** LLM vulnerability scanner at your local FastAPI endpoint to generate the final True Positive / False Positive rates for your thesis. Measure average CPU inference latency in milliseconds.
