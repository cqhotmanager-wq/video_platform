import shutil
import os
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlmodel import Session

from app.core.database import get_session
from app.core.config import settings
from app.models.task import Video
from app.models.schemas import VideoRead

router = APIRouter()

@router.post("/upload", response_model=VideoRead, summary="上传视频文件")
def upload_video(
    file: UploadFile = File(...),
    session: Session = Depends(get_session)
):
    """
    独立上传视频文件接口。
    上传后返回 video_id，用于后续创建任务。
    """
    # 生成安全的文件名
    file_id = os.urandom(8).hex()
    safe_filename = f"{file_id}_{file.filename}"
    file_path = settings.UPLOAD_DIR / safe_filename
    
    # 保存文件到磁盘
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败: {e}")
        
    # 获取文件大小
    file_size = os.path.getsize(file_path)
    
    # 创建数据库记录
    video = Video(
        filename=file.filename,
        stored_filename=safe_filename,
        file_path=str(file_path),
        file_size=file_size,
        content_type=file.content_type or "video/mp4"
    )
    
    session.add(video)
    session.commit()
    session.refresh(video)
    
    return video
