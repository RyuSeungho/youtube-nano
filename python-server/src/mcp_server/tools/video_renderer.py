"""
Video renderer tool for creating final shorts video with all components.
"""
import time
import re
from typing import Dict, Any, Optional, List
from src.infrastructure.video_processing.ffmpeg_client import FFmpegClient
from src.infrastructure.storage.s3_storage import S3Storage
from src.domain.models import MediaAsset
from src.utils.logger import get_logger
from src.utils.exceptions import VideoRenderingError, APIError, StorageError
from src.utils.performance import async_measure_execution_time
from src.utils.video_url_validator import is_valid_video_url, sanitize_video_url, get_video_url_info


class VideoRendererTool:
    """Tool for rendering final shorts video with all components."""
    
    def __init__(self, ffmpeg_client: Optional[FFmpegClient] = None, s3_storage: Optional[S3Storage] = None):
        self.ffmpeg_client = ffmpeg_client or FFmpegClient()
        self.s3_storage = s3_storage or S3Storage()
        self.logger = get_logger(__name__)
        self.name = "render_final_video"
        self.description = "Render final shorts video with all components (videos, narration, BGM, subtitles)"
    
    @async_measure_execution_time
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute final video rendering."""
        start_time = time.time()
        temp_files = []
        
        try:
            self.logger.info("Starting final video rendering", extra={"params": params})
            
            # Validate input parameters
            self._validate_params(params)
            
            video_urls = params["video_urls"]
            audio_url = params["audio_url"]
            bgm_url = params.get("bgm_url")
            subtitles = params.get("subtitles")
            video_settings = params.get("video_settings")
            quality_check = params.get("quality_check", False)
            
            # Render final video using FFmpeg
            render_result = self.ffmpeg_client.render_final_video(
                video_urls=video_urls,
                audio_url=audio_url,
                bgm_url=bgm_url,
                subtitles=subtitles,
                video_settings=video_settings
            )
            
            render_id = render_result["render_id"]
            output_path = render_result["output_path"]
            temp_files = render_result.get("temp_files", [])
            
            # Upload final video to S3
            s3_key = f"final_videos/{render_id}.mp4"
            final_url = self.s3_storage.upload_file(output_path, s3_key)
            
            # Clean up temporary files
            temp_files.append(output_path)
            self._cleanup_temp_files(temp_files)
            
            render_time = time.time() - start_time
            
            # Create media asset
            media_asset = MediaAsset(
                id=render_id,
                url=final_url,
                content_type="video/mp4",
                metadata={
                    "video_count": len(video_urls),
                    "has_bgm": bgm_url is not None,
                    "has_subtitles": subtitles is not None,
                    "subtitle_count": len(subtitles) if subtitles else 0,
                    "duration": render_result.get("duration", 0),
                    "resolution": render_result.get("resolution", "1080x1920"),
                    "fps": render_result.get("fps", 30),
                    "file_size": render_result.get("file_size", 0),
                    "render_time": round(render_time, 2),
                    "renderer": "ffmpeg",
                    "processing_time": render_result.get("processing_time", 0),
                    "video_quality_score": render_result.get("video_quality_score"),
                    "audio_quality_score": render_result.get("audio_quality_score"),
                    "overall_quality": render_result.get("overall_quality"),
                    "narration_volume": render_result.get("narration_volume", 1.0),
                    "bgm_volume": render_result.get("bgm_volume", 0.0)
                }
            )
            
            self.logger.info("Successfully rendered and uploaded final video", extra={
                "render_id": render_id,
                "final_url": final_url,
                "render_time": round(render_time, 2),
                "file_size": render_result.get("file_size", 0),
                "duration": render_result.get("duration", 0),
                "video_count": len(video_urls)
            })
            
            # Build response
            response = {
                "success": True,
                "final_video_url": final_url,
                "render_id": render_id,
                "render_time": round(render_time, 2),
                "duration": render_result.get("duration", 0),
                "resolution": render_result.get("resolution", "1080x1920"),
                "fps": render_result.get("fps", 30),
                "bitrate": render_result.get("bitrate", "5M"),
                "file_size": render_result.get("file_size", 0),
                "processing_time": render_result.get("processing_time", 0),
                "video_count": len(video_urls),
                "has_bgm": bgm_url is not None,
                "has_subtitles": subtitles is not None,
                "subtitle_count": len(subtitles) if subtitles else 0,
                "has_audio_mixing": render_result.get("has_audio_mixing", False),
                "narration_volume": render_result.get("narration_volume", 1.0),
                "bgm_volume": render_result.get("bgm_volume", 0.0),
                "media_asset": media_asset.to_dict()
            }
            
            # Add quality scores if quality check was requested
            if quality_check:
                response.update({
                    "video_quality_score": render_result.get("video_quality_score"),
                    "audio_quality_score": render_result.get("audio_quality_score"),
                    "overall_quality": render_result.get("overall_quality")
                })
            
            return response
        
        except VideoRenderingError as e:
            render_time = time.time() - start_time
            self._cleanup_temp_files(temp_files)
            self.logger.error(f"Video rendering failed: {str(e)}", extra={
                "render_time": round(render_time, 2),
                "video_count": len(params.get("video_urls", [])),
                "has_bgm": params.get("bgm_url") is not None
            })
            return {"success": False, "error": str(e)}
        
        except (APIError, StorageError) as e:
            render_time = time.time() - start_time
            self._cleanup_temp_files(temp_files)
            self.logger.error(f"API/Storage error: {str(e)}", extra={
                "render_time": round(render_time, 2)
            })
            return {"success": False, "error": str(e)}
        
        except Exception as e:
            render_time = time.time() - start_time
            self._cleanup_temp_files(temp_files)
            self.logger.error(f"Unexpected error in video rendering: {str(e)}", extra={
                "render_time": round(render_time, 2)
            }, exc_info=True)
            return {"success": False, "error": "Internal server error"}
    
    def _validate_params(self, params: Dict[str, Any]) -> None:
        """Validate input parameters."""
        # Check video URLs
        if not params.get("video_urls"):
            raise VideoRenderingError("Video URLs are required")
        
        video_urls = params["video_urls"]
        if not isinstance(video_urls, list) or len(video_urls) == 0:
            raise VideoRenderingError("At least one video URL is required")
        
        if len(video_urls) > 20:  # Reasonable limit
            raise VideoRenderingError("Too many video URLs (maximum 20)")
        
        # Validate each video URL
        for i, url in enumerate(video_urls):
            self._validate_url(url, f"Video URL #{i+1}")
        
        # Check audio URL
        if not params.get("audio_url"):
            raise VideoRenderingError("Audio URL is required")
        
        self._validate_url(params["audio_url"], "Audio URL")
        
        # Check BGM URL if provided
        if params.get("bgm_url"):
            self._validate_url(params["bgm_url"], "BGM URL")
        
        # Validate subtitles if provided
        if params.get("subtitles"):
            self._validate_subtitles(params["subtitles"])
        
        # Validate video settings if provided
        if params.get("video_settings"):
            self._validate_video_settings(params["video_settings"])
    
    def _validate_url(self, url: str, url_type: str) -> None:
        """Validate URL format using enhanced video URL validation."""
        if not url or not url.strip():
            raise VideoRenderingError(f"{url_type} cannot be empty")
        
        # Sanitize URL
        sanitized_url = sanitize_video_url(url)
        if not sanitized_url:
            raise VideoRenderingError(f"{url_type} contains invalid or dangerous content")
        
        # Enhanced URL validation for video content
        if not is_valid_video_url(sanitized_url, allow_localhost=True, strict_extension_check=False):
            # Get detailed info for better error messaging
            url_info = get_video_url_info(url)
            
            self.logger.warning(f"Invalid {url_type} provided", extra={
                "url_info": url_info,
                "original_url": url[:100]
            })
            
            # Provide more specific error messages with helpful guidance
            if not (url.startswith('http://') or url.startswith('https://')):
                raise VideoRenderingError(f"{url_type} must start with http:// or https://")
            elif 'localhost' in url.lower() and not url_info.get('is_https', False):
                raise VideoRenderingError(f"Localhost {url_type}s should use HTTPS for security")
            else:
                # Ultra detailed error message for debugging
                supported_domains = [
                    "cloudfront.net", "amazonaws.com", "replicate.com", "fal.ai", 
                    "fal-cdn.*.workers.dev", "googleapis.com", "workers.dev"
                ]
                supported_extensions = [".mp4", ".avi", ".mov", ".mkv", ".webm"]
                
                error_details = []
                error_details.append(f"Domain: {url_info.get('domain', 'unknown')}")
                error_details.append(f"Extension: {url_info.get('extension', 'none')}")
                error_details.append(f"HTTPS: {url_info.get('is_https', False)}")
                
                suggestion = f"Try using URLs from supported video services like AWS CloudFront, S3, Replicate, FAL.ai CDN, or direct video URLs with extensions like .mp4, .webm, .mov"
                
                raise VideoRenderingError(f"{url_type} validation failed. {' | '.join(error_details)}. {suggestion}. If this URL should be valid, please report this as a bug.")
    
    def _validate_subtitles(self, subtitles: List[Dict]) -> None:
        """Validate subtitle data."""
        if not isinstance(subtitles, list):
            raise VideoRenderingError("Subtitles must be a list")
        
        for i, subtitle in enumerate(subtitles):
            if not isinstance(subtitle, dict):
                raise VideoRenderingError(f"Subtitle #{i+1} must be a dictionary")
            
            # Check required fields
            required_fields = ["start_time", "end_time", "text"]
            for field in required_fields:
                if field not in subtitle:
                    raise VideoRenderingError(f"Subtitle #{i+1} missing required field: {field}")
            
            # Validate timing
            try:
                start_time = float(subtitle["start_time"])
                end_time = float(subtitle["end_time"])
                
                if start_time < 0 or end_time < 0:
                    raise VideoRenderingError(f"Subtitle #{i+1} times cannot be negative")
                
                if start_time >= end_time:
                    raise VideoRenderingError(f"Subtitle #{i+1} start time must be before end time")
            
            except ValueError:
                raise VideoRenderingError(f"Subtitle #{i+1} times must be numbers")
            
            # Validate text
            text = subtitle["text"]
            if not text or not text.strip():
                raise VideoRenderingError(f"Subtitle #{i+1} text cannot be empty")
            
            if len(text) > 200:  # Reasonable limit for subtitle text
                raise VideoRenderingError(f"Subtitle #{i+1} text too long (maximum 200 characters)")
    
    def _validate_video_settings(self, settings: Dict[str, Any]) -> None:
        """Validate video settings."""
        if not self.ffmpeg_client.validate_video_settings(settings):
            raise VideoRenderingError("Invalid video settings provided")
    
    def _cleanup_temp_files(self, file_paths: List[str]) -> None:
        """Clean up temporary files."""
        self.ffmpeg_client._cleanup_temp_files(file_paths)
    
    def estimate_rendering_time(self, video_urls: List[str], has_bgm: bool = False, 
                              has_subtitles: bool = False) -> float:
        """Estimate video rendering time."""
        return self.ffmpeg_client.estimate_rendering_time(
            video_count=len(video_urls),
            has_bgm=has_bgm,
            has_subtitles=has_subtitles
        )
    
    def get_supported_video_formats(self) -> List[str]:
        """Get list of supported video formats."""
        return self.ffmpeg_client.get_supported_formats()
    
    def get_supported_resolutions(self) -> List[str]:
        """Get list of supported video resolutions."""
        return self.ffmpeg_client.get_supported_resolutions()
    
    def get_supported_codecs(self) -> List[str]:
        """Get list of supported video codecs."""
        return self.ffmpeg_client.get_supported_codecs()
    
    def get_default_video_settings(self) -> Dict[str, Any]:
        """Get default video settings for shorts."""
        return {
            "resolution": "1080x1920",  # 9:16 ratio
            "fps": 30,
            "bitrate": "5M",
            "codec": "libx264",
            "preset": "medium",
            "crf": "23"
        }
    
    def create_auto_subtitles(self, narration_text: str, video_duration: float) -> List[Dict[str, Any]]:
        """Create automatic subtitles from narration text."""
        if not narration_text or not narration_text.strip():
            return []
        
        # Simple subtitle generation - split by sentences
        sentences = [s.strip() for s in narration_text.split('.') if s.strip()]
        if not sentences:
            return []
        
        # Calculate timing for each sentence
        time_per_sentence = video_duration / len(sentences)
        subtitles = []
        
        for i, sentence in enumerate(sentences):
            start_time = i * time_per_sentence
            end_time = min((i + 1) * time_per_sentence, video_duration)
            
            subtitles.append({
                "start_time": round(start_time, 1),
                "end_time": round(end_time, 1),
                "text": sentence.strip() + "."
            })
        
        return subtitles