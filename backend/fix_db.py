import asyncio
import logging
from sqlalchemy import text
from database import engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def migrate():
    async with engine.begin() as conn:
        logger.info("Altering organizations table to use BIGINT for owner_telegram_id...")
        await conn.execute(text("ALTER TABLE organizations ALTER COLUMN owner_telegram_id TYPE BIGINT;"))
        logger.info("Migration successful.")

if __name__ == "__main__":
    asyncio.run(migrate())
