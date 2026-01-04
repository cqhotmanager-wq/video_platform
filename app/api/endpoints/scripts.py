from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlmodel import Session

from app.core.database import get_session, engine
from app.models.task import Script, TaskStatus
from app.models.schemas import ScriptCreate, ScriptRead
from app.services.llm_service import llm_service
from typing import List

router = APIRouter()

def process_script_background(script_id: UUID, text: str):
    """后台任务：生成剧本"""
    with Session(engine) as session:
        script = session.get(Script, script_id)
        if not script:
            return
            
        try:
            script.status = TaskStatus.PROCESSING
            session.add(script)
            session.commit()
            
            result = llm_service.generate_script(text)
            
            script.generated_content = result
            script.status = TaskStatus.COMPLETED
            session.add(script)
            session.commit()
            
        except Exception as e:
            session.rollback()
            script.status = TaskStatus.FAILED
            session.add(script)
            session.commit()
            print(f"Script generation failed: {e}")

@router.post("/generate", response_model=ScriptRead, summary="生成短视频脚本")
def generate_script(
    request: ScriptCreate,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session)
):
    """
    提交文本，生成剪映风格的分镜脚本。
    接受一句话或一篇文章。
    """
    script = Script(input_text=request.text)
    session.add(script)
    session.commit()
    session.refresh(script)
    
    background_tasks.add_task(process_script_background, script.id, request.text)
    
    return script

@router.get("/{script_id}", response_model=ScriptRead, summary="获取脚本详情")
def get_script(script_id: UUID, session: Session = Depends(get_session)):
    """查询脚本生成状态及结果"""
    script = session.get(Script, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="脚本不存在")
    return script
