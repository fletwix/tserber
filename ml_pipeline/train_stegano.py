"""
Steganalysis Pipeline (Cerberus)

Extracts features using a pre-trained CNN (ResNet50) without the top layer
and trains a lightweight SVM classifier for detecting LSB steganography anomalies.
Optimized for batch extraction to fit inside 4GB VRAM constraints.
"""

import os
import logging
from pathlib import Path
from typing import Tuple, List, Optional
import numpy as np
import pandas as pd

import torch
import torch.nn as nn
from torchvision import models, transforms
from torch.utils.data import DataLoader, Dataset
from PIL import Image

from sklearn.svm import SVC
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
import joblib

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ImageStegoDataset(Dataset):
    """Custom Dataset to load images and labels for feature extraction."""
    def __init__(self, df: pd.DataFrame, image_dir: str, transform: transforms.Compose):
        self.df = df
        self.image_dir = Path(image_dir)
        self.transform = transform

    def __len__(self) -> int:
        return len(self.df)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, int]:
        row = self.df.iloc[idx]
        img_name = row['filename']
        label = int(row['label'])
        
        img_path = self.image_dir / img_name
        try:
            image = Image.open(img_path).convert('RGB')
        except Exception as e:
            logger.warning(f"Error loading image {img_path}: {e}")
            # Return dummy on failure to prevent crash in batch logic
            image = Image.new('RGB', (224, 224))
            
        tensor_img = self.transform(image)
        return tensor_img, label

def extract_features(
    csv_path: str,
    image_dir: str,
    batch_size: int = 16  # Small batch to fit 4GB VRAM
) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
    """
    Passes images through a ResNet50 (headless) to gather feature embeddings.
    """
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Extracting features using device: {device}")

    try:
        df = pd.read_csv(csv_path)
    except FileNotFoundError:
        logger.error(f"CSV file not found at {csv_path}")
        return None, None

    # Transform matching ResNet ImageNet stats
    transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    dataset = ImageStegoDataset(df, image_dir, transform)
    dataloader = DataLoader(dataset, batch_size=batch_size, shuffle=False)

    # Initialize Headless ResNet50
    # Loading raw model architecture without final FC
    resnet = models.resnet50(weights=models.ResNet50_Weights.IMAGENET1K_V1)
    modules = list(resnet.children())[:-1] # Remove classification layer
    model = nn.Sequential(*modules)
    for p in model.parameters():
        p.requires_grad = False
        
    model = model.to(device)
    model.eval()

    all_features = []
    all_labels = []

    logger.info(f"Processing {len(dataset)} images in batches of {batch_size}...")
    
    with torch.no_grad():
        for i, (images, labels) in enumerate(dataloader):
            images = images.to(device)
            # Output shape: (batch_size, 2048, 1, 1)
            features = model(images)
            # Flatten to (batch_size, 2048)
            features = features.view(features.size(0), -1)
            
            all_features.append(features.cpu().numpy())
            all_labels.append(labels.numpy())
            
            if (i+1) % 10 == 0:
                logger.info(f"Processed { (i+1) * batch_size } images...")

    X = np.vstack(all_features)
    y = np.concatenate(all_labels)
    logger.info(f"Feature extraction completed. Matrix shape: {X.shape}")
    
    # Free VRAM explicitly
    del model
    torch.cuda.empty_cache()

    return X, y

def train_svm_pipeline(
    csv_path: str, 
    image_dir: str, 
    save_path: str = "models/stegano_svm.pkl"
) -> None:
    """
    Extracts features and trains SVM model.
    """
    X, y = extract_features(csv_path, image_dir)
    if X is None or y is None:
        logger.error("Feature extraction failed. Skipping training.")
        return

    logger.info("Splitting dataset into train/test...")
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    logger.info("Training Support Vector Machine classifier...")
    # SVM parameters can be tuned. RBF kernel is effective for complex embeddings
    svm_model = SVC(kernel='rbf', C=1.0, probability=True, random_state=42)
    svm_model.fit(X_train, y_train)

    logger.info("Evaluating model on test set...")
    preds = svm_model.predict(X_test)
    acc = accuracy_score(y_test, preds)
    logger.info(f"Accuracy: {acc:.4f}\n{classification_report(y_test, preds)}")

    # Save artifact
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    joblib.dump(svm_model, save_path)
    logger.info(f"Model successfully saved to: {save_path}")

if __name__ == "__main__":
    import sys
    from pathlib import Path
    
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from config import PipelineConfig
    
    cfg = PipelineConfig()
    cfg.ensure_dirs()
    
    # Test stub for integration
    train_svm_pipeline(
        csv_path=cfg.data.labels_csv,
        image_dir=cfg.data.processed_images_dir,
        save_path=cfg.stegano.svm_save_path
    )
