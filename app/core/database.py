from sqlmodel import SQLModel, create_engine, Session
from app.core.config import settings

# 创建数据库引擎
# check_same_thread=False 仅在 SQLite 中需要，Postgres 不需要，但保留作为良好实践
engine = create_engine(settings.DATABASE_URL, echo=False)

def get_session():
    """获取数据库会话依赖"""
    with Session(engine) as session:
        yield session

def init_db():
    """初始化数据库表结构"""
    SQLModel.metadata.create_all(engine)
