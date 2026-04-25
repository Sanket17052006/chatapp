from fastapi import FastAPI
from app.routers import ws
from app.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    debug=settings.debug,
)
app.include_router(ws.router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """
    For testing
    """
    return {"status": "ok", "app": settings.app_name}
  
# Additional
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)