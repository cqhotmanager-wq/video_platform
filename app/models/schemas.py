from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel
from .task import TaskStatus

# Video Schemas
class VideoRead(BaseModel):
    id: UUID
    filename: str
    created_at: datetime
    file_size: int

# Shared properties
class TaskBase(BaseModel):
    pass

class TaskCreate(TaskBase):
    video_id: UUID
    language: str = "zh"

class TaskRead(TaskBase):
    id: UUID
    video_id: UUID
    language: str
    status: TaskStatus
    created_at: datetime
    error_message: Optional[str] = None

class SubtitleRead(BaseModel):
    id: UUID
    format: str
    file_path: str

class ClipBase(BaseModel):
    title: str
    start_time: float
    end_time: float
    importance: float

class ClipRead(ClipBase):
    id: UUID
    file_path: str
    description: Optional[str] = None

class TaskDetail(TaskRead):
    video: VideoRead
    subtitles: List[SubtitleRead] = []
    clips: List[ClipRead] = []

class ClipExtractionRequest(BaseModel):
    video_id: UUID
    clip_count: int = 5         # 分片个数
    clip_duration: float = 15.0 # 单分片时长(秒)

class ScriptCreate(BaseModel):
    text: str

class ScriptRead(BaseModel):
    id: UUID
    input_text: str
    generated_content: Optional[str]
    status: TaskStatus
    created_at: datetime
