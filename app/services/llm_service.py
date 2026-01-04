import json
import re
import subprocess
from pathlib import Path
from typing import List, Dict, Any
from uuid import UUID

import pysrt
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate
from sqlmodel import Session, select, desc

from app.core.config import settings
from app.models.task import Task, Subtitle, Clip, TaskStatus
import logging

logger = logging.getLogger(__name__)

class LLMService:
    """LLM 服务：处理与 DeepSeek 的交互和视频剪辑逻辑"""
    def __init__(self):
        self.llm = None
        
    def _get_llm(self):
        """获取 LangChain LLM 实例"""
        if not self.llm:
            self.llm = ChatOpenAI(
                model="deepseek-chat",
                base_url=settings.DEEPSEEK_BASE_URL,
                api_key=settings.DEEPSEEK_API_KEY,
                temperature=0.3
            )
        return self.llm

    def process_clips_by_video(self, session: Session, video_id: UUID, clip_count: int = 5, clip_duration: float = 15.0):
        """
        根据 Video ID 提取剪辑：
        1. 找到该 Video 最近完成的 Task
        2. 获取字幕
        3. LLM 分析提取 Top N 时间点
        4. 按固定时长剪裁
        """
        # 1. 查找最近的完成任务
        statement = select(Task).where(
            Task.video_id == video_id, 
            Task.status == TaskStatus.COMPLETED
        ).order_by(desc(Task.updated_at))
        
        task = session.exec(statement).first()
        if not task:
            raise ValueError("未找到该视频的已完成处理任务，请先提交转录任务。")
            
        task_id = task.id
        
        # 查找 SRT 字幕
        sub_statement = select(Subtitle).where(Subtitle.task_id == task_id, Subtitle.format == "srt")
        srt_record = session.exec(sub_statement).first()
        
        if not srt_record:
            raise ValueError("未找到任务的 SRT 字幕。")
            
        srt_path = Path(srt_record.file_path)
        video_path = Path(task.video.file_path)
        logger.info(f"📄 [LLM] 读取 SRT 文件: {srt_path}")
        
        # 2. 解析 SRT
        segments = self._parse_srt(srt_path)
        if not segments:
            raise ValueError("字幕内容为空")
        logger.info(f"✅ [LLM] SRT 解析完成，共 {len(segments)} 条字幕")
            
        # 3. LLM 分析 (传入时长限制供参考)
        logger.info(f"🧠 [LLM] 调用 DeepSeek 进行内容分析 (Top {clip_count})...")
        key_moments = self._analyze_with_deepseek(segments, clip_count, clip_duration)
        logger.info(f"✅ [LLM] 分析完成，获取到 {len(key_moments)} 个高光时刻: {[k.get('title') for k in key_moments]}")
        
        # 4. 剪辑并保存
        output_dir = settings.OUTPUT_DIR / str(task_id) / "clips"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        created_clips = []
        logger.info(f"✂️ [LLM] 开始执行 FFmpeg 剪辑 (output to {output_dir})...")
        
        for i, moment in enumerate(key_moments):
            try:
                # 获取建议的开始时间
                start_time = moment.get("start_time", 0.0)
                
                # 强制固定时长
                end_time = start_time + clip_duration
                
                title = moment.get("title", f"Clip_{i}")
                reason = moment.get("reason", "")
                
                # 执行剪辑
                clean_title = re.sub(r'[<>:"/\\|?*]', '_', title)
                filename = f"clip_{i}_{clean_title}.mp4"
                output_path = output_dir / filename
                
                logger.debug(f"   - 剪辑 {i+1}/{len(key_moments)}: {filename} ({start_time}s - {end_time}s)")
                self._ffmpeg_extract(video_path, output_path, start_time, end_time)
                
                # 保存数据库记录
                db_clip = Clip(
                    task_id=task_id,
                    title=title,
                    description=reason,
                    start_time=start_time,
                    end_time=end_time,
                    importance=moment.get("importance", 0.5),
                    file_path=str(output_path)
                )
                session.add(db_clip)
                created_clips.append(db_clip)
                
            except Exception as e:
                logger.error(f"处理短片 {i} 失败: {e}")
                
        session.commit()
        logger.info(f"✨ [LLM] 剪辑提取全部完成！")
        return created_clips

    def _parse_srt(self, srt_path: Path):
        """解析 SRT 文件为结构化数据"""
        try:
            subs = pysrt.open(str(srt_path))
            segments = []
            for i, sub in enumerate(subs):
                segments.append({
                    "id": i,
                    "start": sub.start.ordinal / 1000.0,
                    "end": sub.end.ordinal / 1000.0,
                    "text": sub.text.replace("\n", " ").strip()
                })
            return segments
        except Exception as e:
            logger.error(f"解析 SRT 失败: {e}")
            return []

    def _analyze_with_deepseek(self, segments, clip_count: int, clip_duration: float):
        """
        分析字幕，返回 {clip_count} 个推荐的精彩片段开始时间。
        """
        
        # 策略：提供带时间戳的字幕片段
        # 为了节省 Token，每条只保留时间戳和文本
        segments_text = "\n".join([f"[{s['start']:.1f}s] {s['text']}" for s in segments[:200]]) # 稍微增加上下文量
        if len(segments) > 200:
            segments_text += "\n...(后续内容省略)"
        
        system_msg = "你是一个专业的视频剪辑师。你的任务是根据字幕选出最适合做短视频的高光时刻。"
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_msg),
            ("human", f"""
            视频字幕内容如下：
            {segments_text}
            
            请从上述内容中选出 {clip_count} 个最精彩、最吸引人的时间点作为短视频的开始。
            每个短视频将固定截取 {clip_duration} 秒。
            
            要求：
            1. start_time 必须是字幕中出现过的具体时间点(秒)。
            2. 确保选取的片段在接下来的 {clip_duration} 秒内有完整或有趣的内容。
            3. title 要起得有吸引力。
            
            请返回 JSON 对象：
            {{{{
                "key_moments": [
                    {{{{ "start_time": float, "title": "str", "reason": "str", "importance": float }}}}
                ]
            }}}}
            """)
        ])
        
        try:
            llm = self._get_llm()
            chain = prompt | llm
            response = chain.invoke({})
            content = response.content
            
            # JSON 解析
            match = re.search(r'\{.*\}', content, re.DOTALL)
            if match:
                json_str = match.group(0)
                data = json.loads(json_str)
                return data.get("key_moments", [])
            else:
                return []
        except Exception as e:
            logger.error(f"LLM 分析失败: {e}")
            print(f"LLM Error: {e}")
            return []

    def _ffmpeg_extract(self, video_path, output_path, start, end):
        """调用 FFmpeg 裁剪视频"""
        # 使用 -t 指定时长
        duration = end - start
        cmd = [
            settings.FFMPEG_PATH, '-y',
            '-ss', str(start),
            '-i', str(video_path),
            '-t', str(duration),
            '-c:v', 'libx264', '-c:a', 'aac',
            str(output_path)
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def generate_script(self, input_text: str) -> str:
        """
        基于输入文本生成剪映风格的脚本文案。
        """
        system_msg = "你是一个专业的短视频编剧，擅长将文字转化为画面感极强的分镜脚本。"
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_msg),
            ("human", f"""
            请根据以下内容，创作一个适合制作短视频的分镜脚本（类似剪映的脚本结构）。
            
            输入内容：
            {input_text}
            
            请输出 Markdown 格式的表格，包含以下几列：
            1. **序号** (Scene Number)
            2. **画面描述** (Visual Description): 详细描述画面内容、运镜方式、场景布置。
            3. **口播文案** (Audio/Narration): 对应画面的旁白或台词，语言要口语化、有感染力。
            4. **时长预估** (Duration): 该镜头的大致时长（秒）。
            
            最后，请在表格下方给出一个**整体拍摄建议**，包括背景音乐风格、整体色调建议等。
            
            请直接输出内容，不要包含 Markdown 代码块标记（如 ```markdown）。
            """)
        ])
        
        try:
            llm = self._get_llm()
            chain = prompt | llm
            response = chain.invoke({})
            return response.content
        except Exception as e:
            logger.error(f"脚本生成失败: {e}")
            raise e

llm_service = LLMService()
