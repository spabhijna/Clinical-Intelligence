import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import asyncio
import uuid
from src.core.config import settings
from src.llm.factory import LLMFactory
from src.engine.generation import GenerationEngine
from src.core.models import ConversationState
from src.engine.reasoning import ActionIntent

async def main():
    llm = LLMFactory.create(settings)
    engine = GenerationEngine(llm)
    
    state = ConversationState(session_id=uuid.uuid4())
    intent = ActionIntent.ASK_MISSING_FIELD
    field = "patient_info.name"
    language = "kn-IN"
    
    try:
        res = await engine.generate(state, intent, field, language)
        print("Generated response:")
        print(res)
    except Exception as e:
        print("Generation error:", e)
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
