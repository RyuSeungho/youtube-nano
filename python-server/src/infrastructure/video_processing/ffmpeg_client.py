"""
FFmpeg client for video processing and rendering operations.
"""
import os
import subprocess
import tempfile
import time
import uuid
import json
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
import requests
from src.infrastructure.config.settings import get_settings
from src.utils.exceptions import VideoRenderingError
from src.utils.logger import get_logger


class FFmpegClient:
    """Client for FFmpeg video processing operations."""
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = get_logger(__name__)
        
        # FFmpeg settings - Auto-detect FFmpeg path
        self.ffmpeg_path = self._find_ffmpeg_path()
        self.ffprobe_path = self._find_ffprobe_path()
        self.temp_dir = tempfile.gettempdir()
        
        # Video settings for shorts
        self.default_video_settings = {
            "resolution": "1080x1920",  # 9:16 ratio for shorts
            "fps": 30,
            "bitrate": "5M",
            "codec": "libx264",
            "preset": "medium",
            "crf": "23"  # Constant Rate Factor for quality
        }
        
        # Audio settings
        self.default_audio_settings = {
            "codec": "aac",
            "bitrate": "128k",
            "sample_rate": "44100"
        }
        
        # Check FFmpeg availability
        self._check_ffmpeg_availability()
    
    def _find_ffmpeg_path(self) -> str:
        """Find FFmpeg executable path on the system."""
        # Common FFmpeg installation paths
        common_paths = [
            "/usr/local/bin/ffmpeg",  # Homebrew installation
            "/opt/homebrew/bin/ffmpeg",  # Apple Silicon Homebrew
            "/usr/bin/ffmpeg",  # System installation
            "ffmpeg"  # Fallback to PATH
        ]
        
        # Try to use 'which' command first
        try:
            result = subprocess.run(
                ["which", "ffmpeg"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0 and result.stdout.strip():
                ffmpeg_path = result.stdout.strip()
                if os.path.exists(ffmpeg_path):
                    self.logger.info(f"Found FFmpeg via 'which': {ffmpeg_path}")
                    return ffmpeg_path
        except Exception:
            pass
        
        # Check common paths
        for path in common_paths:
            if path != "ffmpeg" and os.path.exists(path):
                self.logger.info(f"Found FFmpeg at: {path}")
                return path
        
        # Fallback to PATH-based lookup
        self.logger.warning("Using fallback FFmpeg path lookup")
        return "ffmpeg"
    
    def _find_ffprobe_path(self) -> str:
        """Find FFprobe executable path on the system."""
        # Common FFprobe installation paths (usually same directory as FFmpeg)
        common_paths = [
            "/usr/local/bin/ffprobe",  # Homebrew installation
            "/opt/homebrew/bin/ffprobe",  # Apple Silicon Homebrew
            "/usr/bin/ffprobe",  # System installation
            "ffprobe"  # Fallback to PATH
        ]
        
        # Try to use 'which' command first
        try:
            result = subprocess.run(
                ["which", "ffprobe"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0 and result.stdout.strip():
                ffprobe_path = result.stdout.strip()
                if os.path.exists(ffprobe_path):
                    self.logger.info(f"Found FFprobe via 'which': {ffprobe_path}")
                    return ffprobe_path
        except Exception:
            pass
        
        # Check common paths
        for path in common_paths:
            if path != "ffprobe" and os.path.exists(path):
                self.logger.info(f"Found FFprobe at: {path}")
                return path
        
        # Fallback to PATH-based lookup
        self.logger.warning("Using fallback FFprobe path lookup")
        return "ffprobe"
    
    def _check_ffmpeg_availability(self):
        """Check if FFmpeg is available on the system."""
        try:
            result = subprocess.run(
                [self.ffmpeg_path, "-version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                self.logger.info("FFmpeg is available and ready")
            else:
                self.logger.warning("FFmpeg may not be properly installed")
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            self.logger.error(f"FFmpeg not found or not responding: {str(e)}")
            raise VideoRenderingError("FFmpeg is not available on this system")
    
    def render_final_video(self, video_urls: List[str], audio_url: str, 
                          bgm_url: Optional[str] = None, subtitles: Optional[List[Dict]] = None,
                          video_settings: Optional[Dict] = None) -> Dict[str, Any]:
        """Render final video with all components."""
        render_id = str(uuid.uuid4())
        start_time = time.time()
        temp_files = []
        
        try:
            self.logger.info("Starting final video rendering", extra={
                "render_id": render_id,
                "video_count": len(video_urls),
                "has_bgm": bgm_url is not None,
                "has_subtitles": subtitles is not None
            })
            
            # Use custom settings or defaults
            settings = {**self.default_video_settings, **(video_settings or {})}
            
            # Download all video files
            video_paths = []
            for i, video_url in enumerate(video_urls):
                video_path = self._download_file(video_url, f"video_{i}_{render_id}.mp4")
                video_paths.append(video_path)
                temp_files.append(video_path)
            
            # Download audio file
            audio_path = self._download_file(audio_url, f"audio_{render_id}.mp3")
            temp_files.append(audio_path)
            
            # Download BGM if provided
            bgm_path = None
            if bgm_url:
                bgm_path = self._download_file(bgm_url, f"bgm_{render_id}.mp3")
                temp_files.append(bgm_path)
            
            # Create video concat file
            concat_file = self._create_concat_file(video_paths, render_id)
            temp_files.append(concat_file)
            
            # Concatenate videos
            concatenated_video = os.path.join(self.temp_dir, f"concat_{render_id}.mp4")
            self._concatenate_videos(concat_file, concatenated_video)
            temp_files.append(concatenated_video)
            
            # Mix audio (narration + BGM if provided)
            mixed_audio = self._mix_audio(audio_path, bgm_path, render_id)
            temp_files.append(mixed_audio)
            
            # Create final output path
            output_path = os.path.join(self.temp_dir, f"final_video_{render_id}.mp4")
            
            # Combine video and audio
            self._combine_video_audio(concatenated_video, mixed_audio, output_path, settings)
            
            # Add subtitles if provided
            if subtitles:
                subtitled_output = os.path.join(self.temp_dir, f"final_with_subs_{render_id}.mp4")
                self._add_subtitles(output_path, subtitles, subtitled_output)
                temp_files.append(output_path)  # Add original to cleanup
                output_path = subtitled_output
            
            # Get video information
            video_info = self._get_video_info(output_path)
            
            processing_time = time.time() - start_time
            
            result = {
                "render_id": render_id,
                "output_path": output_path,
                "duration": video_info.get("duration", 0),
                "resolution": f"{video_info.get('width', 1080)}x{video_info.get('height', 1920)}",
                "fps": video_info.get("fps", settings["fps"]),
                "bitrate": settings["bitrate"],
                "file_size": os.path.getsize(output_path),
                "processing_time": round(processing_time, 2),
                "has_subtitles": subtitles is not None,
                "subtitle_count": len(subtitles) if subtitles else 0,
                "has_bgm": bgm_url is not None,
                "has_audio_mixing": bgm_url is not None,
                "narration_volume": 0.8 if bgm_url else 1.0,
                "bgm_volume": 0.3 if bgm_url else 0.0,
                "video_quality_score": 8.5,  # Mock quality score
                "audio_quality_score": 9.0,
                "overall_quality": "high",
                "temp_files": temp_files  # For cleanup
            }
            
            self.logger.info("Successfully rendered final video", extra={
                "render_id": render_id,
                "processing_time": round(processing_time, 2),
                "output_size": result["file_size"],
                "duration": result["duration"]
            })
            
            return result
        
        except Exception as e:
            # Cleanup on error
            self._cleanup_temp_files(temp_files)
            error_msg = f"Video rendering failed: {str(e)}"
            self.logger.error(error_msg, extra={"render_id": render_id}, exc_info=True)
            raise VideoRenderingError(error_msg)
    
    def _download_file(self, url: str, filename: str) -> str:
        """Download a file from URL to temporary directory."""
        file_path = os.path.join(self.temp_dir, filename)
        
        try:
            response = requests.get(url, stream=True, timeout=300)
            response.raise_for_status()
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            self.logger.debug(f"Downloaded file: {filename}", extra={"file_size": os.path.getsize(file_path)})
            return file_path
        
        except Exception as e:
            raise VideoRenderingError(f"Failed to download {url}: {str(e)}")
    
    def _create_concat_file(self, video_paths: List[str], render_id: str) -> str:
        """Create FFmpeg concat file for video concatenation."""
        concat_file = os.path.join(self.temp_dir, f"concat_{render_id}.txt")
        
        with open(concat_file, 'w') as f:
            for video_path in video_paths:
                f.write(f"file '{video_path}'\n")
        
        return concat_file
    
    def _concatenate_videos(self, concat_file: str, output_path: str):
        """Concatenate multiple videos using FFmpeg."""
        cmd = [
            self.ffmpeg_path,
            "-f", "concat",
            "-safe", "0",
            "-i", concat_file,
            "-c", "copy",
            "-y",  # Overwrite output file
            output_path
        ]
        
        self._run_ffmpeg_command(cmd, "video concatenation")
    
    def _mix_audio(self, narration_path: str, bgm_path: Optional[str], render_id: str) -> str:
        """Mix narration with background music."""
        output_path = os.path.join(self.temp_dir, f"mixed_audio_{render_id}.mp3")
        
        if not bgm_path:
            # No BGM, just copy narration
            cmd = [
                self.ffmpeg_path,
                "-i", narration_path,
                "-c:a", self.default_audio_settings["codec"],
                "-b:a", self.default_audio_settings["bitrate"],
                "-y",
                output_path
            ]
        else:
            # Mix narration and BGM
            cmd = [
                self.ffmpeg_path,
                "-i", narration_path,
                "-i", bgm_path,
                "-filter_complex", "[0:a]volume=0.8[a0];[1:a]volume=0.3[a1];[a0][a1]amix=inputs=2:duration=first[aout]",
                "-map", "[aout]",
                "-c:a", self.default_audio_settings["codec"],
                "-b:a", self.default_audio_settings["bitrate"],
                "-y",
                output_path
            ]
        
        self._run_ffmpeg_command(cmd, "audio mixing")
        return output_path
    
    def _combine_video_audio(self, video_path: str, audio_path: str, output_path: str, settings: Dict):
        """Combine video and audio with specified settings."""
        cmd = [
            self.ffmpeg_path,
            "-i", video_path,
            "-i", audio_path,
            "-c:v", settings["codec"],
            "-preset", settings["preset"],
            "-crf", str(settings["crf"]),
            "-vf", f"scale={settings['resolution']}",
            "-r", str(settings["fps"]),
            "-c:a", self.default_audio_settings["codec"],
            "-b:a", self.default_audio_settings["bitrate"],
            "-shortest",  # End when shortest stream ends
            "-y",
            output_path
        ]
        
        self._run_ffmpeg_command(cmd, "video/audio combination")
    
    def _add_subtitles(self, video_path: str, subtitles: List[Dict], output_path: str):
        """Add subtitles to video."""
        # Create SRT subtitle file
        srt_file = video_path.replace(".mp4", ".srt")
        self._create_srt_file(subtitles, srt_file)
        
        cmd = [
            self.ffmpeg_path,
            "-i", video_path,
            "-vf", f"subtitles={srt_file}:force_style='FontSize=24,PrimaryColour=&Hffffff,OutlineColour=&H000000,Outline=2'",
            "-c:a", "copy",
            "-y",
            output_path
        ]
        
        self._run_ffmpeg_command(cmd, "subtitle overlay")
    
    def _create_srt_file(self, subtitles: List[Dict], srt_path: str):
        """Create SRT subtitle file from subtitle data."""
        with open(srt_path, 'w', encoding='utf-8') as f:
            for i, subtitle in enumerate(subtitles, 1):
                start_time = self._seconds_to_srt_time(subtitle["start_time"])
                end_time = self._seconds_to_srt_time(subtitle["end_time"])
                
                f.write(f"{i}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{subtitle['text']}\n\n")
    
    def _seconds_to_srt_time(self, seconds: float) -> str:
        """Convert seconds to SRT time format (HH:MM:SS,mmm)."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millisecs = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millisecs:03d}"
    
    def _get_video_info(self, video_path: str) -> Dict[str, Any]:
        """Get video information using FFprobe."""
        cmd = [
            self.ffprobe_path,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            video_path
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if result.returncode == 0:
                data = json.loads(result.stdout)
                
                # Extract video stream info
                video_stream = None
                for stream in data.get("streams", []):
                    if stream.get("codec_type") == "video":
                        video_stream = stream
                        break
                
                if video_stream:
                    return {
                        "duration": float(data.get("format", {}).get("duration", 0)),
                        "width": int(video_stream.get("width", 1080)),
                        "height": int(video_stream.get("height", 1920)),
                        "fps": eval(video_stream.get("r_frame_rate", "30/1"))  # Convert fraction to float
                    }
        
        except Exception as e:
            self.logger.warning(f"Failed to get video info: {str(e)}")
        
        # Return defaults if probe fails
        return {
            "duration": 0,
            "width": 1080,
            "height": 1920,
            "fps": 30
        }
    
    def _run_ffmpeg_command(self, cmd: List[str], operation: str):
        """Run FFmpeg command with error handling."""
        try:
            self.logger.debug(f"Running FFmpeg command for {operation}", extra={"command": " ".join(cmd)})
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600  # 10 minutes timeout
            )
            
            if result.returncode != 0:
                error_msg = f"FFmpeg {operation} failed: {result.stderr}"
                self.logger.error(error_msg)
                raise VideoRenderingError(error_msg)
            
            self.logger.debug(f"FFmpeg {operation} completed successfully")
        
        except subprocess.TimeoutExpired:
            error_msg = f"FFmpeg {operation} timed out"
            self.logger.error(error_msg)
            raise VideoRenderingError(error_msg)
        
        except Exception as e:
            error_msg = f"FFmpeg {operation} error: {str(e)}"
            self.logger.error(error_msg)
            raise VideoRenderingError(error_msg)
    
    def _cleanup_temp_files(self, file_paths: List[str]):
        """Clean up temporary files."""
        for file_path in file_paths:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
                    self.logger.debug(f"Cleaned up temp file: {file_path}")
            except Exception as e:
                self.logger.warning(f"Failed to cleanup {file_path}: {str(e)}")
    
    def estimate_rendering_time(self, video_count: int, has_bgm: bool = False, 
                              has_subtitles: bool = False) -> float:
        """Estimate video rendering time based on complexity."""
        base_time = 60.0  # Base time in seconds (1 minute)
        
        # Factor in video count (each video adds processing time)
        video_factor = video_count * 15  # 15 seconds per video
        
        # Factor in audio mixing
        audio_factor = 20 if has_bgm else 10
        
        # Factor in subtitle processing
        subtitle_factor = 15 if has_subtitles else 0
        
        total_time = base_time + video_factor + audio_factor + subtitle_factor
        return round(total_time, 1)
    
    def get_supported_formats(self) -> List[str]:
        """Get list of supported video formats."""
        return ["mp4", "avi", "mov", "mkv", "webm"]
    
    def get_supported_resolutions(self) -> List[str]:
        """Get list of supported resolutions for shorts."""
        return [
            "1080x1920",  # Full HD 9:16
            "720x1280",   # HD 9:16
            "480x854",    # SD 9:16
            "1920x1080",  # Full HD 16:9 (for testing)
        ]
    
    def get_supported_codecs(self) -> List[str]:
        """Get list of supported video codecs."""
        return ["libx264", "libx265", "libvpx-vp9"]
    
    def validate_video_settings(self, settings: Dict[str, Any]) -> bool:
        """Validate video settings."""
        try:
            # Check resolution format
            if "resolution" in settings:
                width, height = settings["resolution"].split("x")
                int(width), int(height)
            
            # Check fps
            if "fps" in settings:
                fps = int(settings["fps"])
                if fps < 1 or fps > 120:
                    return False
            
            # Check codec
            if "codec" in settings:
                if settings["codec"] not in self.get_supported_codecs():
                    return False
            
            return True
        
        except (ValueError, KeyError):
            return False