"""
Цербер Backend - FastAPI сервер для анализа веб-страниц
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
import logging
import time
import random
import json
import os
import sys
import re

# Add .venv to path for importing torch_models
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.venv'))
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends
from database import engine, Base, get_db
import models

# Загрузка чёрного списка РКН из JSON
_rkn_blacklist_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'rkn_blacklist.json')
try:
    with open(_rkn_blacklist_path, 'r', encoding='utf-8') as _f:
        _rkn_blacklist = set(json.load(_f))
    logging.getLogger(__name__).info(f'Loaded {len(_rkn_blacklist)} domains from rkn_blacklist.json')
except Exception as _e:
    _rkn_blacklist = set()
    logging.getLogger(__name__).error(f'Failed to load rkn_blacklist.json: {_e}')

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Цербер API",
    description="API для анализа веб-страниц на безопасность",
    version="1.0.0"
)

# Настройка CORS для Chrome расширения
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Разрешаем все origins для расширения
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PageAnalysisRequest(BaseModel):
    """Модель запроса для анализа страницы"""
    url: str
    html: Optional[str] = ""
    timestamp: Optional[str] = None


class StatusResponse(BaseModel):
    """Модель статуса"""
    text: str
    class_name: str  # 'success', 'warning', 'danger'


class PageAnalysisResponse(BaseModel):
    """Модель ответа анализа страницы"""
    success: bool
    url: str
    rkn_status: dict
    phishing_status: dict
    reputation_status: dict
    analysis_time: str
    html_length: int
    message: str


def check_rkn_registry(url: str) -> dict:
    """
    Проверка URL в реестре РКН по загруженному rkn_blacklist.json
    """
    from urllib.parse import urlparse
    try:
        parsed = urlparse(url)
        domain = parsed.hostname or ''
        domain = domain.lower()

        # Проверяем домен и без www.
        domains_to_check = [domain]
        if domain.startswith('www.'):
            domains_to_check.append(domain[4:])
        else:
            domains_to_check.append('www.' + domain)

        for d in domains_to_check:
            if d in _rkn_blacklist:
                return {"text": "найден в реестре", "class": "danger"}
    except Exception as e:
        logger.error(f'Ошибка при проверке РКН: {e}')

    return {"text": "не найден", "class": "success"}


def check_phishing(url: str, html: str) -> dict:
    """
    Проверка на фишинг
    В реальном приложении здесь будет ML-модель или API сервиса
    """
    # Заглушка для демонстрации
    phishing_indicators = ["login", "password", "credit-card", "verify-account"]
    suspicious_domains = ["phishing-site", "fake-bank", "scam"]
    
    # Проверяем URL
    for domain in suspicious_domains:
        if domain in url.lower():
            return {"text": "обнаружен!", "class": "danger"}
    
    # Простая проверка HTML на подозрительные паттерны
    html_lower = html.lower()
    suspicious_count = sum(1 for indicator in phishing_indicators if indicator in html_lower)
    
    if suspicious_count >= 3:
        return {"text": "подозрительно", "class": "warning"}
    
    return {"text": "не обнаружен", "class": "success"}


def check_reputation(url: str) -> dict:
    """
    Проверка репутации домена
    В реальном приложении здесь будет запрос к сервисам репутации
    """
    # Заглушка для демонстрации
    trusted_domains = ["google.com", "yandex.ru", "vk.com", "github.com", "microsoft.com"]
    suspicious_domains = ["suspicious-site", "unknown-domain", "new-site"]
    
    for domain in trusted_domains:
        if domain in url.lower():
            return {"text": "отличная", "class": "success"}
    
    for domain in suspicious_domains:
        if domain in url.lower():
            return {"text": "подозрительная", "class": "warning"}
    
    return {"text": "хорошая", "class": "success"}


@app.get("/")
async def root():
    """Корневой эндпоинт для проверки работоспособности"""
    return {
        "service": "Цербер API",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """Проверка здоровья сервиса"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.on_event("startup")
async def startup():
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Failed to connect to database on startup: {e}")
        logger.warning("Server will continue running but DB-dependent features may fail")

import json

_fallback_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "whitelist_fallback.json")

def _load_whitelist_fallback():
    if os.path.exists(_fallback_path):
        try:
            with open(_fallback_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def _save_whitelist_fallback(data):
    with open(_fallback_path, "w", encoding="utf-8") as f:
        json.dump(data, f)

class WhitelistRequest(BaseModel):
    url: str

@app.post("/whitelist")
async def add_to_whitelist(request: WhitelistRequest, db: AsyncSession = Depends(get_db)):
    # Extract domain from URL
    try:
        from urllib.parse import urlparse
        parsed = urlparse(request.url)
        domain = parsed.netloc or parsed.path
        if not domain:
            raise ValueError("Invalid URL")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid URL format")

    # Try Database
    try:
        result = await db.execute(select(models.Whitelist).where(models.Whitelist.domain == domain))
        existing = result.scalars().first()
        
        if not existing:
            new_entry = models.Whitelist(domain=domain)
            db.add(new_entry)
            await db.commit()
            return {"status": "added", "domain": domain}
        return {"status": "exists", "domain": domain}
    except Exception as e:
        logger.warning(f"DB failed during whitelist add, using fallback: {e}")
        # Fallback
        fallback_data = _load_whitelist_fallback()
        if domain not in fallback_data:
            fallback_data.append(domain)
            _save_whitelist_fallback(fallback_data)
            return {"status": "added", "domain": domain, "fallback": True}
        return {"status": "exists", "domain": domain, "fallback": True}

@app.get("/whitelist")
async def get_whitelist(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(models.Whitelist))
        domains = result.scalars().all()
        return [d.domain for d in domains] + _load_whitelist_fallback()
    except Exception as e:
        logger.warning(f"DB failed during whitelist get, using fallback: {e}")
        return _load_whitelist_fallback()


@app.post("/analyze", response_model=PageAnalysisResponse)
async def analyze_page(request: PageAnalysisRequest):
    """
    Анализ веб-страницы на безопасность
    
    Принимает URL и HTML страницы, возвращает результаты проверок:
    - Реестр РКН
    - Фишинг
    - Репутация домена
    """
    logger.info(f"Получен запрос на анализ: {request.url}")
    logger.info(f"Размер HTML: {len(request.html) if request.html else 0} символов")
    
    time.sleep(random.uniform(1, 3))
    
    try:
        # Выполняем проверки
        rkn_result = check_rkn_registry(request.url)
        phishing_result = check_phishing(request.url, request.html)
        reputation_result = check_reputation(request.url)
        
        response = PageAnalysisResponse(
            success=True,
            url=request.url,
            rkn_status=rkn_result,
            phishing_status=phishing_result,
            reputation_status=reputation_result,
            analysis_time=datetime.now().isoformat(),
            html_length=len(request.html),
            message="Анализ завершен успешно"
        )
        
        logger.info(f"Анализ завершен для: {request.url}")
        return response
        
    except Exception as e:
        logger.error(f"Ошибка при анализе: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Ошибка анализа: {str(e)}")

# --- ML Analysis Endpoint ---

class MLAnalyzeRequest(BaseModel):
    url: str
    html: Optional[str] = ""

@app.post("/api/ml/analyze")
async def ml_analyze(request: MLAnalyzeRequest):
    """
    ML-анализ страницы.
    Получает HTML страницы (или скачивает её), извлекает текст, анализирует.
    Возвращает score (0-100%) и решение safe/unsafe.
    """
    logger.info(f"ML-анализ запрошен для: {request.url}")
    
    try:
        from torch_models import rugpt_rubert_work
        
        # Используем HTML текст, полученный и очищенный расширением
        html = request.html
        if not html or len(html.strip()) < 10:
            logger.warning(f"Расширение передало пустой HTML для: {request.url}")
            html = ""
        
        # Вызываем модель
        result = rugpt_rubert_work(html=html, url=request.url)
        logger.info(f"ML result: score={result['score']}%, safe={result['safe']}")
        
        return {
            "safe": result["safe"],
            "score": result["score"],
            "reason": result["reason"],
            "raw_response": result.get("raw_response", "")
        }
        
    except Exception as e:
        logger.error(f"ML analysis error: {e}")
        return {
            "safe": True,
            "score": 0,
            "reason": f"Ошибка ML: {str(e)}",
            "error": True
        }

# --- Organization Endpoints ---

class OrgValidateRequest(BaseModel):
    invite_code: str

class OrgJoinRequest(BaseModel):
    invite_code: str
    extension_id: str

class ReportRequest(BaseModel):
    extension_id: str
    url: str
    reason: str

@app.post("/api/org/validate")
async def validate_org(request: OrgValidateRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.Organization).where(models.Organization.invite_code == request.invite_code))
    org = result.scalars().first()
    if org:
        return {"valid": True, "org_name": org.name}
    return {"valid": False}

@app.post("/api/org/join")
async def join_org(request: OrgJoinRequest, db: AsyncSession = Depends(get_db)):
    # Validate Code
    result = await db.execute(select(models.Organization).where(models.Organization.invite_code == request.invite_code))
    org = result.scalars().first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    # Check if user already exists
    result = await db.execute(select(models.OrganizationUser).where(models.OrganizationUser.extension_id == request.extension_id))
    existing_user = result.scalars().first()

    if existing_user:
        if existing_user.org_id != org.id:
            # Update org if different? For now, let's just update
            existing_user.org_id = org.id
            await db.commit()
        return {"status": "joined", "org_name": org.name}

    new_user = models.OrganizationUser(org_id=org.id, extension_id=request.extension_id)
    db.add(new_user)
    await db.commit()
    return {"status": "joined", "org_name": org.name}

@app.post("/api/report")
async def report_content(request: ReportRequest, db: AsyncSession = Depends(get_db)):
    # Find User and Org
    result = await db.execute(select(models.OrganizationUser).where(models.OrganizationUser.extension_id == request.extension_id))
    user = result.scalars().first()
    
    if not user:
        # Not linked to any org, but we can still return success to not break the flow, or error
        # Requirement says "if not created link... check for validity". 
        # But here we assume report happens when browsing.
        return {"status": "ignored", "reason": "not_linked"}

    org_result = await db.execute(select(models.Organization).where(models.Organization.id == user.org_id))
    org = org_result.scalars().first()
    
    if org:
        pass
        # TODO: Send notification to Bot
        # We need a way to communicate with the Bot. 
        # 1. Shared Database: The bot polls DB (slow)
        # 2. HTTP Request to Bot: We can run a webhook server on the bot or use Telegram API directly if we have the token here.
        # Let's use direct Telegram API call here for simplicity if allowed, OR write to a "reports" table and have the bot poll/listen.
        # Better: Since we are writing the bot code too, let's expose a local localhost endpoint on the bot or use a shared queue.
        # SIMPLEST for this task: Use a helper function that sends message via aiogram Bot instance if we init it here, 
        # OR just HTTP post to Telegram API using `requests` or `aiohttp`.
        
        try:
            # We need the BOT_TOKEN. It should be in a config. 
            # For now, I will add a TODO to implement the actual sending when I setup the bot configuration.
            # actually, I can import the bot reporting function later.
            
            # Let's assume we have a function or we just call Telegram API directly.
            # I'll create a simple async function to send message.
            from bot_integration.sender import send_telegram_report
            await send_telegram_report(org.owner_telegram_id, f"🚨 <b>EXTREMIST CONTENT REPORT</b>\n\nUser: {request.extension_id}\nURL: {request.url}\nReason: {request.reason}")
            
        except Exception as e:
            logger.error(f"Failed to send telegram report: {e}")
            
    return {"status": "reported"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
