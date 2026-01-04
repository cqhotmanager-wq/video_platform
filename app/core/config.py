import os
from pathlib import Path
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "DeepSeek 视频 AI 处理平台"
    API_V1_STR: str = "/api/v1"
    
    # 数据库配置
    # 默认为本地 PostgreSQL 实例。如果需要，用户应修改此连接字符串。
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql+psycopg2://root:123456@localhost:5432/video_ai_db"
    )

    # DeepSeek / LangChain 配置
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "sk-13a955741d9e4dfbbc3c63913fbae6dd")
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    
    # 路径配置
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    OUTPUT_DIR: Path = BASE_DIR / "outputs"
    
    # 外部依赖
    FFMPEG_PATH: str = os.getenv("FFMPEG_PATH", "ffmpeg") # 期望在系统 PATH 中，或在此指定绝对路径

    class Config:
        env_file = ".env"

settings = Settings()

# 确保必要的目录存在
settings.UPLOAD_DIR.mkdir(exist_ok=True)
settings.OUTPUT_DIR.mkdir(exist_ok=True)
