from uuid import UUID
from pathlib import Path
from sqlmodel import Session
from app.core.config import settings
from app.models.task import Task, TaskStatus, Subtitle
from app.services.asr_service import asr_service
from app.core.database import engine

import logging

logger = logging.getLogger(__name__)

def process_video_background(task_id: UUID):
    """
    后台任务：执行视频转录和字幕生成
    注意：此函数在一个新的线程/进程中运行，必须创建自己的 DB 会话。
    """
    logger.info(f"🚀 [Task {task_id}] 开始执行后台处理任务...")
    
    with Session(engine) as session:
        task = session.get(Task, task_id)
        if not task:
            logger.error(f"❌ [Task {task_id}] 任务未找到")
            return
            
        try:
            # 1. 更新状态为处理中
            logger.info(f"🔄 [Task {task_id}] 更新状态: PROCESSING")
            task.status = TaskStatus.PROCESSING
            session.add(task)
            session.commit()
            
            # 2. 获取视频路径
            if not task.video:
                raise Exception("关联的视频文件信息丢失")
                
            video_path = Path(task.video.file_path)
            if not video_path.exists():
                raise Exception(f"视频文件不存在: {video_path}")
            
            logger.info(f"📂 [Task {task_id}] 处理视频文件: {video_path}")

            # 3. 提取音频
            task_output_dir = settings.OUTPUT_DIR / str(task_id)
            task_output_dir.mkdir(parents=True, exist_ok=True)
            
            audio_path = task_output_dir / "extracted_audio.wav"
            logger.info(f"🎵 [Task {task_id}] 步骤 1/5: 提取音频...")
            extracted_audio = asr_service.extract_audio(str(video_path), str(audio_path))
            
            if not extracted_audio:
                raise Exception("音频提取失败")
            logger.info(f"✅ [Task {task_id}] 音频提取完成: {audio_path}")
                
            # 4. 语音转写
            logger.info(f"🗣️ [Task {task_id}] 步骤 2/5: 执行 FunASR 语音转写 (可能需要几分钟)...")
            result = asr_service.transcribe(extracted_audio)
            if not result or len(result) == 0:
                raise Exception("转写结果为空")
            logger.info(f"✅ [Task {task_id}] 语音转写完成，获取到 {len(result)} 条记录")
                
            item = result[0]
            text = item.get('text', '')
            timestamp = item.get('timestamp', [])
            current_text_len = len(text)
            logger.info(f"📊 [Task {task_id}] 转录统计: 文本长度 {current_text_len} 字符, 时间戳数量 {len(timestamp)}")
            
            # 5. 对齐与分块
            logger.info(f"⚖️ [Task {task_id}] 步骤 3/5: 执行时间戳对齐...")
            aligned = asr_service.align_timestamps(text, timestamp)
            blocks = asr_service.generate_blocks(aligned)
            logger.info(f"✅ [Task {task_id}] 生成了 {len(blocks)} 个字幕块")
            
            # 6. 导出文件 (SRT)
            logger.info(f"💾 [Task {task_id}] 步骤 4/5: 导出 SRT 字幕...")
            srt_path = task_output_dir / f"{task.video.filename}.srt"
            asr_service.export_srt(blocks, str(srt_path))
            logger.info(f"✅ [Task {task_id}] SRT 文件已保存: {srt_path}")
            
            # 7. 保存 Subtitle 记录到数据库
            logger.info(f"📝 [Task {task_id}] 步骤 5/5: 保存数据库记录...")
            sub = Subtitle(
                task_id=task_id,
                format="srt",
                content=str(blocks),
                file_path=str(srt_path)
            )
            session.add(sub)
            
            # 8. 更新任务完成
            task.status = TaskStatus.COMPLETED
            session.add(task)
            session.commit()
            
            logger.info(f"✨ [Task {task_id}] 任务全部完成! Status -> COMPLETED")
            
        except Exception as e:
            # 错误处理
            session.rollback()
            logger.error(f"❌ [Task {task_id}] 任务执行失败: {e}", exc_info=True)
            
            # 重新获取任务对象以更新状态
            task = session.get(Task, task_id)
            if task:
                task.status = TaskStatus.FAILED
                task.error_message = str(e)
                session.add(task)
                session.commit()
