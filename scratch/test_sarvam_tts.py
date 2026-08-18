import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import asyncio
from src.core.config import settings
from src.voice.providers.sarvam_tts import SarvamTTS
from src.voice.audio_models import SpeechRequest

import uuid

async def test_sarvam():
    tts = SarvamTTS()
    req = SpeechRequest(
        text="I'm sorry, I had a little trouble with that. Could you please repeat what you said?",
        language="kn-IN",
        session_id=uuid.uuid4()
    )
    
    try:
        count = 0
        async for chunk in tts.synthesize(req):
            count += 1
            if chunk.is_final:
                print(f"Final chunk received! Total chunks: {count}")
    except Exception as e:
        print(f"Sarvam TTS failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_sarvam())
