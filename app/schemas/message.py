from pydantic import BaseModel
from datetime import datetime


class MessageResponse(BaseModel):
    """
    This is what the server sends back when returning message history.
    Includes sender email so the UI can display whic user sent what.
    """
    id: int
    content: str
    room_id: int
    user_id: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class MessageHistoryResponse(BaseModel):
    """The Paginated message history for a room."""
    messages: list[MessageResponse]
    total: int
    room_id: int