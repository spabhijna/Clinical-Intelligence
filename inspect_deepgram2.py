from deepgram import AsyncDeepgramClient
client = AsyncDeepgramClient(api_key="123")
import inspect
print(inspect.signature(client.listen.v2.connect))
