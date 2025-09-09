"""
Image editor tool for AI-powered image editing using Google Vertex AI Imagen.
"""
import time
import re
from typing import Dict, Any, Optional
from src.infrastructure.api_clients.vertex_ai_client import VertexAIClient
from src.infrastructure.storage.s3_storage import S3Storage
from src.domain.models import MediaAsset
from src.utils.logger import get_logger
from src.utils.exceptions import ImageGenerationError, APIError, StorageError
from src.utils.performance import async_measure_execution_time
from src.utils.url_validator import is_valid_image_url, sanitize_image_url, get_url_info


class ImageEditorTool:
    """Tool for editing AI images using Google Vertex AI Imagen model."""
    
    def __init__(self, vertex_ai_client: Optional[VertexAIClient] = None, s3_storage: Optional[S3Storage] = None):
        self.vertex_ai_client = vertex_ai_client or VertexAIClient()
        self.s3_storage = s3_storage or S3Storage()
        self.logger = get_logger(__name__)
        self.name = "edit_ai_image"
        self.description = "Edit an existing AI image using a text prompt with Google Vertex AI Imagen"
    
    @async_measure_execution_time
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute AI image editing."""
        start_time = time.time()
        
        try:
            self.logger.info("Starting AI image editing", extra={"params": params})
            
            # Validate input parameters
            self._validate_params(params)
            
            image_url = sanitize_image_url(params["image_url"])
            prompt = params["prompt"]
            
            # Log URL validation info for debugging
            url_info = get_url_info(image_url)
            self.logger.debug("Processing image URL for editing", extra={
                "url_info": url_info,
                "prompt_length": len(prompt)
            })
            
            # Edit image using Vertex AI
            vertex_result = self.vertex_ai_client.edit_image(
                image_url=image_url,
                prompt=prompt
            )
            
            # Extract base64 image data from response
            image_base64 = self.vertex_ai_client.extract_edited_image_data(vertex_result)
            
            if not image_base64:
                raise ImageGenerationError("No edited image data received from Vertex AI")
            
            # Generate response ID for tracking
            edit_id = vertex_result.get("responseId", self._generate_edit_id())
            
            # Upload to S3
            s3_key = f"gemini/{edit_id}.png"
            final_url = self.s3_storage.upload_base64_image(image_base64, s3_key)
            
            edit_time = time.time() - start_time
            
            # Create media asset
            media_asset = MediaAsset(
                id=edit_id,
                url=final_url,
                content_type="image/png",
                metadata={
                    "original_image_url": image_url,
                    "edit_prompt": prompt,
                    "edit_time": round(edit_time, 2),
                    "editor": "vertex_ai_imagen"
                }
            )
            
            self.logger.info("Successfully edited and uploaded image", extra={
                "edit_id": edit_id,
                "final_url": final_url,
                "edit_time": round(edit_time, 2),
                "prompt_length": len(prompt),
                "original_url": image_url[:100]  # Truncate for logging
            })
            
            return {
                "success": True,
                "edited_image_url": final_url,
                "edit_id": edit_id,
                "edit_time": round(edit_time, 2),
                "original_image_url": image_url,
                "edit_prompt": prompt,
                "media_asset": media_asset.to_dict()
            }
        
        except ImageGenerationError as e:
            edit_time = time.time() - start_time
            self.logger.error(f"Image editing failed: {str(e)}", extra={
                "edit_time": round(edit_time, 2),
                "prompt_length": len(params.get("prompt", "")),
                "image_url": params.get("image_url", "")[:100]
            })
            return {"success": False, "error": str(e)}
        
        except (APIError, StorageError) as e:
            edit_time = time.time() - start_time
            self.logger.error(f"API/Storage error: {str(e)}", extra={
                "edit_time": round(edit_time, 2)
            })
            return {"success": False, "error": str(e)}
        
        except Exception as e:
            edit_time = time.time() - start_time
            self.logger.error(f"Unexpected error in image editing: {str(e)}", extra={
                "edit_time": round(edit_time, 2)
            }, exc_info=True)
            return {"success": False, "error": "Internal server error"}
    
    def _validate_params(self, params: Dict[str, Any]) -> None:
        """Validate input parameters."""
        if not params.get("image_url"):
            raise ImageGenerationError("Image URL is required")
        
        if not params.get("prompt"):
            raise ImageGenerationError("Prompt is required")
        
        image_url = params["image_url"].strip()
        prompt = params["prompt"].strip()
        
        self._validate_image_url(image_url)
        self._validate_prompt(prompt)
    
    def _validate_image_url(self, image_url: str) -> None:
        """Validate image URL format and accessibility with enhanced validation."""
        if not image_url or not image_url.strip():
            raise ImageGenerationError("Image URL cannot be empty")
        
        # Sanitize URL
        sanitized_url = sanitize_image_url(image_url)
        if not sanitized_url:
            raise ImageGenerationError("Image URL contains invalid or dangerous content")
        
        # Enhanced URL validation
        if not is_valid_image_url(sanitized_url, allow_localhost=True, strict_extension_check=False):
            # Get detailed info for better error messaging
            url_info = get_url_info(image_url)
            
            self.logger.warning("Invalid image URL provided for editing", extra={
                "url_info": url_info,
                "original_url": image_url[:100]
            })
            
            # Provide more specific error messages with helpful guidance
            if not (image_url.startswith('http://') or image_url.startswith('https://') or image_url.startswith('data:')):
                raise ImageGenerationError("Image URL must start with http://, https://, or data: (for base64 images)")
            elif 'localhost' in image_url.lower() and not url_info.get('is_https', False):
                raise ImageGenerationError("Localhost URLs should use HTTPS for security")
            else:
                # Ultra detailed error message for debugging
                supported_domains = ["cloudfront.net", "amazonaws.com", "replicate.com", "fal.ai", "googleapis.com"]
                supported_extensions = [".jpg", ".jpeg", ".png", ".webp", ".gif"]
                
                error_details = []
                error_details.append(f"Domain: {url_info.get('domain', 'unknown')}")
                error_details.append(f"Extension: {url_info.get('extension', 'none')}")
                error_details.append(f"HTTPS: {url_info.get('is_https', False)}")
                
                suggestion = "Try using URLs from supported services like AWS CloudFront, S3, Replicate, or direct image URLs with extensions like .jpg, .png, .webp"
                
                raise ImageGenerationError(f"Image URL validation failed. {' | '.join(error_details)}. {suggestion}. If this URL should be valid, please report this as a bug.")
    
    def _validate_prompt(self, prompt: str) -> None:
        """Validate edit prompt requirements."""
        if not prompt or not prompt.strip():
            raise ImageGenerationError("Prompt cannot be empty")
        
        if len(prompt) > 500:
            raise ImageGenerationError("Prompt is too long (maximum 500 characters)")
        
        # Check for potentially problematic content
        prohibited_terms = ["nsfw", "nude", "explicit", "gore", "violence", "hate"]
        prompt_lower = prompt.lower()
        
        for term in prohibited_terms:
            if term in prompt_lower:
                raise ImageGenerationError(f"Prompt contains prohibited content: {term}")
        
        # Validate using Vertex AI client
        if not self.vertex_ai_client.validate_edit_prompt(prompt):
            raise ImageGenerationError("Prompt failed validation checks")
    
    def _generate_edit_id(self) -> str:
        """Generate a unique edit ID for tracking."""
        import uuid
        return str(uuid.uuid4())
    
    def estimate_edit_time(self, prompt: str, image_url: str) -> float:
        """Estimate image editing time."""
        return self.vertex_ai_client.estimate_edit_time(prompt, image_url)
    
    def get_supported_operations(self) -> list:
        """Get list of supported editing operations."""
        return [
            "Change background",
            "Modify colors",
            "Add objects",
            "Remove objects", 
            "Change lighting",
            "Adjust style",
            "Apply filters",
            "Enhance details"
        ]