from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from app.core.database import get_session, engine
from app.models.task import Task, TaskStatus, Clip, Video
from app.models.schemas import ClipExtractionRequest, ClipRead
from app.services.llm_service import llm_service
from typing import List

router = APIRouter()

def process_clips_background(video_id: UUID, clip_count: int, clip_duration: float):
    """后台任务：调用 LLM 分析并执行剪辑"""
    with Session(engine) as session:
        try:
            llm_service.process_clips_by_video(session, video_id, clip_count, clip_duration)
        except Exception as e:
            print(f"视频 {video_id} 剪辑提取失败: {e}")

@router.post("/extract", summary="触发剪辑提取")
def extract_clips(
    request: ClipExtractionRequest,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session)
):
    """
    请求 AI 提取视频高光片段。
    需要提供 video_id，分片数量 clip_count 和单片时长 clip_duration。
    系统会自动查找该视频最近一次完成的转录任务字幕进行分析。
    """
    # 验证视频是否存在
    video = session.get(Video, request.video_id)
    if not video:
        raise HTTPException(status_code=404, detail="视频不存在")
        
    # 查找是否有已完成的任务
    statement = select(Task).where(
        Task.video_id == request.video_id, 
        Task.status == TaskStatus.COMPLETED
    )
    task = session.exec(statement).first()
    
    if not task:
        raise HTTPException(status_code=400, detail="该视频尚未完成转录任务，无法提取剪辑")
        
    background_tasks.add_task(
        process_clips_background, 
        request.video_id, 
        request.clip_count, 
        request.clip_duration
    )
    
    return {"message": "剪辑提取任务已启动"}

@router.get("/{task_id}", response_model=List[ClipRead], summary="获取剪辑列表")
def get_clips(task_id: UUID, session: Session = Depends(get_session)):
    """获取指定任务的所有已生成剪辑"""
    task = session.get(Task, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task.clips

@router.get("/download/{clip_id}", summary="下载剪辑")
def download_clip(clip_id: UUID, session: Session = Depends(get_session)):
    """下载单个剪辑视频文件"""
    clip = session.get(Clip, clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="剪辑不存在")
        
    return FileResponse(clip.file_path, filename=f"{clip.title}.mp4")
