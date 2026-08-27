"""WebSocket protocol is mounted by app.main; kept as a transport boundary."""
from fastapi import WebSocket
async def close_invalid(websocket:WebSocket, code:int)->None: await websocket.close(code=code)

