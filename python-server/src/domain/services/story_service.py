"""
Business logic service for story processing.
"""
from typing import List
from src.domain.models import Story, Scene
from src.infrastructure.api_clients.gemini_client import GeminiClient
from src.utils.logger import get_logger
from src.utils.exceptions import StoryGenerationError


class StoryService:
    """Service for story-related business operations."""
    
    def __init__(self, gemini_client: GeminiClient = None):
        self.gemini_client = gemini_client or GeminiClient()
        self.logger = get_logger(__name__)
    
    async def generate_scenes(self, story: Story) -> List[Scene]:
        """Generate scenes from a story."""
        if not story.content or not story.content.strip():
            raise StoryGenerationError("Story content cannot be empty")
        
        try:
            self.logger.info(f"Generating scenes for story: {story.id}", 
                           extra={"story_id": story.id, "content_length": len(story.content)})
            
            # Generate scenes using Gemini API
            scenes = await self.gemini_client.generate_scenes(story.content)
            
            # Add scenes to story
            for scene in scenes:
                story.add_scene(scene)
            
            self.logger.info(f"Successfully generated {len(scenes)} scenes", 
                           extra={"story_id": story.id, "scene_count": len(scenes)})
            
            return scenes
        
        except Exception as e:
            self.logger.error(f"Failed to generate scenes for story {story.id}: {str(e)}", 
                            extra={"story_id": story.id}, exc_info=True)
            raise StoryGenerationError(f"Scene generation failed: {str(e)}")
    
    def validate_story_content(self, content: str) -> None:
        """Validate story content requirements."""
        if not content or not content.strip():
            raise StoryGenerationError("Story content is required")
        
        content = content.strip()
        
        if len(content) < 10:
            raise StoryGenerationError("Story must be at least 10 characters long")
        
        if len(content) > 5000:
            raise StoryGenerationError("Story must be less than 5000 characters long")
        
        # Check for potentially problematic content
        if content.lower().count('sex') > 2 or content.lower().count('violence') > 3:
            raise StoryGenerationError("Story content may not be suitable for video generation")
    
    async def create_story_with_scenes(self, content: str) -> Story:
        """Create a complete story with generated scenes."""
        # Validate content first
        self.validate_story_content(content)
        
        # Create story object
        story = Story(content=content.strip())
        
        # Generate scenes
        await self.generate_scenes(story)
        
        return story