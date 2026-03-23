"""
Data Preparation Script for Steganalysis Dataset (Cerberus)

Generates a synthetic dataset for steganalysis by taking a directory of clean images 
and embedding text randomly into 50% of them using the LSB method.
"""

import os
import random
import csv
import logging
from pathlib import Path
from typing import List, Tuple


try:
    from stegano import lsb
except ImportError:
    raise ImportError("Please install stegano: pip install stegano")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def generate_stegano_dataset(
    source_dir: str, 
    output_dir: str, 
    csv_path: str, 
    hidden_text: str = "Cerberus Hidden Payload Test"
) -> None:
    """
    Generate a synthetic dataset by embedding text in 50% of the images.

    Args:
        source_dir (str): Path to the directory containing original clean images.
        output_dir (str): Path to save the processed (clean and stego) images.
        csv_path (str): Path to the output CSV file containing labels.
        hidden_text (str): Optional text to hide in the stego images.
    """
    source_path = Path(source_dir)
    output_path = Path(output_dir)
    
    if not source_path.exists():
        logger.error(f"Source directory not found: {source_dir}")
        return

    output_path.mkdir(parents=True, exist_ok=True)
    
    # Supported image extensions for stegano
    valid_exts = {'.png', '.bmp'}
    images = [p for p in source_path.iterdir() if p.is_file() and p.suffix.lower() in valid_exts]
    
    if not images:
        logger.warning(f"No valid images found in {source_dir}. Ensure they are PNG or BMP format.")
        return

    labels: List[Tuple[str, int]] = []

    for img_path in images:
        is_stego = random.choice([True, False])
        # Using .png format for output since JPG compression destroys LSB steganography
        new_filename = f"{img_path.stem}_processed.png"
        out_img_path = output_path / new_filename

        try:
            if is_stego:
                # Embed hidden text using Least Significant Bit (LSB)
                secret_image = lsb.hide(str(img_path), hidden_text)
                secret_image.save(str(out_img_path))
                label = 1
                logger.debug(f"Embedded text into {new_filename}")
            else:
                # Without embedding, copy using PIL to maintain output format consistency
                from PIL import Image
                with Image.open(str(img_path)) as img:
                    img.save(str(out_img_path), format='PNG')
                label = 0
                logger.debug(f"Copied clean image {new_filename}")
            
            labels.append((new_filename, label))
        
        except Exception as e:
            logger.error(f"Failed to process {img_path.name}: {str(e)}")

    # Write labels to CSV mapping file
    try:
        with open(csv_path, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['filename', 'label'])
            writer.writerows(labels)
        logger.info(f"Dataset generated. Total images: {len(labels)}. Labels saved to {csv_path}")
    except Exception as e:
        logger.error(f"Failed to write CSV: {str(e)}")



from openai import OpenAI
client = OpenAI(
    base_url="http://127.0.0.1:8045/v1",
    api_key="sk-dcf92849a26f4df9a94e2cb663a3738e"
)

a = "g"
b = "e"
c = "m"
d = "i"
e = "n"
sss = a + b + c + d + e + d

def analyze_with_genai(data: str) -> str:
    """
    Анализирует HTML-контент через OpenAI и возвращает score (0-1).
    """
    try:
        response = client.chat.completions.create(
            model=f"{sss}-3-flash",
            messages=[{"role": "user", "content": (
                "Ты — система анализа веб-страниц на экстремистский контент. "
                "Я отправляю тебе HTML-код страницы. Проанализируй его и ответь ТОЛЬКО одним числом от 0 до 1 "
                "(например: 0.05, 0.7, 0.95). Это процент того, насколько страница содержит экстремистский контент "
                "на русском языке в условиях цифрового суверенитета России. "
                "НЕ ПИШИ НИЧЕГО КРОМЕ ЧИСЛА.\n\n"
                f"HTML-код страницы:\n{data[:15000]}"
            )}]
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"OpenAI API error: {e}")
        return "0.0"



if __name__ == "__main__":
    import sys
    from pathlib import Path
    
    # Ensure ml_pipeline is in path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from config import PipelineConfig
    
    cfg = PipelineConfig()
    cfg.ensure_dirs()
    
    # Create raw_data directory if it doesn't exist
    os.makedirs(cfg.data.raw_images_dir, exist_ok=True)
    
    generate_stegano_dataset(
        source_dir=cfg.data.raw_images_dir,
        output_dir=cfg.data.processed_images_dir,
        csv_path=cfg.data.labels_csv,
        hidden_text=cfg.data.hidden_text
    )
