import asyncio
import websockets


async def main():
    uri = "ws://127.0.0.1:8000/api/v1/voice/ws"

    async with websockets.connect(uri) as ws:
        print("Connected")

        # 100 ms of silence at 16 kHz PCM16 mono
        await ws.send(b"\x00" * 3200)

        print("Sent audio")

        await asyncio.sleep(5)


asyncio.run(main())
