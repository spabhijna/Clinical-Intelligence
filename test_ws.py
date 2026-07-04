import asyncio
import websockets

async def test_ws():
    try:
        async with websockets.connect("ws://localhost:8000/api/v1/voice/ws?language=hi") as ws:
            print("Connected")
            # Send an audio chunk
            await ws.send(b"\x00" * 8192)
            print("Sent audio")
            
            # Keep alive to see if it disconnects
            while True:
                msg = await ws.recv()
                print("Received:", msg)
    except Exception as e:
        print("Error:", type(e), e)

asyncio.run(test_ws())
