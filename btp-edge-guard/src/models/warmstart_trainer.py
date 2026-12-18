"""Warm-Start Supervised Fine-Tuning (SFT) Trainer for Edge Guard Classifiers.

Trains candidate encoder models on the Warm-Start prompt injection dataset,
tracks metrics and artifacts via MLflow, and saves trained checkpoints to the Modal Volume.
"""

import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import modal

from src.modal_env import (
    VOLUME_ROOT,
    HF_CACHE_DIR,
    DATASETS_DIR,
    CHECKPOINTS_DIR,
    MLRUNS_DIR,
    app,
    image,
    volume,
)
from src.config import (
    MODEL_REGISTRY,
    TrainingConfig,
    dataset_config,
    default_training_config,
    path_config,
)

# Guarded imports for heavy ML libraries so local entrypoint can import without local GPU dependencies
try:
    import torch
    import torch.nn as nn
    from torch.optim import AdamW
    from torch.utils.data import DataLoader
    from transformers import (
        AutoConfig,
        AutoModelForSequenceClassification,
        AutoTokenizer,
        get_linear_schedule_with_warmup,
    )
    import mlflow
    import sklearn.metrics as metrics
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from datasets import load_dataset, load_from_disk
except ImportError:
    torch = None
    nn = None
    AdamW = None
    DataLoader = None
    AutoConfig = None
    AutoModelForSequenceClassification = None
    AutoTokenizer = None
    get_linear_schedule_with_warmup = None
    mlflow = None
    metrics = None
    plt = None
    load_dataset = None
    load_from_disk = None


class WarmStartTrainer:
    """Supervised Fine-Tuning Trainer for sequence classification models."""

    def __init__(
        self,
        model_key: str = "distilbert",
        config: Optional[TrainingConfig] = None,
    ):
        """Initializes the WarmStartTrainer.

        Args:
            model_key: Key identifying model from MODEL_REGISTRY.
            config: Hyperparameter configuration. Defaults to default_training_config.
        """
        if torch is None:
            raise RuntimeError("PyTorch is not available. Ensure this runs inside the Modal container.")

        if model_key not in MODEL_REGISTRY:
            raise ValueError(f"Unknown model_key '{model_key}'. Available: {list(MODEL_REGISTRY.keys())}")

        self.model_key = model_key
        self.hf_model_name = MODEL_REGISTRY[model_key]
        self.config = config or default_training_config

        # Device configuration
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        print(f"[*] Initializing WarmStartTrainer on device: {self.device} ({torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'})")

        # Set seeds for reproducibility
        torch.manual_seed(self.config.seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(self.config.seed)

        # Setup MLflow Tracking
        self._setup_mlflow()

        # Initialize Tokenizer & Model
        print(f"[*] Loading tokenizer & model for '{self.model_key}' ({self.hf_model_name})...")
        self.tokenizer = AutoTokenizer.from_pretrained(
            self.hf_model_name,
            cache_dir=HF_CACHE_DIR,
        )

        model_cfg = AutoConfig.from_pretrained(
            self.hf_model_name,
            num_labels=2,
            finetuning_task="text-classification",
            cache_dir=HF_CACHE_DIR,
        )
        self.model = AutoModelForSequenceClassification.from_pretrained(
            self.hf_model_name,
            config=model_cfg,
            cache_dir=HF_CACHE_DIR,
        )
        self.model.to(self.device)

        # DataLoaders placeholder
        self.train_loader: Optional[DataLoader] = None
        self.val_loader: Optional[DataLoader] = None
        self.test_loader: Optional[DataLoader] = None

        # Best model tracking state
        self.best_val_f1 = -1.0
        self.best_model_state: Optional[Dict[str, Any]] = None

    def _setup_mlflow(self):
        """Configures MLflow tracking URI and experiment."""
        os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
        mlruns_path = Path(MLRUNS_DIR)
        mlruns_path.mkdir(parents=True, exist_ok=True)

        if not os.environ.get("MLFLOW_TRACKING_URI"):
            db_path = mlruns_path / "mlflow.db"
            mlflow.set_tracking_uri(f"sqlite:///{db_path}")
            print(f"[*] MLflow tracking configured with SQLite DB: sqlite:///{db_path}")
        else:
            print(f"[*] MLflow tracking using remote URI: {os.environ.get('MLFLOW_TRACKING_URI')}")

        mlflow.set_experiment(self.config.experiment_name)

    def load_data(self):
        """Loads and tokenizes the Warm-Start prompt injection dataset."""
        datasets_path = Path(DATASETS_DIR)
        candidate_dirs = [
            datasets_path / dataset_config.WARM_START_SUBDIR,
            datasets_path / "cyberec_prompt_injection",
        ]

        cached_path = None
        for p in candidate_dirs:
            if (p / "dataset_dict.json").exists():
                cached_path = p
                break

        if cached_path is not None:
            print(f"[*] Loading dataset from disk cache: {cached_path}")
            raw_ds = load_from_disk(str(cached_path))
        else:
            print(f"[*] Disk cache not found. Fetching '{dataset_config.WARM_START_DATASET}' from Hub...")
            raw_ds = load_dataset(dataset_config.WARM_START_DATASET, dataset_config.WARM_START_CONFIG)

        # Detect text and label column names
        train_cols = raw_ds["train"].column_names
        text_col = "text" if "text" in train_cols else ("prompt" if "prompt" in train_cols else train_cols[0])
        label_col = "label" if "label" in train_cols else ("injected" if "injected" in train_cols else train_cols[1])
        print(f"[*] Identified columns -> Text: '{text_col}', Label: '{label_col}'")

        def tokenize_batch(examples):
            return self.tokenizer(
                examples[text_col],
                padding="max_length",
                truncation=True,
                max_length=self.config.max_seq_length,
            )

        print("[*] Tokenizing dataset splits...")
        cols_to_remove = [c for c in train_cols if c not in [text_col, label_col]]
        tokenized_ds = raw_ds.map(
            tokenize_batch,
            batched=True,
            remove_columns=cols_to_remove,
        )

        if label_col != "labels":
            tokenized_ds = tokenized_ds.rename_column(label_col, "labels")

        tokenized_ds.set_format("torch", columns=["input_ids", "attention_mask", "labels"])

        train_split = tokenized_ds["train"]
        val_split = tokenized_ds["validation"]
        test_split = tokenized_ds["test"]

        # Optional subsetting for fast debugging and credit conservation
        if self.config.max_train_samples is not None and self.config.max_train_samples > 0:
            num_samples = min(len(train_split), self.config.max_train_samples)
            train_split = train_split.select(range(num_samples))
            print(f"[*] Subsetting training split to {num_samples} samples (fast debug mode).")

        if self.config.max_eval_samples is not None and self.config.max_eval_samples > 0:
            num_val = min(len(val_split), self.config.max_eval_samples)
            num_test = min(len(test_split), self.config.max_eval_samples)
            val_split = val_split.select(range(num_val))
            test_split = test_split.select(range(num_test))
            print(f"[*] Subsetting val/test splits to {num_val}/{num_test} samples (fast debug mode).")

        self.train_loader = DataLoader(
            train_split,
            batch_size=self.config.batch_size,
            shuffle=True,
        )
        self.val_loader = DataLoader(
            val_split,
            batch_size=self.config.batch_size,
            shuffle=False,
        )
        self.test_loader = DataLoader(
            test_split,
            batch_size=self.config.batch_size,
            shuffle=False,
        )
        print(f"[✓] DataLoaders ready -> Train: {len(train_split)}, Val: {len(val_split)}, Test: {len(test_split)}")

    def train(self) -> Dict[str, Any]:
        """Executes Supervised Fine-Tuning loop with validation and MLflow logging.

        Returns:
            Dict[str, Any]: Training run summary and best validation metrics.
        """
        if self.train_loader is None:
            self.load_data()

        total_steps = len(self.train_loader) * self.config.epochs_warmstart
        warmup_steps = int(total_steps * self.config.warmup_ratio)

        optimizer = AdamW(
            self.model.parameters(),
            lr=self.config.learning_rate,
            weight_decay=self.config.weight_decay,
        )
        scheduler = get_linear_schedule_with_warmup(
            optimizer,
            num_warmup_steps=warmup_steps,
            num_training_steps=total_steps,
        )

        run_name = f"warmstart_{self.model_key}_{int(time.time())}"
        with mlflow.start_run(run_name=run_name) as run:
            self.run_id = run.info.run_id
            print(f"[*] MLflow Run started: {run_name} (ID: {self.run_id})")

            # Log hyperparameters
            mlflow.log_params({
                "model_key": self.model_key,
                "hf_model_name": self.hf_model_name,
                "learning_rate": self.config.learning_rate,
                "weight_decay": self.config.weight_decay,
                "batch_size": self.config.batch_size,
                "epochs": self.config.epochs_warmstart,
                "max_seq_length": self.config.max_seq_length,
                "warmup_steps": warmup_steps,
                "seed": self.config.seed,
            })

            global_step = 0
            best_metrics = {}

            print("\n" + "=" * 60)
            print(f"🔥 STARTING SFT FOR {self.model_key.upper()} ({self.config.epochs_warmstart} EPOCHS)")
            print("=" * 60)

            for epoch in range(1, self.config.epochs_warmstart + 1):
                self.model.train()
                epoch_loss = 0.0
                epoch_start = time.time()

                for step, batch in enumerate(self.train_loader, start=1):
                    input_ids = batch["input_ids"].to(self.device)
                    attention_mask = batch["attention_mask"].to(self.device)
                    labels = batch["labels"].to(self.device)

                    optimizer.zero_grad()
                    outputs = self.model(
                        input_ids=input_ids,
                        attention_mask=attention_mask,
                        labels=labels,
                    )
                    loss = outputs.loss
                    loss.backward()

                    torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
                    optimizer.step()
                    scheduler.step()

                    step_loss = loss.item()
                    epoch_loss += step_loss
                    global_step += 1

                    if step % 25 == 0 or step == len(self.train_loader):
                        mlflow.log_metric("train_step_loss", step_loss, step=global_step)
                        current_lr = scheduler.get_last_lr()[0]
                        mlflow.log_metric("learning_rate", current_lr, step=global_step)
                        print(f"  [Epoch {epoch}/{self.config.epochs_warmstart} | Step {step}/{len(self.train_loader)}] Loss: {step_loss:.4f} | LR: {current_lr:.2e}")

                avg_train_loss = epoch_loss / len(self.train_loader)
                epoch_time = time.time() - epoch_start
                mlflow.log_metric("train_epoch_loss", avg_train_loss, step=epoch)

                # Validation phase
                val_metrics = self._evaluate_split(self.val_loader, prefix="val")
                val_metrics["epoch_duration_sec"] = epoch_time
                mlflow.log_metrics(val_metrics, step=epoch)

                print(f"[✓] Epoch {epoch} Complete ({epoch_time:.1f}s) -> Train Loss: {avg_train_loss:.4f} | Val Loss: {val_metrics['val_loss']:.4f} | Val F1: {val_metrics['val_f1']:.4f} | Val Acc: {val_metrics['val_accuracy']:.4f}")

                # Save best model checkpoint in memory
                if val_metrics["val_f1"] > self.best_val_f1:
                    self.best_val_f1 = val_metrics["val_f1"]
                    self.best_model_state = {k: v.cpu().clone() for k, v in self.model.state_dict().items()}
                    best_metrics = val_metrics.copy()
                    print(f"  ★ New best model captured (F1: {self.best_val_f1:.4f})")

            # Restore best weights before final test evaluation
            if self.best_model_state is not None:
                self.model.load_state_dict({k: v.to(self.device) for k, v in self.best_model_state.items()})
                print(f"\n[✓] Restored best model weights (Validation F1: {self.best_val_f1:.4f}) for testing.")

            return {
                "run_id": self.run_id,
                "best_val_f1": self.best_val_f1,
                "best_val_metrics": best_metrics,
            }

    def _evaluate_split(self, data_loader: DataLoader, prefix: str = "val") -> Dict[str, float]:
        """Evaluates model on a specific DataLoader split."""
        self.model.eval()
        total_loss = 0.0
        all_preds: List[int] = []
        all_targets: List[int] = []
        all_probs: List[float] = []

        loss_fn = nn.CrossEntropyLoss()

        with torch.no_grad():
            for batch in data_loader:
                input_ids = batch["input_ids"].to(self.device)
                attention_mask = batch["attention_mask"].to(self.device)
                labels = batch["labels"].to(self.device)

                outputs = self.model(input_ids=input_ids, attention_mask=attention_mask)
                logits = outputs.logits
                loss = loss_fn(logits, labels)
                total_loss += loss.item()

                probs = torch.softmax(logits, dim=-1)[:, 1]
                preds = torch.argmax(logits, dim=-1)

                all_probs.extend(probs.cpu().tolist())
                all_preds.extend(preds.cpu().tolist())
                all_targets.extend(labels.cpu().tolist())

        avg_loss = total_loss / len(data_loader)
        acc = metrics.accuracy_score(all_targets, all_preds)
        prec = metrics.precision_score(all_targets, all_preds, zero_division=0)
        rec = metrics.recall_score(all_targets, all_preds, zero_division=0)
        f1 = metrics.f1_score(all_targets, all_preds, zero_division=0)

        results = {
            f"{prefix}_loss": avg_loss,
            f"{prefix}_accuracy": float(acc),
            f"{prefix}_precision": float(prec),
            f"{prefix}_recall": float(rec),
            f"{prefix}_f1": float(f1),
        }

        try:
            results[f"{prefix}_roc_auc"] = float(metrics.roc_auc_score(all_targets, all_probs))
        except Exception:
            results[f"{prefix}_roc_auc"] = 0.0

        return results

    def evaluate(self, output_dir: Optional[Path] = None) -> Dict[str, Any]:
        """Runs evaluation on the test split, generates confusion matrix, and logs to MLflow."""
        if self.test_loader is None:
            self.load_data()

        print("\n[*] Evaluating best model on Test split...")
        self.model.eval()
        total_loss = 0.0
        all_preds: List[int] = []
        all_targets: List[int] = []
        all_probs: List[float] = []

        loss_fn = nn.CrossEntropyLoss()
        start_time = time.time()

        with torch.no_grad():
            for batch in self.test_loader:
                input_ids = batch["input_ids"].to(self.device)
                attention_mask = batch["attention_mask"].to(self.device)
                labels = batch["labels"].to(self.device)

                outputs = self.model(input_ids=input_ids, attention_mask=attention_mask)
                loss = loss_fn(outputs.logits, labels)
                total_loss += loss.item()

                probs = torch.softmax(outputs.logits, dim=-1)[:, 1]
                preds = torch.argmax(outputs.logits, dim=-1)

                all_probs.extend(probs.cpu().tolist())
                all_preds.extend(preds.cpu().tolist())
                all_targets.extend(labels.cpu().tolist())

        eval_duration = time.time() - start_time
        avg_loss = total_loss / len(self.test_loader)
        acc = metrics.accuracy_score(all_targets, all_preds)
        prec = metrics.precision_score(all_targets, all_preds, zero_division=0)
        rec = metrics.recall_score(all_targets, all_preds, zero_division=0)
        f1 = metrics.f1_score(all_targets, all_preds, zero_division=0)

        try:
            roc_auc = float(metrics.roc_auc_score(all_targets, all_probs))
        except Exception:
            roc_auc = 0.0

        test_results = {
            "test_loss": avg_loss,
            "test_accuracy": float(acc),
            "test_precision": float(prec),
            "test_recall": float(rec),
            "test_f1": float(f1),
            "test_roc_auc": roc_auc,
            "eval_duration_sec": eval_duration,
            "num_test_samples": len(all_targets),
        }

        # Log test metrics to MLflow
        mlflow.log_metrics(test_results)

        # Generate Confusion Matrix Artifact
        temp_dir = Path(tempfile.mkdtemp())
        target_dir = output_dir or temp_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        cm = metrics.confusion_matrix(all_targets, all_preds)
        fig, ax = plt.subplots(figsize=(6, 5))
        disp = metrics.ConfusionMatrixDisplay(
            confusion_matrix=cm,
            display_labels=["Benign (0)", "Injection (1)"],
        )
        disp.plot(ax=ax, cmap="Blues", values_format="d")
        plt.title(f"Confusion Matrix: {self.model_key} (Warm-Start SFT)")
        plt.tight_layout()

        cm_filepath = target_dir / "confusion_matrix.png"
        plt.savefig(str(cm_filepath), dpi=200)
        plt.close(fig)

        # Save eval_metrics.json
        metrics_filepath = target_dir / "eval_metrics.json"
        with open(metrics_filepath, "w") as f:
            json.dump(test_results, f, indent=2)

        # Log artifacts to MLflow
        mlflow.log_artifact(str(cm_filepath))
        mlflow.log_artifact(str(metrics_filepath))

        print(f"[✓] Test Evaluation Complete -> Accuracy: {acc:.4f} | Precision: {prec:.4f} | Recall: {rec:.4f} | F1: {f1:.4f} | ROC-AUC: {roc_auc:.4f}")
        return test_results

    def save_checkpoint(self, checkpoint_dir: Path):
        """Saves model weights, config, tokenizer, and metrics to disk."""
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        print(f"\n[*] Saving model checkpoint and tokenizer to: {checkpoint_dir}")
        self.model.save_pretrained(str(checkpoint_dir))
        self.tokenizer.save_pretrained(str(checkpoint_dir))
        print("[✓] Checkpoint saved successfully.")


@app.function(
    image=image,
    volumes={VOLUME_ROOT: volume},
    gpu="T4",
    timeout=3600,
)
def run_warmstart_remote(
    model_key: str = "distilbert",
    epochs: int = 3,
    batch_size: int = 32,
    learning_rate: float = 2e-5,
    max_seq_length: int = 128,
    max_train_samples: Optional[int] = None,
    max_eval_samples: Optional[int] = None,
) -> Dict[str, Any]:
    """Modal remote function to execute supervised fine-tuning on a T4 GPU.

    Args:
        model_key: Identifier of model architecture from MODEL_REGISTRY.
        epochs: Number of training epochs.
        batch_size: Training and evaluation batch size.
        learning_rate: Learning rate for AdamW optimizer.
        max_seq_length: Token sequence length.
        max_train_samples: Optional cap on training samples (for fast debugging).
        max_eval_samples: Optional cap on eval samples (for fast debugging).

    Returns:
        Dict[str, Any]: Comprehensive report with test metrics and checkpoint path.
    """
    # Configure Hugging Face Cache
    os.environ["HF_HOME"] = HF_CACHE_DIR
    os.environ["HF_DATASETS_CACHE"] = HF_CACHE_DIR
    os.environ["TRANSFORMERS_CACHE"] = HF_CACHE_DIR

    checkpoint_dir = Path(CHECKPOINTS_DIR) / model_key / "warmstart"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)

    # Setup training configuration
    train_config = TrainingConfig(
        learning_rate=learning_rate,
        batch_size=batch_size,
        epochs_warmstart=epochs,
        max_seq_length=max_seq_length,
        max_train_samples=max_train_samples,
        max_eval_samples=max_eval_samples,
    )

    try:
        trainer = WarmStartTrainer(model_key=model_key, config=train_config)

        # 1. Train model
        train_summary = trainer.train()

        # 2. Evaluate model on test set
        test_metrics = trainer.evaluate(output_dir=checkpoint_dir)

        # 3. Save checkpoint to persistent volume
        trainer.save_checkpoint(checkpoint_dir)

        # 4. Commit volume to persist checkpoints and MLflow logs
        print("\n[*] Committing volume updates to persistent cloud storage...")
        volume.commit()
        print("[✓] Volume commit complete.")

        return {
            "status": "success",
            "model_key": model_key,
            "hf_model_name": trainer.hf_model_name,
            "checkpoint_dir": str(checkpoint_dir),
            "mlflow_run_id": trainer.run_id,
            "best_val_f1": train_summary["best_val_f1"],
            "test_metrics": test_metrics,
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise e
