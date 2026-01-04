import os
import subprocess
import tempfile
import json
import logging
import soundfile as sf
from funasr import AutoModel
from pydub import AudioSegment
from pathlib import Path
from scipy import signal
from app.core.config import settings

logger = logging.getLogger(__name__)

class ASRService:
    """ASR 服务：处理语音识别和时间对齐"""
    
    def __init__(self):
        self.model = None
        self.device = "cpu" # 默认使用 CPU 以保证稳定性
        
    def load_model(self):
        """延迟加载 FunASR 模型"""
        if not self.model:
            logger.info("正在加载 FunASR 模型...")
            # 设置环境变量，避免 Windows 上 soundfile 依赖问题
            os.environ['USE_SOUNDFILE'] = '1'
            try:
                self.model = AutoModel(
                    model="paraformer-zh",
                    vad_model="fsmn-vad",   # 语音活动检测
                    punc_model="ct-punc",   # 标点恢复
                    device=self.device
                )
                logger.info("FunASR 模型加载成功。")
            except Exception as e:
                logger.error(f"FunASR 模型加载失败: {e}")
                raise

    def extract_audio(self, video_path: str, audio_output_path: str, sample_rate: int = 16000) -> str:
        """从视频中提取音频 (优先尝试 FFmpeg，失败时回退到 Pydub)"""
        logger.info(f"正在从 {video_path} 提取音频到 {audio_output_path}")
        
        # 方法 1: 使用 FFmpeg 命令行 (对各种格式支持更强)
        try:
            cmd = [
                settings.FFMPEG_PATH,
                '-i', video_path,
                '-vn',                   # 不处理视频流
                '-acodec', 'pcm_s16le',  # 编码: PCM 16位 Little Endian
                '-ar', str(sample_rate), # 采样率
                '-ac', '1',              # 单声道
                '-y',                    # 覆盖输出
                audio_output_path
            ]
            
            # 使用 shell=False 更安全，但需要可执行文件的完整路径
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                logger.info(f"FFmpeg 提取成功: {audio_output_path}")
                return audio_output_path
            else:
                logger.error(f"FFmpeg 失败: {result.stderr}")
        except Exception as e:
            logger.error(f"FFmpeg 执行出错: {e}")

        # 方法 2: 使用 Pydub (备选方案)
        try:
            video = AudioSegment.from_file(video_path)
            audio = video.set_frame_rate(sample_rate).set_channels(1)
            audio.export(audio_output_path, format="wav")
            logger.info(f"Pydub 提取成功: {audio_output_path}")
            return audio_output_path
        except Exception as e:
            logger.error(f"Pydub 提取失败: {e}")
            
        return None

    def transcribe(self, audio_path: str):
        """执行语音转写"""
        if not self.model:
            self.load_model()
            
        logger.info(f"正在转写音频: {audio_path}")
        try:
            # 读取并并在必要时重采样
            audio_data, sample_rate = sf.read(audio_path)
            if sample_rate != 16000:
                num_samples = int(len(audio_data) * 16000 / sample_rate)
                audio_data = signal.resample(audio_data, num_samples)
            
            result = self.model.generate(
                input=audio_data,
                batch_size_s=300,
                hotword='魔搭',
                cache=None
            )
            return result
        except Exception as e:
            logger.error(f"转写失败: {e}")
            return None

    def align_timestamps(self, text, timestamps):
        """将文本与时间戳对齐 (基于原脚本的简化逻辑)"""
        if not text or not timestamps:
            return []
            
        aligned = []
        
        # 简单启发式算法：如果没有完美的字符级对应，则按比例分配时间
        total_chars = len(text)
        total_ts = len(timestamps)
        
        if total_ts == 0: return []
        
        # 计算每个时间戳对应的平均字符数
        chars_per_ts = max(1, total_chars // total_ts)
        
        for i, char in enumerate(text):
            ts_idx = min(i // chars_per_ts, total_ts - 1)
            ts = timestamps[ts_idx]
            
            # 插值计算字符的具体时间
            pos_in_ts = (i % chars_per_ts) / chars_per_ts
            dur = ts[1] - ts[0]
            start = ts[0] + (dur * pos_in_ts)
            end = start + (dur / chars_per_ts)
            
            aligned.append({
                'char': char,
                'start_ms': int(start),
                'end_ms': int(end)
            })
            
        return aligned

    def generate_blocks(self, aligned_data, max_chars=20):
        """生成字幕块"""
        blocks = []
        current_text = ""
        start_ms = 0
        if aligned_data:
            start_ms = aligned_data[0]['start_ms']
            
        for i, item in enumerate(aligned_data):
            char = item['char']
            current_text += char
            
            # 分块条件：字数过长或遇到句末标点
            if len(current_text) > max_chars or char in '。！？':
                blocks.append({
                    'text': current_text,
                    'start_ms': start_ms,
                    'end_ms': item['end_ms']
                })
                current_text = ""
                if i + 1 < len(aligned_data):
                    start_ms = aligned_data[i+1]['start_ms']
                    
        # 处理最后一块
        if current_text:
            blocks.append({
                'text': current_text,
                'start_ms': start_ms,
                'end_ms': aligned_data[-1]['end_ms']
            })
            
        return blocks

    def export_srt(self, blocks, output_path):
        """导出 SRT 格式文件"""
        def ms_to_srt(ms):
            s = ms // 1000
            m = s // 60
            h = m // 60
            ms = ms % 1000
            s = s % 60
            m = m % 60
            return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
            
        with open(output_path, 'w', encoding='utf-8') as f:
            for i, block in enumerate(blocks, 1):
                f.write(f"{i}\n")
                f.write(f"{ms_to_srt(block['start_ms'])} --> {ms_to_srt(block['end_ms'])}\n")
                f.write(f"{block['text']}\n\n")
        return output_path

asr_service = ASRService()
