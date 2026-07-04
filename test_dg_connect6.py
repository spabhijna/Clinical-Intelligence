from deepgram import AsyncDeepgramClient
from src.core.config import settings
import inspect

client = AsyncDeepgramClient(api_key=settings.DEEPGRAM_API_KEY)
print(inspect.signature(client.listen.v1.connect))
