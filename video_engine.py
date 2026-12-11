import json
import os
import subprocess
import sys
import threading


class ProcessTracker:
    """线程安全的子进程跟踪器，用于取消任务时立即终止所有运行中的 FFmpeg 进程"""

    def __init__(self):
        self._lock = threading.Lock()
        self._procs = set()
        self._cancelled = False

    def register(self, proc):
        should_terminate = False
        with self._lock:
            if self._cancelled:
                should_terminate = True
            else:
                self._procs.add(proc)
        if should_terminate:
            self._safe_terminate(proc)
            return False
        return True

    def unregister(self, proc):
        with self._lock:
            self._procs.discard(proc)

    def terminate_all(self):
        with self._lock:
            self._cancelled = True
            procs = list(self._procs)
        for proc in procs:
            self._safe_terminate(proc)

    @staticmethod
    def _safe_terminate(proc):
        try:
            if proc.poll() is None:
                proc.terminate()
        except OSError:
            pass


class VideoEngine:
    """负责视频元数据获取和 FFmpeg 帧提取"""

    @staticmethod
    def get_bin_path(name):
        """获取二进制文件路径：兼容开发环境和打包环境"""
        if getattr(sys, 'frozen', False):
            # 打包后的路径 (macOS .app 内部资源目录)
            base_path = sys._MEIPASS
            return os.path.join(base_path, name)
        return name  # 开发环境直接用系统 PATH

    @staticmethod
    def _safe_float(value, default=0.0):
        try:
            if value is None or value == 'N/A':
                return default
            return float(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _safe_int(value, default=0):
        try:
            if value is None or value == 'N/A':
                return default
            return int(float(value))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def get_video_info(video_path):
        """使用 ffprobe 获取视频元数据"""
        if not os.path.isfile(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")

        ffprobe_path = VideoEngine.get_bin_path('ffprobe')
        cmd = [
            ffprobe_path, '-v', 'quiet', '-print_format', 'json',
            '-show_format', '-show_streams', video_path,
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True)
        except FileNotFoundError:
            raise RuntimeError(
                "FFprobe not found. Please install FFmpeg and ensure it is in your system PATH."
            )

        if result.returncode != 0 or not result.stdout.strip():
            raise RuntimeError(f"Failed to read video info: {os.path.basename(video_path)}")

        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise RuntimeError(f"Invalid metadata returned by ffprobe: {os.path.basename(video_path)}")

        streams = data.get('streams') or []
        format_info = data.get('format') or {}
        video_stream = next((s for s in streams if s.get('codec_type') == 'video'), None)
        audio_stream = next((s for s in streams if s.get('codec_type') == 'audio'), None)

        if not video_stream:
            raise RuntimeError(f"No video stream found: {os.path.basename(video_path)}")

        duration = VideoEngine._safe_float(format_info.get('duration'))
        if duration <= 0:
            duration = VideoEngine._safe_float(video_stream.get('duration'))
        if duration <= 0:
            raise RuntimeError(f"Unable to determine valid video duration: {os.path.basename(video_path)}")

        # 计算帧率
        fps_str = video_stream.get('avg_frame_rate') or video_stream.get('r_frame_rate') or '0/0'
        try:
            num, den = map(int, fps_str.split('/'))
            fps = num / den if den != 0 else 0
        except Exception:
            fps = 0

        bitrate_bps = VideoEngine._safe_int(format_info.get('bit_rate'))
        if bitrate_bps <= 0:
            bitrate_bps = VideoEngine._safe_int(video_stream.get('bit_rate'))

        size_bytes = os.path.getsize(video_path)

        return {
            'path': video_path,
            'duration': duration,
            'width': VideoEngine._safe_int(video_stream.get('width')),
            'height': VideoEngine._safe_int(video_stream.get('height')),
            'filename': os.path.basename(video_path),
            'size_bytes': size_bytes,
            'size_mb': size_bytes / (1024 * 1024),
            'codec': video_stream.get('codec_name') or 'unknown',
            'audio_codec': (audio_stream.get('codec_name') or 'unknown') if audio_stream else 'none',
            'fps': round(fps, 2),
            'bitrate_kbps': bitrate_bps / 1000,
        }

    @staticmethod
    def _run_ffmpeg(cmd, cancel_event=None, proc_tracker=None):
        if cancel_event is not None and cancel_event.is_set():
            return -1

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except FileNotFoundError:
            raise RuntimeError(
                "FFmpeg not found. Please install FFmpeg and ensure it is in your system PATH."
            )

        if proc_tracker is not None and not proc_tracker.register(proc):
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
            return -1

        try:
            return proc.wait()
        finally:
            if proc_tracker is not None:
                proc_tracker.unregister(proc)

    @staticmethod
    def extract_frame(video_path, timestamp, output_path, cancel_event=None, proc_tracker=None):
        """使用 FFmpeg 提取单帧为无损 PNG，优先启用 Apple Silicon 硬件加速；支持随时取消"""
        if cancel_event is not None and cancel_event.is_set():
            return False

        ffmpeg_path = VideoEngine.get_bin_path('ffmpeg')
        base_args = [
            '-ss', str(timestamp),
            '-i', video_path,
            '-frames:v', '1',
            '-compression_level', '1',
            output_path,
        ]

        hw_cmd = [ffmpeg_path, '-y', '-hwaccel', 'videotoolbox', *base_args]
        rc = VideoEngine._run_ffmpeg(hw_cmd, cancel_event, proc_tracker)
        if cancel_event is not None and cancel_event.is_set():
            return False

        if rc != 0 or not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
            sw_cmd = [ffmpeg_path, '-y', *base_args]
            rc = VideoEngine._run_ffmpeg(sw_cmd, cancel_event, proc_tracker)
            if cancel_event is not None and cancel_event.is_set():
                return False

        return rc == 0 and os.path.isfile(output_path) and os.path.getsize(output_path) > 0
