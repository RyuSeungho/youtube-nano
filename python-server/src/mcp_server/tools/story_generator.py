"""
Story generator tool for converting stories into video scenes.
"""
from typing import Dict, Any, List, Optional
from src.infrastructure.api_clients.gemini_client import GeminiClient
from src.domain.services.story_service import StoryService
from src.domain.models import Story, Scene
from src.utils.logger import get_logger
from src.utils.exceptions import StoryGenerationError
from src.utils.performance import async_measure_execution_time


class StoryGeneratorTool:
    """Tool for generating 6 scenes from a story for shorts video creation."""
    
    def __init__(self, story_service: Optional[StoryService] = None):
        self.story_service = story_service or StoryService()
        self.logger = get_logger(__name__)
        self.name = "generate_story_scenes"
        self.description = "Generate 6 scenes from a story for shorts video creation"
    
    @async_measure_execution_time
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute story scene generation."""
        try:
            self.logger.info("Starting story scene generation", extra={"params": params})
            
            # Validate input parameters
            self._validate_params(params)
            
            story_text = params["story"]
            
            # Use story service to create story with scenes
            story = await self.story_service.create_story_with_scenes(story_text)
            
            self.logger.info(f"Successfully generated {len(story.scenes)} scenes from story", 
                           extra={"story_id": story.id, "scene_count": len(story.scenes)})
            
            return {
                "success": True,
                "scenes": [scene.to_dict() for scene in story.scenes],
                "story_id": story.id,
                "total_duration": story.get_total_duration()
            }
        
        except StoryGenerationError as e:
            self.logger.error(f"Story generation failed: {str(e)}", 
                            extra={"story_length": len(params.get("story", ""))})
            return {"success": False, "error": str(e)}
        
        except Exception as e:
            self.logger.error(f"Unexpected error in story generation: {str(e)}", exc_info=True)
            return {"success": False, "error": "Internal server error"}
    
    def _validate_params(self, params: Dict[str, Any]) -> None:
        """Validate input parameters."""
        if not params.get("story"):
            raise StoryGenerationError("Story content is required")
        
        # Delegate detailed validation to story service
        self.story_service.validate_story_content(params["story"])