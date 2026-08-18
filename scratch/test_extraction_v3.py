import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import asyncio
import os
from src.core.config import settings
from src.llm.factory import LLMFactory
from src.engine.extraction import ExtractionEngine
from src.core.models import PatientMessage, ConversationState

import uuid

async def main():
    llm = LLMFactory.create(settings)
    engine = ExtractionEngine(llm)
    msg = PatientMessage(text="Yes that looks correct.", timestamp="2024-01-01T12:00:00Z", language="en")
    state = ConversationState(session_id=uuid.uuid4())
    
    try:
        res = await engine.extract(msg, state)
        print("Success:", res.model_dump_json(indent=2))
    except Exception as e:
        print("Error:", e)

if __name__ == "__main__":
    asyncio.run(main())
