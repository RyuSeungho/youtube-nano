"""
Video generator tool for creating AI videos from images using Replicate Kling v2.1 model.
"""
import time
import re
from typing import Dict, Any, Optional
from src.infrastructure.api_clients.replicate_client import ReplicateClient
from src.infrastructure.storage.s3_storage import S3Storage
from src.domain.models import MediaAsset
from src.utils.logger import get_logger
from src.utils.exceptions import VideoGenerationError, APIError, StorageError
from src.utils.performance import async_measure_execution_time
from src.utils.url_validator import is_valid_image_url, sanitize_image_url, get_url_info


class VideoGeneratorTool:
    """Tool for generating AI videos from images using Replicate Kling v2.1 model."""
    
    def __init__(self, replicate_client: Optional[ReplicateClient] = None, s3_storage: Optional[S3Storage] = None):
        self.replicate_client = replicate_client or ReplicateClient()
        self.s3_storage = s3_storage or S3Storage()
        self.logger = get_logger(__name__)
        self.name = "generate_video_from_image"
        self.description = "Generate a 5-10 second AI video from an image using Replicate Kling v2.1 model"
    
    @async_measure_execution_time
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute AI video generation from image using Replicate Kling v2.1."""
        start_time = time.time()
        
        try:
            self.logger.info("Starting AI video generation with Replicate Kling v2.1", extra={"params": params})
            
            # Validate input parameters
            self._validate_params(params)
            
            image_url = sanitize_image_url(params["image_url"])
            prompt = params.get("prompt", "")
            negative_prompt = params.get("negative_prompt", "blur, distort, low quality")
            mode = params.get("mode", "standard")  # standard or pro
            duration = params.get("duration", 5)  # 5 or 10 seconds
            end_image = params.get("end_image", "")  # Optional for pro mode
            
            # Log URL validation info for debugging
            url_info = get_url_info(image_url)
            self.logger.debug("Processing image URL for Kling v2.1", extra={
                "url_info": url_info,
                "prompt_length": len(prompt),
                "mode": mode,
                "duration": duration
            })
            
            # Submit video generation request to Replicate Kling v2.1
            generation_result = self.replicate_client.generate_video_with_kling(
                start_image=image_url,
                prompt=prompt,
                mode=mode,
                duration=duration,
                negative_prompt=negative_prompt,
                end_image=end_image
            )
            
            prediction_id = generation_result["prediction_id"]
            
            # Wait for completion using Replicate polling
            completed_result = self.replicate_client.wait_for_video_completion(
                prediction_id=prediction_id,
                max_wait_time=600,  # 10 minutes max for Kling
                check_interval=15   # Check every 15 seconds
            )
            
            video_url = completed_result["video_url"]
            if not video_url:
                raise VideoGenerationError("No video URL received from Replicate Kling v2.1")
            
            # Upload to S3 with Kling-specific path format
            s3_key = f"kling/{prediction_id}.mp4"
            
            try:
                final_url = self.s3_storage.upload_from_url(video_url, s3_key)
                self.logger.info("Successfully uploaded Kling video to S3", extra={
                    "s3_key": s3_key,
                    "final_url": final_url,
                    "original_replicate_url": video_url[:100]
                })
            except Exception as e:
                self.logger.error(f"Failed to upload Kling video to S3: {str(e)}", extra={
                    "s3_key": s3_key,
                    "original_replicate_url": video_url[:100]
                })
                # Fallback: use original Replicate URL if S3 upload fails
                final_url = video_url
                self.logger.warning("Using original Replicate URL as fallback")
            
            generation_time = time.time() - start_time
            
            # Use prediction_id as the video ID
            video_id = prediction_id
            
            # Create media asset
            media_asset = MediaAsset(
                id=video_id,
                url=final_url,
                content_type="video/mp4",
                metadata={
                    "original_image_url": image_url,
                    "video_prompt": prompt,
                    "negative_prompt": negative_prompt,
                    "mode": mode,
                    "duration": duration,
                    "end_image": end_image if end_image else None,
                    "generation_time": round(generation_time, 2),
                    "total_generation_time": completed_result.get("total_generation_time", 0),
                    "generator": "replicate_kling_v2_1",
                    "fps": 30,  # Kling v2.1 standard FPS
                    "aspect_ratio": "9:16"
                }
            )
            
            self.logger.info("Successfully generated and uploaded Kling video", extra={
                "video_id": prediction_id,
                "final_url": final_url,
                "generation_time": round(generation_time, 2),
                "total_generation_time": completed_result.get("total_generation_time", 0),
                "mode": mode,
                "duration": duration,
                "prompt_length": len(prompt),
                "original_image_url": image_url[:100]  # Truncate for logging
            })
            
            return {
                "success": True,
                "video_url": final_url,
                "video_id": video_id,
                "generation_time": round(generation_time, 2),
                "total_generation_time": completed_result.get("total_generation_time", 0),
                "original_image_url": image_url,
                "video_prompt": prompt,
                "negative_prompt": negative_prompt,
                "mode": mode,
                "duration": duration,
                "end_image": end_image if end_image else None,
                "media_asset": media_asset.to_dict()
            }
        
        except VideoGenerationError as e:
            generation_time = time.time() - start_time
            self.logger.error(f"Video generation failed: {str(e)}", extra={
                "generation_time": round(generation_time, 2),
                "prompt_length": len(params.get("prompt", "")),
                "image_url": params.get("image_url", "")[:100]
            })
            return {"success": False, "error": str(e)}
        
        except (APIError, StorageError) as e:
            generation_time = time.time() - start_time
            self.logger.error(f"API/Storage error: {str(e)}", extra={
                "generation_time": round(generation_time, 2)
            })
            return {"success": False, "error": str(e)}
        
        except Exception as e:
            generation_time = time.time() - start_time
            self.logger.error(f"Unexpected error in video generation: {str(e)}", extra={
                "generation_time": round(generation_time, 2)
            }, exc_info=True)
            return {"success": False, "error": "Internal server error"}
    
    
    def _validate_params(self, params: Dict[str, Any]) -> None:
        """Validate input parameters for Replicate Kling v2.1."""
        if not params.get("image_url"):
            raise VideoGenerationError("Image URL is required")
        
        image_url = params["image_url"].strip()
        prompt = params.get("prompt", "").strip()
        negative_prompt = params.get("negative_prompt", "").strip()
        mode = params.get("mode", "standard")
        duration = params.get("duration", 5)
        end_image = params.get("end_image", "").strip()
        
        self._validate_image_url(image_url)
        
        if prompt:
            self._validate_prompt(prompt)
        
        if negative_prompt:
            self._validate_negative_prompt(negative_prompt)
        
        self._validate_mode(mode)
        self._validate_duration(duration)
        
        if end_image:
            self._validate_end_image(end_image, mode)
    
    def _validate_image_url(self, image_url: str) -> None:
        """Validate image URL format and accessibility with enhanced validation."""
        if not image_url or not image_url.strip():
            raise VideoGenerationError("Image URL cannot be empty")
        
        # Sanitize URL
        sanitized_url = sanitize_image_url(image_url)
        if not sanitized_url:
            raise VideoGenerationError("Image URL contains invalid or dangerous content")
        
        # Enhanced URL validation
        if not is_valid_image_url(sanitized_url, allow_localhost=True, strict_extension_check=False):
            # Get detailed info for better error messaging
            url_info = get_url_info(image_url)
            
            self.logger.warning("Invalid image URL provided", extra={
                "url_info": url_info,
                "original_url": image_url[:100]
            })
            
            # Provide more specific error messages with helpful guidance
            if not (image_url.startswith('http://') or image_url.startswith('https://') or image_url.startswith('data:')):
                raise VideoGenerationError("Image URL must start with http://, https://, or data: (for base64 images)")
            elif 'localhost' in image_url.lower() and not url_info.get('is_https', False):
                raise VideoGenerationError("Localhost URLs should use HTTPS for security")
            else:
                # Ultra detailed error message for debugging
                supported_domains = ["cloudfront.net", "amazonaws.com", "replicate.com", "fal.ai", "googleapis.com"]
                supported_extensions = [".jpg", ".jpeg", ".png", ".webp", ".gif"]
                
                error_details = []
                error_details.append(f"Domain: {url_info.get('domain', 'unknown')}")
                error_details.append(f"Extension: {url_info.get('extension', 'none')}")
                error_details.append(f"HTTPS: {url_info.get('is_https', False)}")
                
                suggestion = "Try using URLs from supported services like AWS CloudFront, S3, Replicate, or direct image URLs with extensions like .jpg, .png, .webp"
                
                raise VideoGenerationError(f"Image URL validation failed. {' | '.join(error_details)}. {suggestion}. If this URL should be valid, please report this as a bug.")
    
    def _validate_prompt(self, prompt: str) -> None:
        """Validate video generation prompt requirements for Kling v2.1."""
        if not prompt or not prompt.strip():
            return  # Empty prompt is allowed
        
        if len(prompt) > 1000:
            raise VideoGenerationError("Prompt is too long (maximum 1000 characters for Kling v2.1)")
        
        # Check for potentially problematic content
        prohibited_terms = [
            "nsfw", "nude", "explicit", "gore", "violence", "hate",
            "blood", "weapon", "fight", "death", "kill"
        ]
        prompt_lower = prompt.lower()
        
        for term in prohibited_terms:
            if term in prompt_lower:
                raise VideoGenerationError(f"Prompt contains prohibited content: {term}")
        
        # Validate using Replicate client
        if not self.replicate_client.validate_video_prompt(prompt):
            raise VideoGenerationError("Prompt failed validation checks")
    
    def _validate_negative_prompt(self, negative_prompt: str) -> None:
        """Validate negative prompt requirements for Kling v2.1."""
        if not negative_prompt or not negative_prompt.strip():
            return  # Empty negative prompt is allowed
        
        if len(negative_prompt) > 500:
            raise VideoGenerationError("Negative prompt is too long (maximum 500 characters)")
    
    def _validate_mode(self, mode: str) -> None:
        """Validate mode parameter for Kling v2.1."""
        valid_modes = ["standard", "pro"]
        if mode not in valid_modes:
            raise VideoGenerationError(f"Invalid mode: {mode}. Valid modes are: {', '.join(valid_modes)}")
    
    def _validate_duration(self, duration: int) -> None:
        """Validate duration parameter for Kling v2.1."""
        valid_durations = [5, 10]
        try:
            duration_int = int(duration)
            if duration_int not in valid_durations:
                raise VideoGenerationError(f"Invalid duration: {duration}. Valid durations are: {', '.join(map(str, valid_durations))} seconds")
        except (ValueError, TypeError):
            raise VideoGenerationError("Duration must be a valid integer (5 or 10 seconds)")
    
    def _validate_end_image(self, end_image: str, mode: str) -> None:
        """Validate end image parameter for Kling v2.1."""
        if end_image and mode != "pro":
            raise VideoGenerationError("End image is only supported in 'pro' mode")
        
        if end_image:
            # Validate end image URL similar to start image
            self._validate_image_url(end_image)
    
    def estimate_generation_time(self, prompt: str, mode: str = "standard", duration: int = 5) -> float:
        """Estimate video generation time for Kling v2.1."""
        return self.replicate_client.estimate_video_generation_time(prompt, mode, duration)
    
    def get_supported_video_modes(self) -> list:
        """Get list of supported video generation modes."""
        return self.replicate_client.get_supported_video_modes()
    
    def get_supported_video_durations(self) -> list:
        """Get list of supported video durations."""
        return self.replicate_client.get_supported_video_durations()