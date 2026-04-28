from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.message import Message
from app.models.room import Room
from app.core.security import decode_access_token
from typing import Dict, List

router = APIRouter()


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, room_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.setdefault(room_id, []).append(websocket)

    def disconnect(self, room_id: str, websocket: WebSocket) -> None:
        if room_id in self.active_connections:
            self.active_connections[room_id].remove(websocket)

    async def broadcast(self, room_id: str, message: str) -> None:
        for connection in self.active_connections.get(room_id, []):
            await connection.send_text(message)


manager = ConnectionManager()


async def save_message(room_id: int, user_id: int, content: str) -> None:
    """
    Save a chat message to the database.
    
    We create a NEW database session here instead of reusing one
    because WebSocket connections live outside the normal
    request/response cycle. We can't use Depends(get_db) in a
    WebSocket handler the same way. So we open a session manually
    using AsyncSessionLocal() directly.
    
    async with AsyncSessionLocal() as db:
    → opens a session
    → yields it as 'db'
    → automatically closes it when the block exits
    """
    async with AsyncSessionLocal() as db:
        message = Message(
            room_id=room_id,
            user_id=user_id,
            content=content,
        )
        db.add(message)
        await db.commit()


@router.websocket("/ws/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    room_id: int,
    token: str = Query(...),
) -> None:
    """
    Updated WebSocket handler that:
    1. Verifies JWT token
    2. Verifies the room exists in the database
    3. Accepts connection
    4. On each message: saves to DB + broadcasts to room
    """
    email = decode_access_token(token)
    if email is None:
        await websocket.close(code=4001)
        return

    async with AsyncSessionLocal() as db:
        from app.models.user import User
        user_result = await db.execute(
            select(User).where(User.email == email)
        )
        user = user_result.scalar_one_or_none()
        if not user:
            await websocket.close(code=4001)
            return

        room_result = await db.execute(
            select(Room).where(Room.id == room_id)
        )
        room = room_result.scalar_one_or_none()
        if not room:
            await websocket.close(code=4004)
            return

    user_id = user.id
    user_email = user.email

    await manager.connect(str(room_id), websocket)
    try:
        while True:
            data = await websocket.receive_text()
            await save_message(
                room_id=room_id,
                user_id=user_id,
                content=data,
            )
            await manager.broadcast(
                str(room_id),
                f"{user_email}: {data}"
            )

    except WebSocketDisconnect:
        manager.disconnect(str(room_id), websocket)