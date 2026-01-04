from datetime import datetime
from typing import Optional, List
from uuid import UUID, uuid4
from sqlmodel import Field, SQLModel, Relationship
from sqlalchemy import Column, Text
from enum import Enum

class TaskStatus(str, Enum):
    PENDING = "pending"       # 等待中
    PROCESSING = "processing" # 处理中
    COMPLETED = "completed"   # 已完成
    FAILED = "failed"         # 失败

class Video(SQLModel, table=True):
    """视频表：存储上传的视频文件信息"""
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    filename: str = Field(index=True)     # 原始文件名
    stored_filename: str                  # 存储在服务器上的文件名
    file_path: str                        # 文件的绝对路径
    file_size: int = 0                    # 文件大小 (bytes)
    content_type: str = "video/mp4"       # MIME 类型
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    tasks: List["Task"] = Relationship(back_populates="video")

class Task(SQLModel, table=True):
    """任务表：存储视频处理任务的基本信息"""
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    
    # 关联 Video
    video_id: UUID = Field(foreign_key="video.id")
    video: Optional[Video] = Relationship(back_populates="tasks")
    
    language: str = Field(default="zh")     # 语言: zh, en, ja
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    error_message: Optional[str] = None     # 错误信息记录
    
    # 关联关系
    subtitles: List["Subtitle"] = Relationship(back_populates="task")
    clips: List["Clip"] = Relationship(back_populates="task")

class Subtitle(SQLModel, table=True):
    """字幕表：存储生成的字幕文件路径和内容"""
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    task_id: UUID = Field(foreign_key="task.id")
    format: str # srt, vtt, txt, json
    content: str = Field(sa_column=Column(Text)) # 大文本字段
    file_path: str
    
    task: Optional[Task] = Relationship(back_populates="subtitles")

class Clip(SQLModel, table=True):
    """剪辑表：存储自动提取的视频片段信息"""
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    task_id: UUID = Field(foreign_key="task.id")
    title: str              # 片段标题
    description: Optional[str] = None # 片段描述/理由
    start_time: float       # 开始时间(秒)
    end_time: float         # 结束时间(秒)
    importance: float = 0.0 # 重要性分数
    file_path: str          # 文件路径
    
    task: Optional[Task] = Relationship(back_populates="clips")

class Script(SQLModel, table=True):
    """剧本表：存储用户输入与 AI 生成的视频脚本"""
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    input_text: str = Field(sa_column=Column(Text))  # 用户输入的长文本
    generated_content: Optional[str] = Field(sa_column=Column(Text), default=None) # AI 生成的脚本
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow, sa_column_kwargs={"onupdate": datetime.utcnow})
