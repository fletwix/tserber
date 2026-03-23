import asyncio
import sys
import os

# Add backend to sys.path so we can import database and models
sys.path.append(os.path.abspath("backend"))

from database import engine, Base
import models

async def reset_db():
    print("Connecting to database...")
    async with engine.begin() as conn:
        print("Dropping all tables...")
        await conn.run_sync(Base.metadata.drop_all)
        print("Recreating all tables...")
        await conn.run_sync(Base.metadata.create_all)
        print("Database reset complete.")

if __name__ == "__main__":
    try:
        if sys.platform == 'win32':
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(reset_db())
    except Exception as e:
        print(f"Error resetting database: {e}")
