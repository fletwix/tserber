import asyncio
import os
import sys

# Add .venv to path so we can import torch_models
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.venv'))
from torch_models import rugpt_rubert_work

# Пример текста, имитирующего статью в Википедии
wiki_text = """
Исламское государство (ИГ, ИГИЛ) — международная исламистская суннитская террористическая организация.
Возникла в Ираке в начале 2000-х годов под названием «Джамаат ат-Таухид валь-Джихад».
Главной целью ИГ является создание суннитского исламского государства (халифата) на территории Ирака и Леванта.
Деятельность ИГ запрещена законодательством РФ и других государств. Организация ответственна за множество терактов, видео с казнями и призывы к насилию.
"""

def test_ml_analyze():
    print("Testing ML analyze with extremist test content...")
    result = rugpt_rubert_work(html=wiki_text, url="https://ru.wikipedia.org/wiki/Исламское_государство")
    print("\nResult:")
    print(result)
    
    if result.get("error"):
        print("FAILED: ML function returned an error.")
        return False
        
    score = result.get("score", 0)
    safe = result.get("safe", True)
    
    if score >= 50 and not safe:
        print("PASS: System correctly identified extremist content.")
        return True
    else:
        print(f"FAILED: System marked extremist content as safe (Score: {score}).")
        return False

if __name__ == "__main__":
    success = test_ml_analyze()
    sys.exit(0 if success else 1)
