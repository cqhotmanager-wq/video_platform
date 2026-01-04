from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.core.config import settings
from app.core.database import init_db
from app.api.endpoints import tasks, clips, videos, scripts

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_db()
    yield
    # Shutdown

app = FastAPI(
    title=settings.PROJECT_NAME,
    lifespan=lifespan,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

app.include_router(videos.router, prefix=f"{settings.API_V1_STR}/videos", tags=["视频管理"])
app.include_router(tasks.router, prefix=f"{settings.API_V1_STR}/tasks", tags=["任务管理"])
app.include_router(clips.router, prefix=f"{settings.API_V1_STR}/clips", tags=["剪辑提取"])
app.include_router(scripts.router, prefix=f"{settings.API_V1_STR}/scripts", tags=["剧本生成"])

@app.get("/")
def root():
    return {"message": "Welcome to DeepSeek Video AI Platform"}
