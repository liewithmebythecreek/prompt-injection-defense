"""Configuration settings and environment-aware path routing.

Handles routing between local development caching and remote Modal persistent
volume storage using modal.is_local().
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional
import modal


# Registry of candidate models for edge benchmarking
MODEL_REGISTRY: Dict[str, str] = {
    "distilbert": "distilbert-base-uncased",          # 66M (Default Baseline)
    "tinybert": "huawei-noah/TinyBERT_General_4L_312D", # 14M
    "electra_small": "google/electra-small-discriminator", # 14M
    "minilm": "nreimers/MiniLMv2-L6-H384-distilled",   # 22M
    "mobilebert": "google/mobilebert-uncased",         # 25M
    "deberta_xsmall": "microsoft/deberta-v3-xsmall",   # 22M
    "albert": "albert-base-v2",                        # 12M
}


@dataclass(frozen=True)
class DatasetConfig:
    """Dataset identifiers and remote directory names."""
    # Warm-start dataset for Stage 1 classifiers
    WARM_START_DATASET: str = "cyberec/Prompt-injection-dataset"
    WARM_START_CONFIG: str = "full"
    WARM_START_SUBDIR: str = "cyberec_prompt_injection_full"

    # Minimax attack templates dataset
    MINIMAX_DATASET: str = "agiresearch/ASB"
    MINIMAX_SUBDIR: str = "agiresearch_asb"


@dataclass(frozen=True)
class TrainingConfig:
    """Hyperparameter configuration for supervised fine-tuning."""
    learning_rate: float = 2e-5
    weight_decay: float = 0.01
    batch_size: int = 32
    epochs_warmstart: int = 3
    max_seq_length: int = 128
    warmup_ratio: float = 0.1
    seed: int = 42
    experiment_name: str = "edge_prompt_defense_warmstart"
    max_train_samples: Optional[int] = None
    max_eval_samples: Optional[int] = None


@dataclass
class PathConfig:
    """Path configuration dynamically routed based on runtime environment."""
    is_local: bool = field(default_factory=modal.is_local)

    @property
    def root_dir(self) -> Path:
        """Returns root storage directory based on local vs remote Modal runtime."""
        return Path("./local_cache") if self.is_local else Path("/data")

    @property
    def hf_cache_dir(self) -> Path:
        """Directory for Hugging Face model and dataset cache."""
        return self.root_dir / "huggingface_cache"

    @property
    def datasets_dir(self) -> Path:
        """Directory where datasets are stored and loaded from disk."""
        return self.root_dir / "datasets"

    @property
    def checkpoints_dir(self) -> Path:
        """Directory for model checkpoints."""
        return self.root_dir / "checkpoints"

    @property
    def mlruns_dir(self) -> Path:
        """Directory for persistent MLflow tracking runs."""
        return self.root_dir / "mlruns"

    def get_warmstart_checkpoint_dir(self, model_key: str) -> Path:
        """Returns the warmstart checkpoint directory for a specific model candidate."""
        return self.checkpoints_dir / model_key / "warmstart"


# Singleton configuration instances
dataset_config = DatasetConfig()
path_config = PathConfig()
default_training_config = TrainingConfig()
