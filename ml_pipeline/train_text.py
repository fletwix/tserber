"""
Text Classifier Fine-Tuning Script (Cerberus)

Fine-tunes DeepPavlov/rubert-base-cased for binary classification.
Optimized for low VRAM targets (e.g., GTX 1050 Ti 4GB) using gradient 
accumulation and mixed precision (AMP).
"""

import os
import logging
from typing import List, Dict, Any, Tuple
import numpy as np

import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoTokenizer, AutoModelForSequenceClassification, AdamW, get_linear_schedule_with_warmup
from torch.cuda.amp import autocast, GradScaler
from sklearn.metrics import f1_score

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TextDataset(Dataset):
    """Custom Dataset class for tokenizing text data compatible with PyTorch DataLoader."""
    def __init__(self, texts: List[str], labels: List[int], tokenizer: AutoTokenizer, max_len: int = 128):
        self.texts = texts
        self.labels = labels
        self.tokenizer = tokenizer
        self.max_len = max_len

    def __len__(self) -> int:
        return len(self.texts)

    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        text = str(self.texts[idx])
        label = self.labels[idx]

        encoding = self.tokenizer.encode_plus(
            text,
            add_special_tokens=True,
            max_length=self.max_len,
            padding='max_length',
            truncation=True,
            return_attention_mask=True,
            return_tensors='pt',
        )

        return {
            'input_ids': encoding['input_ids'].flatten(),
            'attention_mask': encoding['attention_mask'].flatten(),
            'labels': torch.tensor(label, dtype=torch.long)
        }

def train_model(
    train_texts: List[str], train_labels: List[int],
    val_texts: List[str], val_labels: List[int],
    model_name: str = "DeepPavlov/rubert-base-cased",
    epochs: int = 3,
    batch_size: int = 4,  # Reduced batch size specifically for 4GB VRAM
    accumulation_steps: int = 8, # Effective batch_size = 32
    max_len: int = 128,
    lr: float = 2e-5,
    save_path: str = "best_rubert_model"
) -> None:
    """
    Fine-tunes a transformer model securely within VRAM constraints utilizing mixed 
    precision and accumulated gradients. The final best weights are saved by F1 score.

    Args:
        train_texts (List[str]): List of training text samples.
        train_labels (List[int]): List of corresponding training labels.
        val_texts (List[str]): List of validation text samples.
        val_labels (List[int]): List of corresponding validation labels.
        model_name (str): Hugging Face model identifier.
        epochs (int): Number of training epochs.
        batch_size (int): Local batch size loaded into raw VRAM per step.
        accumulation_steps (int): Sub-batches combined before an optimizer update.
        max_len (int): Tokenization limit sequence length.
        lr (float): Peak learning rate for AdamW scheduler.
        save_path (str): Directory where the trained model checkpoits will be saved.
    """
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Initiating training using device: {device}")

    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForSequenceClassification.from_pretrained(model_name, num_labels=2)
    model = model.to(device)

    train_dataset = TextDataset(train_texts, train_labels, tokenizer, max_len)
    val_dataset = TextDataset(val_texts, val_labels, tokenizer, max_len)

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False)

    optimizer = AdamW(model.parameters(), lr=lr)
    total_steps = len(train_loader) * epochs // accumulation_steps
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=0, num_training_steps=total_steps)

    # Gradient Scaler handles FP16 operations safely
    scaler = GradScaler()
    best_f1 = 0.0

    for epoch in range(epochs):
        model.train()
        total_loss = 0
        optimizer.zero_grad()
        
        for step, batch in enumerate(train_loader):
            b_input_ids = batch['input_ids'].to(device)
            b_attention_mask = batch['attention_mask'].to(device)
            b_labels = batch['labels'].to(device)

            # Mixed-Precision context for speed and memory saving
            with autocast():
                outputs = model(b_input_ids, attention_mask=b_attention_mask, labels=b_labels)
                loss = outputs.loss / accumulation_steps

            # Scale and accumulate gradients
            scaler.scale(loss).backward()
            total_loss += loss.item() * accumulation_steps

            # Update weights at predefined accumulation thresholds
            if (step + 1) % accumulation_steps == 0 or (step + 1) == len(train_loader):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0) # Prevent exploding gradients
                
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()
                optimizer.zero_grad()
                
        avg_train_loss = total_loss / len(train_loader)
        
        # Validation Phase
        model.eval()
        val_preds = []
        val_true = []
        
        with torch.no_grad():
            for batch in val_loader:
                b_input_ids = batch['input_ids'].to(device)
                b_attention_mask = batch['attention_mask'].to(device)
                b_labels = batch['labels'].to(device)
                
                with autocast():
                    outputs = model(b_input_ids, attention_mask=b_attention_mask)
                    
                logits = outputs.logits
                preds = torch.argmax(logits, dim=1).cpu().numpy()
                val_preds.extend(preds)
                val_true.extend(b_labels.cpu().numpy())
                
        val_f1 = f1_score(val_true, val_preds)
        logger.info(f"Epoch {epoch+1}/{epochs} | Train Loss: {avg_train_loss:.4f} | Validation F1: {val_f1:.4f}")
        
        if val_f1 > best_f1:
            best_f1 = val_f1
            logger.info(f"New best F1 score ({best_f1:.4f}). Saving optimum model variant to {save_path}...")
            if not os.path.exists(save_path):
                os.makedirs(save_path)
            model.save_pretrained(save_path)
            tokenizer.save_pretrained(save_path)

if __name__ == "__main__":
    import sys
    from pathlib import Path
    
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from config import PipelineConfig
    
    cfg = PipelineConfig()
    cfg.ensure_dirs()
    
    # Demonstration stub. Replace these data extraction hooks with custom dataset imports
    # from pandas/CSV before pushing to actual fine-tuning stage.
    
    sample_texts = [
        "Обычный текст про погоду и природу.",
        "Это подозрительное сообщение с незаконным смыслом!",
        "Сегодня хороший день для программирования и науки.",
        "Этот материал содержит радикальный контент."
    ] * 20
    sample_labels = [0, 1, 0, 1] * 20
    
    train_model(
        train_texts=sample_texts,
        train_labels=sample_labels,
        val_texts=sample_texts,
        val_labels=sample_labels,
        model_name=cfg.text.model_name,
        epochs=1,
        batch_size=cfg.text.batch_size,
        accumulation_steps=cfg.text.accumulation_steps,
        max_len=cfg.text.max_len,
        lr=cfg.text.learning_rate,
        save_path=cfg.text.save_path
    )
