"""
Multi-image generator tool for creating 6 scene images using reference image + FAL.ai nano-banana editing.
"""
import time
import asyncio
from typing import Dict, Any, Optional, List
from src.infrastructure.api_clients.fal_client import FalClient
from src.infrastructure.storage.s3_storage import S3Storage
from src.domain.models import MediaAsset
from src.utils.logger import get_logger
from src.utils.exceptions import ImageGenerationError, APIError, StorageError
from src.utils.performance import async_measure_execution_time
from src.utils.url_validator import is_valid_image_url, sanitize_image_url


class MultiImageGeneratorTool:
    """Tool for generating 6 scene images using reference image + FAL.ai nano-banana editing."""
    
    def __init__(self, fal_client: Optional[FalClient] = None, s3_storage: Optional[S3Storage] = None):
        self.fal_client = fal_client or FalClient()
        self.s3_storage = s3_storage or S3Storage()
        self.logger = get_logger(__name__)
        self.name = "generate_scene_images"
        self.description = "Generate 6 scene images for shorts video using reference image and FAL.ai nano-banana editing"
    
    @async_measure_execution_time
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute multi-image generation for 6 scenes."""
        start_time = time.time()
        
        try:
            self.logger.info("Starting 6-scene image generation", extra={"params": params})
            
            # Validate input parameters
            self._validate_params(params)
            
            reference_image_url = sanitize_image_url(params["reference_image_url"])
            scenes = params["scenes"]  # List of scene descriptions
            base_style = params.get("base_style", "")
            
            # Validate we have exactly 6 scenes
            if len(scenes) != 6:
                raise ImageGenerationError(f"Exactly 6 scenes required, got {len(scenes)}")
            
            self.logger.info("Processing scenes for image generation", extra={
                "reference_image": reference_image_url[:100],
                "scene_count": len(scenes),
                "base_style": base_style
            })
            
            # Generate images in batches (nano-banana supports max 4 images per request)
            # We'll do 2 batches: first 4 scenes, then remaining 2 scenes
            batch_results = []
            
            # Batch 1: Scenes 1-4
            batch1_prompts = self._create_scene_prompts(scenes[:4], base_style)
            batch1_result = await self._generate_image_batch(
                reference_image_url, batch1_prompts, batch_num=1
            )
            batch_results.extend(batch1_result)
            
            # Batch 2: Scenes 5-6 (we'll request 2 images)
            batch2_prompts = self._create_scene_prompts(scenes[4:], base_style) 
            batch2_result = await self._generate_image_batch(
                reference_image_url, batch2_prompts, batch_num=2, num_images=2
            )
            batch_results.extend(batch2_result)
            
            generation_time = time.time() - start_time
            
            # Upload all images to S3
            final_image_urls = []
            media_assets = []
            
            for i, image_url in enumerate(batch_results):
                try:
                    scene_index = i + 1
                    s3_key = f"scenes/scene_{scene_index}_{int(time.time())}.jpg"
                    final_url = self.s3_storage.upload_from_url(image_url, s3_key)
                    final_image_urls.append(final_url)
                    
                    # Create media asset
                    media_asset = MediaAsset(
                        id=f"scene_{scene_index}_{int(time.time())}",
                        url=final_url,
                        content_type="image/jpeg",
                        metadata={
                            "scene_number": scene_index,
                            "scene_description": scenes[i].get("description", ""),
                            "reference_image": reference_image_url,
                            "base_style": base_style,
                            "generation_method": "fal_nano_banana",
                            "generation_time": round(generation_time, 2)
                        }
                    )
                    media_assets.append(media_asset)
                    
                except Exception as e:
                    self.logger.error(f"Failed to upload scene {i+1} image: {str(e)}")
                    # Use original FAL.ai URL as fallback
                    final_image_urls.append(image_url)
                    media_assets.append(None)
            
            self.logger.info("Successfully generated 6 scene images", extra={
                "generation_time": round(generation_time, 2),
                "uploaded_count": len([url for url in final_image_urls if 'cloudfront.net' in url]),
                "fallback_count": len([url for url in final_image_urls if 'fal-cdn' in url or 'fal.ai' in url])
            })
            
            return {
                "success": True,
                "scene_images": final_image_urls,
                "scene_count": len(final_image_urls),
                "generation_time": round(generation_time, 2),
                "reference_image_url": reference_image_url,
                "base_style": base_style,
                "scenes": scenes,
                "media_assets": [asset.to_dict() if asset else None for asset in media_assets]
            }
        
        except ImageGenerationError as e:
            generation_time = time.time() - start_time
            self.logger.error(f"Multi-image generation failed: {str(e)}", extra={
                "generation_time": round(generation_time, 2)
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
            self.logger.error(f"Unexpected error in multi-image generation: {str(e)}", extra={
                "generation_time": round(generation_time, 2)
            }, exc_info=True)
            return {"success": False, "error": "Internal server error"}
    
    async def _generate_image_batch(self, reference_image_url: str, prompts: List[str], 
                                  batch_num: int, num_images: int = 4) -> List[str]:
        """Generate a batch of images using nano-banana."""
        try:
            self.logger.info(f"Generating batch {batch_num}", extra={
                "prompt_count": len(prompts),
                "num_images": num_images
            })
            
            # For now, we'll use the first prompt for the entire batch
            # In a more sophisticated implementation, we could generate each scene separately
            combined_prompt = " | ".join(prompts[:num_images])
            
            result = self.fal_client.edit_images_with_nano_banana(
                image_urls=[reference_image_url],
                prompt=combined_prompt,
                num_images=num_images
            )
            
            if not result.get("success"):
                raise ImageGenerationError(f"Batch {batch_num} generation failed: {result.get('error', 'Unknown error')}")
            
            images = result.get("images", [])
            if len(images) < num_images:
                self.logger.warning(f"Batch {batch_num}: requested {num_images} images, got {len(images)}")
            
            return images
        
        except Exception as e:
            raise ImageGenerationError(f"Failed to generate batch {batch_num}: {str(e)}")
    
    def _create_scene_prompts(self, scenes: List[Dict], base_style: str = "") -> List[str]:
        """Create prompts for scene generation."""
        prompts = []
        for scene in scenes:
            scene_desc = scene.get("description", "")
            # Combine scene description with base style
            if base_style:
                prompt = f"{scene_desc}, {base_style}"
            else:
                prompt = scene_desc
            prompts.append(prompt)
        return prompts
    
    def _validate_params(self, params: Dict[str, Any]) -> None:
        """Validate input parameters."""
        # Check reference image URL
        if not params.get("reference_image_url"):
            raise ImageGenerationError("Reference image URL is required")
        
        reference_image_url = params["reference_image_url"].strip()
        if not is_valid_image_url(reference_image_url, allow_localhost=True, strict_extension_check=False):
            raise ImageGenerationError("Invalid reference image URL format")
        
        # Check scenes
        if not params.get("scenes"):
            raise ImageGenerationError("Scenes are required")
        
        scenes = params["scenes"]
        if not isinstance(scenes, list):
            raise ImageGenerationError("Scenes must be a list")
        
        if len(scenes) != 6:
            raise ImageGenerationError(f"Exactly 6 scenes required, got {len(scenes)}")
        
        # Validate each scene
        for i, scene in enumerate(scenes):
            if not isinstance(scene, dict):
                raise ImageGenerationError(f"Scene {i+1} must be a dictionary")
            
            if not scene.get("description"):
                raise ImageGenerationError(f"Scene {i+1} must have a description")
            
            desc = scene["description"].strip()
            if len(desc) > 500:
                raise ImageGenerationError(f"Scene {i+1} description too long (max 500 characters)")
        
        # Validate base style if provided
        base_style = params.get("base_style", "")
        if base_style and len(base_style) > 200:
            raise ImageGenerationError("Base style too long (max 200 characters)")
    
    def estimate_generation_time(self, scene_count: int = 6) -> float:
        """Estimate multi-image generation time."""
        # Base time for nano-banana API calls + S3 uploads
        base_time_per_batch = 30.0  # seconds
        upload_time_per_image = 5.0  # seconds
        
        # We need 2 batches for 6 images (4 + 2)
        batch_count = 2
        total_time = (batch_count * base_time_per_batch) + (scene_count * upload_time_per_image)
        
        return round(total_time, 1)
    
    def get_supported_styles(self) -> List[str]:
        """Get list of supported base styles."""
        return [
            "photorealistic, high quality",
            "cartoon style, vibrant colors",
            "anime style, detailed",
            "oil painting, artistic",
            "watercolor, soft tones",
            "digital art, modern",
            "vintage, retro style",
            "minimalist, clean lines"
        ]