from pydantic import BaseModel
from datetime import datetime


class RoomCreate(BaseModel):
    """The format sent by the client to create a room."""
    name: str


class RoomResponse(BaseModel):
    """The thing the server sends back without internal details"""
    id: int
    name: str
    created_by: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class RoomListResponse(BaseModel):
    """List of rooms with total no. of rooms"""
    rooms: list[RoomResponse]
    total: int