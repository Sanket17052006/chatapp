from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict, List

router = APIRouter()


class ConnectionManager:
    """
    Manages all active WebSocket connections, grouped by room.
    
    """
    
    def __init__(self) -> None:
        # keys are strings (room IDs), values are lists of WebSocket objects
        self.active_connections: Dict[str, List[WebSocket]] = {}
    
    async def connect(self, room_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.setdefault(room_id, []).append(websocket)
        
        print(f"Client connected to room '{room_id}'. "
              f"Total in room: {len(self.active_connections[room_id])}")
    
    def disconnect(self, room_id: str, websocket: WebSocket) -> None:
        """
        Remove this client's connection when they disconnect.
        This is NOT async because we're just modifying a list — no I/O.
        """
        if room_id in self.active_connections:
            self.active_connections[room_id].remove(websocket)
            print(f"Client left room '{room_id}'. "
                  f"Remaining: {len(self.active_connections[room_id])}")
    
    async def broadcast(self, room_id: str, message: str) -> None:
        """
        Send a message to every connected client in this room.
        """
        connections = self.active_connections.get(room_id, [])
        for connection in connections:
            await connection.send_text(message)

manager = ConnectionManager()


@router.websocket("/ws/{room_id}")
async def websocket_endpoint(websocket: WebSocket, room_id: str) -> None:
    await manager.connect(room_id, websocket)
    
    try:
        while True:
            data = await websocket.receive_text()
            await manager.broadcast(room_id, f"[{room_id}] {data}")
    
    except WebSocketDisconnect:
        manager.disconnect(room_id, websocket)