#!/usr/bin/env python3
"""
Cerberus ML Pipeline — CLI Entry Point

Usage:
    python run_pipeline.py --stage all          # Run full pipeline
    python run_pipeline.py --stage clone        # Clone models from HF
    python run_pipeline.py --stage data         # Prepare dataset
    python run_pipeline.py --stage text_train   # Train RuBERT classifier
    python run_pipeline.py --stage stegano      # Train stegano detector
    python run_pipeline.py --stage gpt_test     # Test GPT inference
"""

import argparse
import sys
import os

# Ensure ml_pipeline directory is on PYTHONPATH
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import PipelineConfig
from pipeline import CerberusPipeline


STAGES = ["all", "clone", "data", "text_train", "stegano", "gpt_test"]


def main():
    parser = argparse.ArgumentParser(
        description="Cerberus ML Pipeline — CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Stages:
  all          Run entire pipeline (clone → data → text → stegano)
  clone        Clone RuBERT and RuGPT from Hugging Face
  data         Generate steganalysis dataset from raw images
  text_train   Fine-tune RuBERT text classifier
  stegano      Train stegano detector (ResNet50 → SVM)
  gpt_test     Quick GPT inference test
        """,
    )

    parser.add_argument(
        "--stage",
        type=str,
        choices=STAGES,
        default="all",
        help="Pipeline stage to run (default: all)",
    )

    parser.add_argument(
        "--device",
        type=str,
        default="auto",
        choices=["auto", "cuda", "cpu"],
        help="Compute device (default: auto)",
    )

    parser.add_argument(
        "--epochs",
        type=int,
        default=None,
        help="Override number of training epochs",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Override batch size",
    )

    parser.add_argument(
        "--models",
        nargs="+",
        default=None,
        help="Models to clone: rubert rugpt (default: both)",
    )

    parser.add_argument(
        "--text",
        type=str,
        default=None,
        help="Text to analyze with GPT (for gpt_test stage)",
    )

    args = parser.parse_args()

    # Build config with overrides
    config = PipelineConfig(device=args.device)

    if args.epochs is not None:
        config.text.epochs = args.epochs
    if args.batch_size is not None:
        config.text.batch_size = args.batch_size

    pipeline = CerberusPipeline(config)

    # Dispatch
    stage = args.stage

    if stage == "all":
        pipeline.run_all()

    elif stage == "clone":
        results = pipeline.clone_models(models=args.models)
        for model, success in results.items():
            status = "✓" if success else "✗"
            print(f"  {status} {model}")

    elif stage == "data":
        pipeline.prepare_data()

    elif stage == "text_train":
        pipeline.train_text_classifier()

    elif stage == "stegano":
        pipeline.train_stegano_detector()

    elif stage == "gpt_test":
        text = args.text or "Приходите на встречу в 19:00, приносите с собой инструменты."
        result = pipeline.analyze_text(text)
        print(f"\nAnalysis result:")
        for k, v in result.items():
            print(f"  {k}: {v}")

    print("\n✓ Done.")


if __name__ == "__main__":
    main()
