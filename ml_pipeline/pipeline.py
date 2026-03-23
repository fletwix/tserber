"""
Cerberus ML Pipeline — Orchestrator

Manages the full ML pipeline:
  1. Data preparation (stegano dataset generation)
  2. Text classifier training (RuBERT fine-tuning)
  3. Steganalysis model training (ResNet50 → SVM)
  4. GPT inference (RuGPT zero-shot analysis)
  5. Model cloning from Hugging Face
"""

import os
import subprocess
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any

from config import PipelineConfig

logger = logging.getLogger(__name__)


class CerberusPipeline:
    """Orchestrator for the entire Cerberus ML pipeline."""

    HUGGINGFACE_REPOS = {
        "rubert": {
            "url": "https://huggingface.co/DeepPavlov/rubert-base-cased",
            "dir": "rubert-base-cased",
        },
        "rugpt": {
            "url": "https://huggingface.co/ai-forever/rugpt3small_based_on_gpt2",
            "dir": "rugpt3small_based_on_gpt2",
        },
    }

    def __init__(self, config: Optional[PipelineConfig] = None):
        self.config = config or PipelineConfig()
        self.config.ensure_dirs()
        self._setup_logging()
        logger.info(f"CerberusPipeline initialized. Device: {self.config.resolve_device()}")

    def _setup_logging(self):
        logging.basicConfig(
            level=getattr(logging, self.config.log_level),
            format="%(asctime)s | %(name)-25s | %(levelname)-7s | %(message)s",
            datefmt="%H:%M:%S",
        )

    # ─────────────────────────────────────────────
    # Stage 0: Clone models from Hugging Face
    # ─────────────────────────────────────────────
    def clone_models(self, models: Optional[List[str]] = None) -> Dict[str, bool]:
        """
        Clone model repositories from Hugging Face using git-lfs.

        Args:
            models: List of model keys to clone ("rubert", "rugpt").
                    If None, clones all.

        Returns:
            Dict mapping model key to success status.
        """
        if models is None:
            models = list(self.HUGGINGFACE_REPOS.keys())

        results = {}
        models_dir = Path(self.config.models_dir)

        # Check git-lfs availability
        try:
            subprocess.run(["git", "lfs", "version"], capture_output=True, check=True)
            logger.info("git-lfs detected ✓")
        except (subprocess.CalledProcessError, FileNotFoundError):
            logger.warning(
                "git-lfs NOT found! Model weights will be downloaded as pointers only. "
                "Install git-lfs: https://git-lfs.com"
            )

        for key in models:
            repo = self.HUGGINGFACE_REPOS.get(key)
            if not repo:
                logger.error(f"Unknown model key: '{key}'. Available: {list(self.HUGGINGFACE_REPOS.keys())}")
                results[key] = False
                continue

            target_dir = models_dir / repo["dir"]

            if target_dir.exists() and any(target_dir.iterdir()):
                logger.info(f"'{key}' already exists at {target_dir}. Skipping clone.")
                results[key] = True
                continue

            logger.info(f"Cloning '{key}' from {repo['url']} → {target_dir}")
            try:
                subprocess.run(
                    ["git", "clone", repo["url"], str(target_dir)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                logger.info(f"✓ Successfully cloned '{key}'")
                results[key] = True
            except subprocess.CalledProcessError as e:
                logger.error(f"✗ Failed to clone '{key}': {e.stderr}")
                results[key] = False
            except FileNotFoundError:
                logger.error("git is not installed. Cannot clone models.")
                results[key] = False

        return results

    # ─────────────────────────────────────────────
    # Stage 1: Data preparation
    # ─────────────────────────────────────────────
    def prepare_data(self) -> None:
        """Generate steganalysis dataset from raw images."""
        logger.info("═══ Stage 1: Data Preparation ═══")
        from data_prep import generate_stegano_dataset

        generate_stegano_dataset(
            source_dir=self.config.data.raw_images_dir,
            output_dir=self.config.data.processed_images_dir,
            csv_path=self.config.data.labels_csv,
            hidden_text=self.config.data.hidden_text,
        )
        logger.info("Data preparation complete.")

    # ─────────────────────────────────────────────
    # Stage 2: Text classifier training (RuBERT)
    # ─────────────────────────────────────────────
    def train_text_classifier(
        self,
        train_texts: Optional[List[str]] = None,
        train_labels: Optional[List[int]] = None,
        val_texts: Optional[List[str]] = None,
        val_labels: Optional[List[int]] = None,
    ) -> None:
        """
        Fine-tune RuBERT for text classification.
        Falls back to stub data if no arguments provided.
        """
        logger.info("═══ Stage 2: Text Classifier Training (RuBERT) ═══")
        from train_text import train_model

        cfg = self.config.text

        # Use local model if available
        model_name = cfg.model_name
        local_path = Path(cfg.local_model_path)
        if local_path.exists() and any(local_path.iterdir()):
            model_name = str(local_path)
            logger.info(f"Using local model: {model_name}")

        # Stub data for testing
        if train_texts is None:
            logger.warning("No training data provided — using stub data for testing.")
            train_texts = [
                "Обычный текст про погоду и природу.",
                "Это подозрительное сообщение с незаконным смыслом!",
                "Сегодня хороший день для программирования.",
                "Этот материал содержит радикальный контент.",
            ] * 20
            train_labels = [0, 1, 0, 1] * 20
            val_texts = train_texts
            val_labels = train_labels

        train_model(
            train_texts=train_texts,
            train_labels=train_labels,
            val_texts=val_texts,
            val_labels=val_labels,
            model_name=model_name,
            epochs=cfg.epochs,
            batch_size=cfg.batch_size,
            accumulation_steps=cfg.accumulation_steps,
            max_len=cfg.max_len,
            lr=cfg.learning_rate,
            save_path=cfg.save_path,
        )
        logger.info("Text classifier training complete.")

    # ─────────────────────────────────────────────
    # Stage 3: Steganalysis training
    # ─────────────────────────────────────────────
    def train_stegano_detector(self) -> None:
        """Train SVM on ResNet50 embeddings for steganalysis."""
        logger.info("═══ Stage 3: Steganalysis Detector Training ═══")
        from train_stegano import train_svm_pipeline

        train_svm_pipeline(
            csv_path=self.config.data.labels_csv,
            image_dir=self.config.data.processed_images_dir,
            save_path=self.config.stegano.svm_save_path,
        )
        logger.info("Steganalysis training complete.")

    # ─────────────────────────────────────────────
    # Stage 4: GPT inference
    # ─────────────────────────────────────────────
    def analyze_text(self, text: str) -> Dict[str, Any]:
        """Run zero-shot analysis via RuGPT."""
        logger.info("═══ Stage 4: GPT Inference ═══")
        from gpt_inference import GPTAnalyzer

        cfg = self.config.gpt
        model_name = cfg.model_name
        local_path = Path(cfg.local_model_path)
        if local_path.exists() and any(local_path.iterdir()):
            model_name = str(local_path)
            logger.info(f"Using local GPT model: {model_name}")

        analyzer = GPTAnalyzer(model_name=model_name)
        result = analyzer.analyze_text(text)
        logger.info(f"GPT analysis result: {result}")
        return result

    # ─────────────────────────────────────────────
    # Full pipeline
    # ─────────────────────────────────────────────
    def run_all(self) -> None:
        """Run the entire pipeline: clone → data → train text → train stegano."""
        logger.info("╔══════════════════════════════════════╗")
        logger.info("║   Cerberus ML Pipeline — Full Run    ║")
        logger.info("╚══════════════════════════════════════╝")

        self.clone_models()
        self.prepare_data()
        self.train_text_classifier()
        self.train_stegano_detector()

        logger.info("═══ All pipeline stages completed ═══")


if __name__ == "__main__":
    pipeline = CerberusPipeline()
    pipeline.run_all()
