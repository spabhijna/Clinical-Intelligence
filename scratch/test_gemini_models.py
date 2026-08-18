import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import asyncio
from google import genai
from src.core.config import settings

async def main():
    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    for model in client.models.list():
        print(model.name)

if __name__ == "__main__":
    asyncio.run(main())
