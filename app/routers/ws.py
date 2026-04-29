import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.message import Message
from app.models.room import Room
from app.models.user import User
from app.core.security import decode_access_token
from app.core.redis import redis_client
from typing import Dict, List

router = APIRouter()


class ConnectionManager:
    """
    It manages for only one server or this server and redis handles the
    communication between different processes.
    """
    def __init__(self) -> None:
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, room_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.setdefault(room_id, []).append(websocket)

    def disconnect(self, room_id: str, websocket: WebSocket) -> None:
        if room_id in self.active_connections:
            self.active_connections[room_id].remove(websocket)

    async def broadcast_local(self, room_id: str, message: str) -> None:
        """
        Send to all clients connected to THIS process only.
        Called by the Redis subscriber when a message arrives.
        Named 'local' to make clear it only affects this process.
        """
        for connection in self.active_connections.get(room_id, []):
            await connection.send_text(message)


manager = ConnectionManager()


def get_channel_name(room_id: int | str) -> str:
    """
    Redis channel name for a room.
    All processes subscribe to the same channel name
    so they all receive the same messages.
    
    room_id=1 → "chat:room:1"
    
    Prefixing with "chat:room:" is a Redis naming convention —
    it namespaces your keys so they don't clash with other
    things you might store in Redis later.
    """
    return f"chat:room:{room_id}"


async def save_message(room_id: int, user_id: int, content: str) -> None:
    async with AsyncSessionLocal() as db:
        message = Message(
            room_id=room_id,
            user_id=user_id,
            content=content,
        )
        db.add(message)
        await db.commit()


async def publish_message(room_id: int, email: str, content: str) -> None:
    """
    Publish a message to Redis channel.
    
    We serialize the message as JSON because Redis only stores strings.
    json.dumps() converts a Python dict to a JSON string:
    {"email": "user@test.com", "content": "Hello", "room_id": 1}
    → '{"email": "user@test.com", "content": "Hello", "room_id": 1}'
    
    redis_client.publish(channel, message):
    - channel: which channel to publish to ("chat:room:1")
    - message: the string to send
    
    Every process subscribed to "chat:room:1" instantly receives this.
    """
    payload = json.dumps({
        "email": email,
        "content": content,
        "room_id": room_id,
    })
    await redis_client.publish(get_channel_name(room_id), payload)


async def redis_subscriber(room_id: int) -> None:
    """
    Background task that listens to Redis for new messages.
    
    This runs as a separate asyncio task alongside the WebSocket
    receive loop. While the main loop waits for THIS client to
    send a message, this task waits for Redis to deliver ANY
    message published to this room's channel.
    
    Flow:
    1. Create a pubsub object (subscriber connection)
    2. Subscribe to the room's channel
    3. Loop forever reading messages
    4. When a message arrives, broadcast to all LOCAL WebSocket clients
    5. When the WebSocket disconnects, this task is cancelled
    
    Why a separate task?
    You can't do two awaits at the same time in sequence:
        data = await websocket.receive_text()  # waiting for client input
        msg = await pubsub.get_message()       # waiting for Redis
    These would block each other. asyncio.create_task() runs them
    truly concurrently — both waiting at the same time.
    """
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(get_channel_name(room_id))

    try:
        async for message in pubsub.listen():
            # pubsub.listen() yields different message types.
            # "subscribe" is the confirmation message when you first subscribe.
            # "message" is an actual published message — that's what we want.
            if message["type"] != "message":
                continue

            # Deserialize JSON back to Python dict
            # json.loads() is the reverse of json.dumps()
            data = json.loads(message["data"])

            # Format and broadcast to all clients in this process
            formatted = f"{data['email']}: {data['content']}"
            await manager.broadcast_local(str(room_id), formatted)

    except asyncio.CancelledError:
        # This is raised when we cancel the task on disconnect — expected
        await pubsub.unsubscribe(get_channel_name(room_id))
        await pubsub.close()


@router.websocket("/ws/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    room_id: int,
    token: str = Query(...),
) -> None:
    """
    Updated WebSocket handler with Redis Pub/Sub.
    
    Two things now run concurrently for each connected client:
    1. receive loop    — waits for THIS client to send a message
    2. redis_subscriber — waits for ANY message published to this room
    
    When THIS client sends:
        receive loop catches it → save to DB → publish to Redis
        Redis delivers to subscriber → subscriber broadcasts locally
    
    When ANOTHER client (even on another server) sends:
        Their server publishes to Redis
        Our redis_subscriber receives it → broadcasts to our local clients
    """
    # Verify token
    email = decode_access_token(token)
    if email is None:
        await websocket.close(code=4001)
        return

    # Verify user and room exist
    async with AsyncSessionLocal() as db:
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

    # Start the Redis subscriber as a background task.
    # asyncio.create_task() schedules it to run concurrently —
    # it starts immediately but doesn't block the code below.
    subscriber_task = asyncio.create_task(
        redis_subscriber(room_id)
    )

    try:
        while True:
            data = await websocket.receive_text()
            await save_message(
                room_id=room_id,
                user_id=user_id,
                content=data,
            )
            await publish_message(
                room_id=room_id,
                email=user_email,
                content=data,
            )

    except WebSocketDisconnect:
        manager.disconnect(str(room_id), websocket)
        subscriber_task.cancel()
        try:
            await subscriber_task
        except asyncio.CancelledError:
            pass