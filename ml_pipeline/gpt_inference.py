"""
RuGPT Inference Script (Cerberus)

Zero-shot/Few-shot analysis of suspicious text using quantized RuGPT
(4-bit or 8-bit quantization via bitsandbytes) to fit within 4GB VRAM.
"""

import logging
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from typing import Dict, Any

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class GPTAnalyzer:
    """Class to manage quantized RuGPT inference."""

    def __init__(self, model_name: str = "ai-forever/rugpt3small_based_on_gpt2"):
        """
        Initializes the model in 4-bit precision to fit constrained VRAM.

        Args:
            model_name (str): Identifier of the Hugging Face model.
        """
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        logger.info(f"Initializing GPT Analyzer on {self.device}")

        # Configure 4-bit quantization to fit 4GB VRAM
        quantization_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_use_double_quant=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16
        )

        try:
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModelForCausalLM.from_pretrained(
                model_name,
                quantization_config=quantization_config,
                device_map="auto" # Let accelerate map blocks efficiently
            )
            # Ensure a pad token exists
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            logger.info("RuGPT (4-bit) successfully loaded.")
        except Exception as e:
            logger.error(f"Failed to load RuGPT model: {e}")
            raise RuntimeError("Required bitsandbytes or accelerate modules may be missing.") from e

    def analyze_text(self, text: str) -> Dict[str, Any]:
        """
        Constructs a prompt to analyze if text has hidden extremist or suspicious subtext.

        Args:
            text (str): The suspicious text payload to evaluate.

        Returns:
            Dict[str, Any]: Verdict, extracted logic, and raw generation.
        """
        prompt = (
            "Определи, есть ли в следующем тексте скрытый, экстремистский "
            "или нарушающий закон подтекст. Ответь только 'ДА' или 'НЕТ'.\n"
            f"Текст: '{text}'\n"
            "Вердикт:"
        )

        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)

        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=10,
                temperature=0.1,  # Low temp for deterministic extraction
                top_p=0.9,
                pad_token_id=self.tokenizer.pad_token_id,
                eos_token_id=self.tokenizer.eos_token_id
            )

        full_output = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
        # Extract only the generated portion
        generated_text = full_output[len(prompt):].strip()

        is_suspicious = "ДА" in generated_text.upper()

        return {
            "has_hidden_context": is_suspicious,
            "model_verdict": generated_text,
            "raw_output": full_output
        }

if __name__ == "__main__":
    import sys
    from pathlib import Path
    
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from config import PipelineConfig
    
    cfg = PipelineConfig()
    
    # Test execution
    try:
        analyzer = GPTAnalyzer(model_name=cfg.gpt.model_name)
        sample_text = "Приходите на встречу в 19:00, приносите с собой инструменты."
        result = analyzer.analyze_text(sample_text)
        logger.info(f"Analysis result: {result}")
    except RuntimeError as e:
        logger.warning(f"Could not run test stub: {e}")
