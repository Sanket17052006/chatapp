from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.database import get_db
from app.models.room import Room
from app.models.message import Message
from app.models.user import User
from app.schemas.room import RoomCreate, RoomResponse, RoomListResponse
from app.schemas.message import MessageHistoryResponse, MessageResponse
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.post("", response_model=RoomResponse, status_code=201)
async def create_room(
    room_data: RoomCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Room:
    """
    Create a new chat room.
    Requires authentication — current_user is injected by get_current_user.
    
    First check 
    - room name isn't taken
    then create room with current user as creator and save and return
    """
    result = await db.execute(
        select(Room).where(Room.name == room_data.name)
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Room name already exists",
        )

    new_room = Room(
        name=room_data.name,
        created_by=current_user.id,
    )
    db.add(new_room)
    await db.commit()
    await db.refresh(new_room)
    return new_room


@router.get("", response_model=RoomListResponse)
async def list_rooms(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomListResponse:
    """
    List all chat rooms.
    
    We do the following here :
    1. Get total count (for pagination info)
    2. Get all rooms
    """
    count_result = await db.execute(select(func.count()).select_from(Room))
    total = count_result.scalar() or 0
    rooms_result = await db.execute(
        select(Room).order_by(Room.created_at.desc())
    )
    rooms = list(rooms_result.scalars().all())

    return RoomListResponse(rooms=rooms, total=total)


@router.get("/{room_id}/messages", response_model=MessageHistoryResponse)
async def get_room_messages(
    room_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    limit: int = 50,   
    offset: int = 0,   
) -> MessageHistoryResponse:
    """
    Get message history for a room.
    
    limit and offset are query parameters for pagination.
    Example: GET /rooms/1/messages?limit=20&offset=40
    → skip first 40 messages, return next 20
    
    This is how the chat app loads "older messages" when the user scrolls up.
    
    The things we do are :
    1. Check if room exists
    2. Then count the total messages in room
    3. Return paginated messages oldest-first
    """
    room_result = await db.execute(
        select(Room).where(Room.id == room_id)
    )
    room = room_result.scalar_one_or_none()
    if not room:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )
    count_result = await db.execute(
        select(func.count())
        .select_from(Message)
        .where(Message.room_id == room_id)
    )
    total = count_result.scalar() or 0
    messages_result = await db.execute(
        select(Message)
        .where(Message.room_id == room_id)
        .order_by(Message.created_at.asc())
        .offset(offset)
        .limit(limit)
    )
    messages = list(messages_result.scalars().all())

    return MessageHistoryResponse(
        messages=messages,
        total=total,
        room_id=room_id,
    )