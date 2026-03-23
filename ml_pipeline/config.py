"""
Cerberus ML Pipeline — Unified Configuration

Central configuration for all pipeline stages: data preparation,
text classification (RuBERT), steganography detection, and GPT inference.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

# Base directory of the ml_pipeline package
BASE_DIR = Path(__file__).resolve().parent


@dataclass
class DataConfig:
    """Configuration for dataset preparation."""
    raw_images_dir: str = str(BASE_DIR / "raw_data")
    processed_images_dir: str = str(BASE_DIR / "dataset" / "images")
    labels_csv: str = str(BASE_DIR / "dataset" / "labels.csv")
    hidden_text: str = "Cerberus Hidden Payload Test"


@dataclass
class TextTrainConfig:
    """Hyperparameters for RuBERT text classification fine-tuning."""
    model_name: str = "DeepPavlov/rubert-base-cased"
    local_model_path: str = str(BASE_DIR / "models" / "rubert-base-cased")
    save_path: str = str(BASE_DIR / "models" / "best_rubert")
    epochs: int = 3
    batch_size: int = 4        # For 4GB VRAM
    accumulation_steps: int = 8  # Effective batch = 32
    max_len: int = 128
    learning_rate: float = 2e-5


@dataclass
class SteganoConfig:
    """Configuration for steganography detection pipeline."""
    feature_extractor: str = "resnet50"
    svm_save_path: str = str(BASE_DIR / "models" / "stegano_svm.pkl")
    batch_size: int = 16
    test_size: float = 0.2


@dataclass
class GPTConfig:
    """Configuration for RuGPT zero-shot inference."""
    model_name: str = "ai-forever/rugpt3small_based_on_gpt2"
    local_model_path: str = str(BASE_DIR / "models" / "rugpt3small_based_on_gpt2")
    max_new_tokens: int = 10
    temperature: float = 0.1
    top_p: float = 0.9
    load_in_4bit: bool = True


@dataclass
class PipelineConfig:
    """Master configuration aggregating all sub-configs."""
    data: DataConfig = field(default_factory=DataConfig)
    text: TextTrainConfig = field(default_factory=TextTrainConfig)
    stegano: SteganoConfig = field(default_factory=SteganoConfig)
    gpt: GPTConfig = field(default_factory=GPTConfig)
    
    # General
    device: str = "auto"  # "auto", "cuda", "cpu"
    models_dir: str = str(BASE_DIR / "models")
    log_level: str = "INFO"

    def ensure_dirs(self):
        """Create necessary directories."""
        os.makedirs(self.models_dir, exist_ok=True)
        os.makedirs(self.data.processed_images_dir, exist_ok=True)
        os.makedirs(os.path.dirname(self.stegano.svm_save_path), exist_ok=True)

    def resolve_device(self):
        """Resolve 'auto' to actual device."""
        if self.device == "auto":
            import torch
            return "cuda" if torch.cuda.is_available() else "cpu"
        return self.device

    def __repr__(self):
        return (
            f"PipelineConfig(\n"
            f"  device={self.device},\n"
            f"  models_dir={self.models_dir},\n"
            f"  text.model={self.text.model_name},\n"
            f"  gpt.model={self.gpt.model_name}\n"
            f")"
        )
