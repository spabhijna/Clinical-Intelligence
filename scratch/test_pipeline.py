import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import asyncio
import os
import uuid
import sys
from datetime import datetime, timezone
from src.core.config import settings
from src.llm.factory import LLMFactory
from src.engine.extraction import ExtractionEngine
from src.engine.reasoning import route_turn, ActionIntent
from src.core.models import PatientMessage, ConversationState

async def main():
    llm = LLMFactory.create(settings)
    engine = ExtractionEngine(llm)
    
    # Simulate a user speaking in Hinglish/Hindi
    text = "mera naam rahul hai aur mujhe bukhar hai"
    print(f"Testing extraction on: {text}")
    
    msg = PatientMessage(
        text=text, 
        timestamp=datetime.now(timezone.utc), 
        language="hi-IN",
        confidence=0.9
    )
    state = ConversationState(session_id=uuid.uuid4())
    
    try:
        res = await engine.extract(msg, state)
        print("Extraction Result:")
        print(res.model_dump_json(indent=2))
        
        state_reasoned, intent, field = route_turn(
            state=state,
            last_extraction_confidence=res.confidence,
            confidence_threshold=0.7,
            is_correction=res.is_correction,
            is_off_topic=res.is_off_topic,
            message=msg,
        )
        print(f"\nRoute Turn Output:")
        print(f"Intent: {intent}")
        print(f"Field: {field}")
        
    except Exception as e:
        print("Error during pipeline execution:", e)
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
