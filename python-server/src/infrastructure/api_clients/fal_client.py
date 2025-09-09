"""
Fal.ai client for AI video generation using Kling model.
"""
import requests
import time
from typing import Dict, Any, Optional
from src.infrastructure.config.settings import get_settings
from src.utils.exceptions import APIError
from src.utils.logger import get_logger


class FalClient:
    """Client for Fal.ai models including Kling video generation and nano-banana image editing."""
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = get_logger(__name__)
        
        # Fal.ai API endpoints
        self.video_base_url = "https://fal.run/fal-ai/kling-video/v2/master/image-to-video"
        self.video_status_url = "https://fal.run/fal-ai/kling-video/v2/master/image-to-video"
        self.nano_banana_url = "https://fal.run/fal-ai/nano-banana/edit"
        
        # Legacy support
        self.base_url = self.video_base_url
        self.status_url = self.video_status_url
        
        # API key from settings
        self.api_key = self.settings.FAL_API_KEY
        
        self.headers = {
            "Authorization": f"Key {self.api_key}",
            "Content-Type": "application/json"
        }
        
        if not self.api_key:
            self.logger.warning("Fal.ai API key not configured")
    
    def generate_video(self, image_url: str, prompt: str = "", negative_prompt: str = "blur, distort, low quality", cfg_scale: float = 0.5) -> Dict[str, Any]:
        """Generate video from image using Fal.ai Kling model."""
        if not self.api_key:
            raise APIError("Fal.ai API key not configured")
        
        try:
            self.logger.info("Generating video with Fal.ai", extra={
                "image_url": image_url[:100],  # Truncate for logging
                "prompt_length": len(prompt)
            })
            
            payload = {
                "image_url": image_url,
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "duration": 5,  # 5 seconds for shorts (FIXED: number not string)
                "cfg_scale": cfg_scale  # Configuration scale (0-1)
                # REMOVED: aspect_ratio, fps - not supported in v2/master API
            }
            
            start_time = time.time()
            
            response = requests.post(
                self.base_url,
                headers=self.headers,
                json=payload,
                timeout=self.settings.API_TIMEOUT
            )
            
            generation_time = time.time() - start_time
            
            if response.status_code == 401:
                raise APIError("Fal.ai authentication failed. Check API key.")
            elif response.status_code == 400:
                raise APIError(f"Fal.ai bad request: {response.text}")
            elif response.status_code == 422:
                # Validation errors - common with parameter issues
                error_details = response.json() if response.text else {"error": "Unknown validation error"}
                raise APIError(f"Fal.ai validation error: {error_details}")
            elif response.status_code == 429:
                raise APIError("Fal.ai rate limit exceeded. Please wait and try again.")
            
            response.raise_for_status()
            result = response.json()
            
            # Extract request ID for status checking
            request_id = result.get("request_id")
            if not request_id:
                raise APIError("No request ID received from Fal.ai")
            
            self.logger.info("Successfully submitted video generation to Fal.ai", extra={
                "request_id": request_id,
                "submission_time": round(generation_time, 2),
                "status_code": response.status_code
            })
            
            return {
                "request_id": request_id,
                "status": result.get("status", "processing"),
                "video_url": result.get("video", {}).get("url") if result.get("video") else None,
                "submission_time": round(generation_time, 2)
            }
        
        except requests.Timeout:
            error_msg = f"Fal.ai timeout after {self.settings.API_TIMEOUT}s"
            self.logger.error(error_msg)
            raise APIError(error_msg)
        
        except requests.RequestException as e:
            error_msg = f"Fal.ai request failed: {str(e)}"
            self.logger.error(error_msg, extra={
                "status_code": getattr(e.response, 'status_code', None)
            })
            raise APIError(error_msg)
        
        except Exception as e:
            error_msg = f"Unexpected error in Fal.ai call: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            raise APIError(error_msg)
    
    def get_video_status(self, request_id: str) -> Dict[str, Any]:
        """Check the status of a video generation request."""
        if not self.api_key:
            raise APIError("Fal.ai API key not configured")
        
        try:
            status_url = f"{self.status_url}/{request_id}/status"
            
            response = requests.get(
                status_url,
                headers=self.headers,
                timeout=self.settings.API_TIMEOUT
            )
            
            if response.status_code == 404:
                raise APIError(f"Video generation request not found: {request_id}")
            
            response.raise_for_status()
            result = response.json()
            
            status = result.get("status", "unknown")
            
            self.logger.debug("Checked video generation status", extra={
                "request_id": request_id,
                "status": status
            })
            
            return_data = {
                "request_id": request_id,
                "status": status
            }
            
            # Add video URL if completed
            if status == "completed" and result.get("video"):
                video_data = result["video"]
                return_data["video_url"] = video_data.get("url")
                return_data["duration"] = video_data.get("duration")
                return_data["fps"] = video_data.get("fps")
            
            # Add error information if failed
            if status == "failed":
                return_data["error"] = result.get("error", "Unknown error")
            
            return return_data
        
        except requests.RequestException as e:
            error_msg = f"Failed to check video status: {str(e)}"
            self.logger.error(error_msg, extra={"request_id": request_id})
            raise APIError(error_msg)
        
        except Exception as e:
            error_msg = f"Unexpected error checking video status: {str(e)}"
            self.logger.error(error_msg, extra={"request_id": request_id}, exc_info=True)
            raise APIError(error_msg)
    
    def edit_images_with_nano_banana(self, image_urls: list, prompt: str, num_images: int = 4) -> Dict[str, Any]:
        """Edit images using FAL.ai nano-banana model (generates multiple variations)."""
        if not self.api_key:
            raise APIError("Fal.ai API key not configured")
        
        # Validate inputs
        if not image_urls or len(image_urls) == 0:
            raise APIError("At least one image URL is required")
        
        if not prompt or not prompt.strip():
            raise APIError("Edit prompt is required")
        
        if num_images < 1 or num_images > 4:
            raise APIError("num_images must be between 1 and 4")
        
        try:
            self.logger.info("Editing images with nano-banana", extra={
                "image_count": len(image_urls),
                "prompt_length": len(prompt),
                "num_images": num_images
            })
            
            payload = {
                "image_urls": image_urls,
                "prompt": prompt,
                "num_images": num_images,
                "output_format": "jpeg",
                "sync_mode": True  # Synchronous for simplicity
            }
            
            start_time = time.time()
            
            response = requests.post(
                self.nano_banana_url,
                headers=self.headers,
                json=payload,
                timeout=120  # Longer timeout for image editing
            )
            
            generation_time = time.time() - start_time
            
            if response.status_code == 401:
                raise APIError("Fal.ai authentication failed. Check API key.")
            elif response.status_code == 400:
                raise APIError(f"Fal.ai bad request: {response.text}")
            elif response.status_code == 422:
                # Validation errors
                error_details = response.json() if response.text else {"error": "Unknown validation error"}
                raise APIError(f"Fal.ai validation error: {error_details}")
            elif response.status_code == 429:
                raise APIError("Fal.ai rate limit exceeded. Please wait and try again.")
            
            response.raise_for_status()
            result = response.json()
            
            # Extract images from response
            images = result.get("images", [])
            if not images:
                raise APIError("No edited images received from nano-banana")
            
            # Format response
            image_urls = [img.get("url") for img in images if img.get("url")]
            
            self.logger.info("Successfully edited images with nano-banana", extra={
                "generated_count": len(image_urls),
                "generation_time": round(generation_time, 2),
                "status_code": response.status_code
            })
            
            return {
                "success": True,
                "images": image_urls,
                "description": result.get("description", ""),
                "generation_time": round(generation_time, 2),
                "original_image_count": len(image_urls),
                "generated_count": len(image_urls)
            }
        
        except requests.Timeout:
            error_msg = f"Fal.ai nano-banana timeout after 120s"
            self.logger.error(error_msg)
            raise APIError(error_msg)
        
        except requests.RequestException as e:
            error_msg = f"Fal.ai nano-banana request failed: {str(e)}"
            self.logger.error(error_msg, extra={
                "status_code": getattr(e.response, 'status_code', None)
            })
            raise APIError(error_msg)
        
        except Exception as e:
            error_msg = f"Unexpected error in nano-banana call: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            raise APIError(error_msg)
    
    def wait_for_completion(self, request_id: str, max_wait_time: int = 600, check_interval: int = 15) -> Dict[str, Any]:
        """Wait for video generation to complete with polling."""
        start_time = time.time()
        
        self.logger.info("Waiting for video generation completion", extra={
            "request_id": request_id,
            "max_wait_time": max_wait_time
        })
        
        while True:
            elapsed_time = time.time() - start_time
            
            if elapsed_time > max_wait_time:
                raise APIError(f"Video generation timed out after {max_wait_time} seconds")
            
            status_result = self.get_video_status(request_id)
            status = status_result["status"]
            
            if status == "completed":
                total_time = time.time() - start_time
                self.logger.info("Video generation completed", extra={
                    "request_id": request_id,
                    "total_time": round(total_time, 2)
                })
                status_result["total_generation_time"] = round(total_time, 2)
                return status_result
            
            elif status == "failed":
                error_msg = status_result.get("error", "Unknown error")
                raise APIError(f"Video generation failed: {error_msg}")
            
            elif status in ["processing", "queued", "pending"]:
                self.logger.debug("Video still generating", extra={
                    "request_id": request_id,
                    "status": status,
                    "elapsed_time": round(elapsed_time, 2)
                })
                time.sleep(check_interval)
            
            else:
                raise APIError(f"Unknown video generation status: {status}")
    
    def validate_video_prompt(self, prompt: str) -> bool:
        """Validate that the video prompt is appropriate."""
        if not prompt:
            return True  # Empty prompt is allowed
        
        if len(prompt) > 2500:  # Updated to correct limit
            return False
        
        # Check for prohibited content
        prohibited_terms = [
            "nsfw", "nude", "explicit", "gore", "violence", "hate",
            "blood", "weapon", "fight", "death", "kill"
        ]
        prompt_lower = prompt.lower()
        
        for term in prohibited_terms:
            if term in prompt_lower:
                return False
        
        return True
    
    def validate_negative_prompt(self, negative_prompt: str) -> bool:
        """Validate negative prompt."""
        if not negative_prompt:
            return True
        
        if len(negative_prompt) > 500:
            return False
        
        return True
    
    def estimate_generation_time(self, image_url: str, prompt: str) -> float:
        """Estimate video generation time based on complexity."""
        base_time = 120.0  # Base time in seconds (2 minutes for v2/master)
        
        # Factor in prompt complexity
        if prompt:
            complexity_factor = min(len(prompt) / 200, 1.5)  # Max 1.5x for complex prompts
        else:
            complexity_factor = 0
        
        # Factor in image complexity (basic estimation)
        image_factor = 1.2  # Assume some complexity for image processing
        
        estimated_time = base_time * (1 + complexity_factor * 0.3) * image_factor
        return round(estimated_time, 1)
    
    def get_supported_formats(self) -> list:
        """Get list of supported video formats."""
        return ["mp4"]
    
    def get_supported_aspect_ratios(self) -> list:
        """Get list of supported aspect ratios."""
        return ["9:16", "16:9", "1:1"]
    
    def get_supported_durations(self) -> list:
        """Get list of supported video durations."""
        return [5, 10]  # Seconds