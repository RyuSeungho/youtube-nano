"""
Shorts video workflow orchestrator for managing the complete video generation pipeline.
"""
import asyncio
import time
import uuid
from typing import Dict, Any, List, Optional
from src.mcp_server.tools.async_batch_processor import AsyncBatchProcessor, TaskStatus
from src.mcp_server.tools.story_generator import StoryGeneratorTool
from src.mcp_server.tools.image_generator import ImageGeneratorTool
from src.mcp_server.tools.video_generator import VideoGeneratorTool
from src.mcp_server.tools.narration_generator import NarrationGeneratorTool
from src.mcp_server.tools.video_renderer import VideoRendererTool
from src.utils.logger import get_logger


class ShortsWorkflowOrchestrator:
    """Orchestrates the complete shorts video generation workflow."""
    
    def __init__(self):
        self.logger = get_logger(__name__)
        
        # Initialize tools
        self.story_tool = StoryGeneratorTool()
        self.image_tool = ImageGeneratorTool()
        self.video_tool = VideoGeneratorTool()
        self.narration_tool = NarrationGeneratorTool()
        self.renderer_tool = VideoRendererTool()
        
        # Batch processor for parallel execution
        self.batch_processor = AsyncBatchProcessor(max_concurrent_tasks=3, task_timeout=600)
        self._register_handlers()
    
    def _register_handlers(self):
        """Register task handlers with the batch processor."""
        self.batch_processor.register_handler("generate_story_scenes", self._handle_story_generation)
        self.batch_processor.register_handler("generate_ai_image", self._handle_image_generation)
        self.batch_processor.register_handler("generate_video_from_image", self._handle_video_generation)
        self.batch_processor.register_handler("generate_narration", self._handle_narration_generation)
        self.batch_processor.register_handler("render_final_video", self._handle_video_rendering)
    
    async def generate_complete_shorts_video(self, story: str, bgm_url: Optional[str] = None, 
                                           voice: str = "anna") -> Dict[str, Any]:
        """
        Generate a complete shorts video from a story.
        
        Args:
            story: The input story text
            bgm_url: Optional background music URL
            voice: Voice model for narration
            
        Returns:
            Dict containing the final video URL and generation metadata
        """
        workflow_id = str(uuid.uuid4())
        start_time = time.time()
        
        self.logger.info(f"Starting complete shorts video generation", extra={
            "workflow_id": workflow_id,
            "story_length": len(story),
            "voice": voice,
            "has_bgm": bgm_url is not None
        })
        
        try:
            # Clear any existing tasks
            self.batch_processor.clear()
            
            # Phase 1: Generate story scenes
            story_task_id = f"{workflow_id}_story"
            self.batch_processor.add_task(
                task_id=story_task_id,
                task_type="generate_story_scenes",
                params={"story": story}
            )
            
            # Execute story generation first
            story_results = await self.batch_processor.execute_batch()
            story_result = story_results[story_task_id]
            
            if story_result["status"] != "completed":
                raise Exception(f"Story generation failed: {story_result.get('error', 'Unknown error')}")
            
            scenes = story_result["result"]["scenes"]
            self.logger.info(f"Generated {len(scenes)} scenes", extra={
                "workflow_id": workflow_id,
                "scene_count": len(scenes)
            })
            
            # Clear batch processor for next phase
            self.batch_processor.clear()
            
            # Phase 2: Generate images and narration in parallel
            image_task_ids = []
            
            # Add image generation tasks
            for i, scene in enumerate(scenes):
                image_task_id = f"{workflow_id}_image_{i}"
                self.batch_processor.add_task(
                    task_id=image_task_id,
                    task_type="generate_ai_image",
                    params={
                        "prompt": scene["description"],
                        "aspect_ratio": "9:16"
                    }
                )
                image_task_ids.append(image_task_id)
            
            # Add narration generation task
            narration_task_id = f"{workflow_id}_narration"
            full_narration_text = " ".join([scene["narration"] for scene in scenes])
            self.batch_processor.add_task(
                task_id=narration_task_id,
                task_type="generate_narration",
                params={
                    "text": full_narration_text,
                    "voice": voice
                }
            )
            
            # Execute image and narration generation
            phase2_results = await self.batch_processor.execute_batch()
            
            # Check narration result
            narration_result = phase2_results[narration_task_id]
            if narration_result["status"] != "completed":
                raise Exception(f"Narration generation failed: {narration_result.get('error', 'Unknown error')}")
            
            # Check image results and collect successful ones
            successful_images = []
            for i, image_task_id in enumerate(image_task_ids):
                image_result = phase2_results[image_task_id]
                if image_result["status"] == "completed":
                    successful_images.append({
                        "scene_index": i,
                        "image_url": image_result["result"]["image_url"],
                        "scene": scenes[i]
                    })
                else:
                    self.logger.warning(f"Image generation failed for scene {i}", extra={
                        "workflow_id": workflow_id,
                        "scene_index": i,
                        "error": image_result.get("error", "Unknown error")
                    })
            
            if not successful_images:
                raise Exception("No images were generated successfully")
            
            self.logger.info(f"Generated {len(successful_images)} images successfully", extra={
                "workflow_id": workflow_id,
                "successful_images": len(successful_images),
                "total_scenes": len(scenes)
            })
            
            # Clear batch processor for next phase
            self.batch_processor.clear()
            
            # Phase 3: Generate videos from images
            video_task_ids = []
            
            for img_data in successful_images:
                video_task_id = f"{workflow_id}_video_{img_data['scene_index']}"
                self.batch_processor.add_task(
                    task_id=video_task_id,
                    task_type="generate_video_from_image",
                    params={
                        "image_url": img_data["image_url"],
                        "prompt": img_data["scene"]["narration"][:200]  # Truncate for video prompt
                    }
                )
                video_task_ids.append((video_task_id, img_data["scene_index"]))
            
            # Execute video generation
            phase3_results = await self.batch_processor.execute_batch()
            
            # Collect successful video URLs
            video_urls = []
            for video_task_id, scene_index in video_task_ids:
                video_result = phase3_results[video_task_id]
                if video_result["status"] == "completed":
                    video_urls.append(video_result["result"]["video_url"])
                else:
                    self.logger.warning(f"Video generation failed for scene {scene_index}", extra={
                        "workflow_id": workflow_id,
                        "scene_index": scene_index,
                        "error": video_result.get("error", "Unknown error")
                    })
            
            if not video_urls:
                raise Exception("No videos were generated successfully")
            
            self.logger.info(f"Generated {len(video_urls)} videos successfully", extra={
                "workflow_id": workflow_id,
                "video_count": len(video_urls)
            })
            
            # Clear batch processor for final phase
            self.batch_processor.clear()
            
            # Phase 4: Render final video
            render_task_id = f"{workflow_id}_render"
            self.batch_processor.add_task(
                task_id=render_task_id,
                task_type="render_final_video",
                params={
                    "video_urls": video_urls,
                    "audio_url": narration_result["result"]["audio_url"],
                    "bgm_url": bgm_url
                }
            )
            
            # Execute final rendering
            phase4_results = await self.batch_processor.execute_batch()
            
            render_result = phase4_results[render_task_id]
            if render_result["status"] != "completed":
                raise Exception(f"Final video rendering failed: {render_result.get('error', 'Unknown error')}")
            
            total_time = time.time() - start_time
            
            final_result = {
                "success": True,
                "workflow_id": workflow_id,
                "final_video_url": render_result["result"]["final_video_url"],
                "total_generation_time": round(total_time, 2),
                "scenes_processed": len(scenes),
                "images_generated": len(successful_images),
                "videos_generated": len(video_urls),
                "narration_duration": narration_result["result"].get("audio_duration", 0),
                "final_video_duration": render_result["result"].get("duration", 0),
                "phases": {
                    "story_generation": story_results,
                    "image_and_narration": phase2_results,
                    "video_generation": phase3_results,
                    "final_rendering": phase4_results
                }
            }
            
            self.logger.info("Complete shorts video generation finished successfully", extra={
                "workflow_id": workflow_id,
                "total_time": round(total_time, 2),
                "final_video_url": render_result["result"]["final_video_url"]
            })
            
            return final_result
            
        except Exception as e:
            total_time = time.time() - start_time
            self.logger.error(f"Shorts video generation failed: {str(e)}", extra={
                "workflow_id": workflow_id,
                "total_time": round(total_time, 2)
            }, exc_info=True)
            
            return {
                "success": False,
                "workflow_id": workflow_id,
                "error": str(e),
                "total_generation_time": round(total_time, 2)
            }
    
    async def _handle_story_generation(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle story scene generation."""
        return await self.story_tool.execute(params)
    
    async def _handle_image_generation(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle AI image generation."""
        return await self.image_tool.execute(params)
    
    async def _handle_video_generation(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle video generation from image."""
        return await self.video_tool.execute(params)
    
    async def _handle_narration_generation(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle narration generation."""
        return await self.narration_tool.execute(params)
    
    async def _handle_video_rendering(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Handle final video rendering."""
        return await self.renderer_tool.execute(params)
    
    def get_workflow_status(self) -> Dict[str, Any]:
        """Get current workflow status."""
        return self.batch_processor.get_batch_status()
    
    async def cancel_workflow(self) -> int:
        """Cancel current workflow."""
        return await self.batch_processor.cancel_all()