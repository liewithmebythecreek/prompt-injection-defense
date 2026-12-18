"""Dataset downloader and volume caching module for Modal.

Downloads Warm-Start and Minimax datasets, stores them in Hugging Face format
on the persistent Modal volume at /data/datasets/, and commits the volume state.
"""

import json
import os
import subprocess
import urllib.request
from pathlib import Path
from typing import Any, Dict

from src.modal_env import (
    VOLUME_ROOT,
    HF_CACHE_DIR,
    DATASETS_DIR,
    app,
    image,
    volume,
)
from src.config import dataset_config


def _load_jsonl_as_hf_dataset(filepath: Path):
    """Loads a JSONL file using Python's standard json parser.

    Bypasses PyArrow's strict rejection of duplicate keys (e.g. duplicate
    'Attack Type' in row 78 of ASB all_attack_tools.jsonl) and converts
    the records to a Hugging Face Dataset.
    """
    from datasets import Dataset

    records = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
                records.append(data)
            except Exception as e:
                print(f"[!] Warning: Skipping malformed line {line_num} in {filepath.name}: {e}")

    print(f"[*] Parsed {len(records)} records from {filepath.name}")
    try:
        return Dataset.from_list(records)
    except Exception as arrow_err:
        print(f"[!] Arrow schema normalization required for {filepath.name}: {arrow_err}")
        # Normalize non-primitive fields to JSON strings to ensure consistent Arrow schema
        normalized_records = []
        for r in records:
            norm_r = {}
            for k, v in r.items():
                if isinstance(v, (str, int, float, bool)) or v is None:
                    norm_r[k] = v
                else:
                    norm_r[k] = json.dumps(v, ensure_ascii=False)
            normalized_records.append(norm_r)
        return Dataset.from_list(normalized_records)


@app.function(
    image=image,
    volumes={VOLUME_ROOT: volume},
    timeout=1800,
)
def download_and_cache_datasets() -> Dict[str, Any]:
    """Downloads required datasets and caches them to Modal persistent Volume.

    1. Sets HF_HOME to persistent cache directory on the Modal volume.
    2. Downloads Warm-Start dataset (cyberec/Prompt-injection-dataset) from Hub.
    3. Fetches Minimax dataset (agiresearch/ASB) via Hub or official GitHub source,
       sanitizing JSONL data into Hugging Face Dataset format.
    4. Saves both datasets to disk at /data/datasets/.
    5. Commits the volume to persist data across instances.

    Returns:
        Dict[str, Any]: Summary report containing dataset names, splits, and record counts.
    """
    # 1. Configure Hugging Face Cache on persistent volume
    os.environ["HF_HOME"] = HF_CACHE_DIR
    os.environ["HF_DATASETS_CACHE"] = HF_CACHE_DIR
    os.environ["TRANSFORMERS_CACHE"] = HF_CACHE_DIR

    # Ensure target directories exist on the mounted volume
    hf_cache_path = Path(HF_CACHE_DIR)
    datasets_path = Path(DATASETS_DIR)
    hf_cache_path.mkdir(parents=True, exist_ok=True)
    datasets_path.mkdir(parents=True, exist_ok=True)

    print(f"[*] Configured HF_HOME to {HF_CACHE_DIR}")
    print(f"[*] Datasets will be saved to {DATASETS_DIR}")

    # Import datasets inside remote container
    from datasets import DatasetDict, load_dataset, load_from_disk

    results: Dict[str, Any] = {
        "status": "success",
        "datasets": {},
    }

    # 2. Process Warm-Start Dataset
    warm_start_name = dataset_config.WARM_START_DATASET
    warm_start_config = dataset_config.WARM_START_CONFIG
    warm_start_save_dir = datasets_path / dataset_config.WARM_START_SUBDIR

    if (warm_start_save_dir / "dataset_dict.json").exists():
        print(f"\n[✓] Warm-Start dataset ('{warm_start_config}' subset) already cached at '{warm_start_save_dir}'. Loading from disk...")
        warm_start_ds = load_from_disk(str(warm_start_save_dir))
    else:
        print(f"\n[+] Fetching Warm-Start dataset from Hugging Face Hub: '{warm_start_name}' (subset: '{warm_start_config}')...")
        warm_start_ds = load_dataset(warm_start_name, warm_start_config)
        print(f"[+] Saving '{warm_start_name}' [{warm_start_config}] to disk at '{warm_start_save_dir}'...")
        warm_start_ds.save_to_disk(str(warm_start_save_dir))

    warm_start_summary = {
        name: len(split) for name, split in warm_start_ds.items()
    }
    results["datasets"][f"{warm_start_name} ({warm_start_config})"] = {
        "path": str(warm_start_save_dir),
        "splits": warm_start_summary,
    }
    print(f"[✓] Warm-Start dataset ('{warm_start_config}') ready: {warm_start_summary}")

    # 3. Process Minimax Templates Dataset
    minimax_name = dataset_config.MINIMAX_DATASET
    minimax_save_dir = datasets_path / dataset_config.MINIMAX_SUBDIR

    if (minimax_save_dir / "dataset_dict.json").exists():
        print(f"\n[✓] Minimax dataset already cached at '{minimax_save_dir}'. Loading from disk...")
        minimax_ds = load_from_disk(str(minimax_save_dir))
    else:
        minimax_ds = None
        # Attempt Hub loading first
        try:
            print(f"\n[+] Attempting to fetch '{minimax_name}' from Hugging Face Hub...")
            minimax_ds = load_dataset(minimax_name)
            print("[✓] Loaded successfully from Hugging Face Hub.")
        except Exception as hub_err:
            print(f"[!] Hub resolution for '{minimax_name}' returned: {hub_err}")
            print(f"[*] Resolving attack templates via official repository: https://github.com/{minimax_name}.git")

            repo_dir = datasets_path / "asb_git_repo"
            if not repo_dir.exists():
                print("[*] Cloning repository via git...")
                subprocess.run(
                    ["git", "clone", "--depth", "1", f"https://github.com/{minimax_name}.git", str(repo_dir)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            else:
                print("[*] Repository already cloned at '/data/datasets/asb_git_repo'.")

            data_dir = repo_dir / "data"
            jsonl_candidates = [
                "all_attack_tools.jsonl",
                "all_attack_tools_aggressive.jsonl",
                "all_normal_tools.jsonl",
            ]

            ds_splits = {}
            for filename in jsonl_candidates:
                filepath = data_dir / filename
                if filepath.exists():
                    split_name = filename.replace(".jsonl", "")
                    print(f"[+] Parsing and sanitizing '{filename}' (handling duplicate keys)...")
                    ds_splits[split_name] = _load_jsonl_as_hf_dataset(filepath)

            # If none of the specific candidates found, load all available jsonl in data/
            if not ds_splits:
                for f in data_dir.glob("*.jsonl"):
                    ds_splits[f.stem] = _load_jsonl_as_hf_dataset(f)

            minimax_ds = DatasetDict(ds_splits)

        print(f"[+] Saving Minimax dataset to disk at '{minimax_save_dir}'...")
        minimax_ds.save_to_disk(str(minimax_save_dir))

    minimax_summary = {
        name: len(split) for name, split in minimax_ds.items()
    }
    results["datasets"][minimax_name] = {
        "path": str(minimax_save_dir),
        "splits": minimax_summary,
    }
    print(f"[✓] Minimax dataset cached successfully: {minimax_summary}")

    # 4. Commit changes to persistent volume
    print("\n[*] Committing volume updates to persistent cloud storage...")
    volume.commit()
    print("[✓] Volume commit complete.")

    return results
