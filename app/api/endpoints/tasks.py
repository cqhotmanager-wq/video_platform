from uuid import UUID
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlmodel import Session

from app.core.database import get_session
from app.models.task import Task, Video
from app.models.schemas import TaskRead, TaskDetail, TaskCreate
from app.services.workflow_service import process_video_background

router = APIRouter()

@router.post("/create", response_model=TaskRead, summary="创建转录任务")
def create_task(
    task_create: TaskCreate,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session)
):
    """
    提交视频处理任务。
    需要提供 video_id (通过 /videos/upload 接口获取) 和 language。
    """
    # 验证视频是否存在
    video = session.get(Video, task_create.video_id)
    if not video:
        raise HTTPException(status_code=404, detail="视频 ID 不存在")
        
    # 创建任务
    task = Task(
        video_id=video.id,
        language=task_create.language
    )
    session.add(task)
    session.commit()
    session.refresh(task)
    
    # 触发后台处理逻辑 (调用独立的服务函数)
    background_tasks.add_task(process_video_background, task.id)
    
    return task

@router.get("/{task_id}", response_model=TaskDetail, summary="获取任务详情")
def get_task(task_id: UUID, session: Session = Depends(get_session)):
    """查询任务状态及关联的字幕/剪辑信息"""
    task = session.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task

@router.get("/{task_id}/download/{format_type}", summary="下载文件")
def download_result(task_id: UUID, format_type: str, session: Session = Depends(get_session)):
    """
    下载指定格式的文件。
    format_type 支持: video, srt
    """
    task = session.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
        
    if format_type == "video":
        # 现在从关联的 Video 对象获取路径
        if not task.video:
             raise HTTPException(status_code=404, detail="关联视频丢失")
        path = Path(task.video.file_path)
        return FileResponse(path)
        
    if format_type == "srt":
        sub = next((s for s in task.subtitles if s.format == "srt"), None)
        if not sub:
            raise HTTPException(status_code=404, detail="字幕尚未生成")
        return FileResponse(sub.file_path)
        
    raise HTTPException(status_code=400, detail="不支持的文件格式")
