"""WebSocket handler for real-time agent↔visitor chat"""
import json
from fastapi import WebSocket, WebSocketDisconnect

# In-memory connection store (use Redis pub/sub for multi-worker in production)
active_connections: dict[str, list[WebSocket]] = {}


async def websocket_handler(websocket: WebSocket, conversation_id: str, user_type: str):
    await websocket.accept()
    key = f"{conversation_id}:{user_type}"
    active_connections.setdefault(key, []).append(websocket)

    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)

            # Broadcast to the other side (visitor ↔ agent)
            target_type = "visitor" if user_type == "agent" else "agent"
            target_key = f"{conversation_id}:{target_type}"
            for conn in active_connections.get(target_key, []):
                await conn.send_text(json.dumps({
                    "sender_type": user_type,
                    "content": message.get("content", ""),
                    "conversation_id": conversation_id,
                }))
    except WebSocketDisconnect:
        pass
    finally:
        active_connections[key].remove(websocket)
        if not active_connections[key]:
            del active_connections[key]
