import asyncio
import traceback

try:
    from database import engine, Base
    import models
    
    async def test():
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            print("Tables created OK")
        except Exception as e:
            print(f"DB ERROR: {e}")
            traceback.print_exc()
        finally:
            await engine.dispose()
    
    asyncio.run(test())
except Exception as e:
    print(f"IMPORT ERROR: {e}")
    traceback.print_exc()
