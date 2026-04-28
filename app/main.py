from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.routers import ws
from app.routers import auth, rooms
from app.config import settings
from app.database import engine, Base

from app.models import user, room, message


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    debug=settings.debug,
    lifespan=lifespan,
)

app.include_router(ws.router)
app.include_router(auth.router)
app.include_router(rooms.router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name}