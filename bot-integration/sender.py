import aiohttp
from .config import BOT_TOKEN
import logging

logger = logging.getLogger(__name__)

async def send_telegram_report(chat_id: int, message: str):
    """
    Sends a message to a specific chat ID via Telegram Bot API.
    Used by the backend to report issues.
    """
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML"
    }
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, json=payload) as response:
                result = await response.json()
                if not result.get("ok"):
                    logger.error(f"Telegram API Error: {result}")
                else:
                    logger.info(f"Report sent to {chat_id}")
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")
