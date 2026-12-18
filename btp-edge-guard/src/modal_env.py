"""Modal environment and infrastructure primitives for Edge-Optimized Hybrid Prompt Injection Defense.

Defines the serverless App, container Image, persistent cloud Volume,
and standard remote storage paths.
"""

import modal

# Modal Serverless Application definition
app = modal.App("edge-prompt-defense")

# Base Container Image with ML & LLM security tooling dependencies
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git")
    .pip_install(
        "torch>=2.1.0",
        "transformers>=4.40.0",
        "datasets>=2.19.0",
        "accelerate>=0.30.0",
        "bitsandbytes>=0.43.0",
        "mlflow>=2.12.0",
        "pydantic>=2.7.0",
        "scikit-learn>=1.4.0",
        "matplotlib>=3.8.0",
    )
)

# Persistent Cloud Volume mounted at VOLUME_ROOT
volume = modal.Volume.from_name("btp-data-volume", create_if_missing=True)

# Standard remote path constants
VOLUME_ROOT = "/data"
HF_CACHE_DIR = "/data/huggingface_cache"
DATASETS_DIR = "/data/datasets"
CHECKPOINTS_DIR = "/data/checkpoints"
MLRUNS_DIR = "/data/mlruns"
