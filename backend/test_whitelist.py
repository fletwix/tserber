import asyncio
import aiohttp
import json

async def test_whitelist():
    url = "http://localhost:8000/whitelist"
    payload = {"url": "https://example.com/foo/bar"}
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, json=payload) as response:
                print(f"Status: {response.status}")
                text = await response.text()
                print(f"Response: {text}")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_whitelist())
