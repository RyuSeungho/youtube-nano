"""
Main MCP Server for shorts video generation.
"""
import asyncio
from typing import Any, Dict
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
import mcp.types as types
import json

from src.infrastructure.config.settings import get_settings
from src.utils.logger import get_logger
from src.utils.exceptions import ShortsVideoMCPError
from src.infrastructure.database.postgres_client import get_db_client, close_db_client


class ShortsVideoMCPServer:
    """MCP Server for generating shorts videos from stories."""
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = get_logger(__name__, self.settings.LOG_LEVEL)
        self.server = Server("shorts-video-generator")
        self.db_client = None
        self._register_tools()
        self.logger.info("ShortsVideoMCPServer initialized")
    
    def _register_tools(self):
        """Register all MCP tools."""
        
        @self.server.list_tools()
        async def handle_list_tools() -> list[types.Tool]:
            """List available tools."""
            try:
                tools = [
                    types.Tool(
                        name="generate_story_scenes", 
                        description="Generate 6 scenes from a story for shorts video creation",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "story": {
                                    "type": "string",
                                    "description": "The input story to convert into scenes"
                                }
                            },
                            "required": ["story"]
                        }
                    ),
                    types.Tool(
                        name="generate_ai_image", 
                        description="Generate an AI image from a text prompt",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "prompt": {
                                    "type": "string",
                                    "description": "The text prompt for image generation"
                                },
                                "aspect_ratio": {
                                    "type": "string", 
                                    "description": "Image aspect ratio (e.g., '9:16' for vertical)",
                                    "default": "9:16"
                                },
                                "prompt_suffix": {
                                    "type": "string",
                                    "description": "Additional prompt suffix for style",
                                    "default": ""
                                }
                            },
                            "required": ["prompt"]
                        }
                    ),
                    types.Tool(
                        name="generate_scene_images",
                        description="Generate 6 scene images for shorts video using reference image and FAL.ai nano-banana editing",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "reference_image_url": {
                                    "type": "string",
                                    "description": "URL of the reference image to use as base"
                                },
                                "scenes": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "description": {
                                                "type": "string",
                                                "description": "Description of the scene"
                                            }
                                        },
                                        "required": ["description"]
                                    },
                                    "description": "Array of 6 scene descriptions",
                                    "minItems": 6,
                                    "maxItems": 6
                                },
                                "base_style": {
                                    "type": "string",
                                    "description": "Base style to apply to all scenes",
                                    "default": "photorealistic, high quality"
                                }
                            },
                            "required": ["reference_image_url", "scenes"]
                        }
                    ),
                    types.Tool(
                        name="edit_ai_image",
                        description="Edit an existing AI image using a text prompt",
                        inputSchema={
                            "type": "object", 
                            "properties": {
                                "image_url": {
                                    "type": "string",
                                    "description": "URL of the image to edit"
                                },
                                "prompt": {
                                    "type": "string",
                                    "description": "Edit instruction prompt"
                                }
                            },
                            "required": ["image_url", "prompt"]
                        }
                    ),
                    types.Tool(
                        name="generate_video_from_image",
                        description="Generate a 5-10 second video from an image using Replicate Kling v2.1",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "image_url": {
                                    "type": "string",
                                    "description": "URL of the source image"
                                },
                                "prompt": {
                                    "type": "string",
                                    "description": "Video generation prompt (optional)",
                                    "default": ""
                                },
                                "negative_prompt": {
                                    "type": "string", 
                                    "description": "Negative prompt for video generation",
                                    "default": "blur, distort, low quality"
                                },
                                "mode": {
                                    "type": "string",
                                    "description": "Generation mode: 'standard' or 'pro'",
                                    "default": "standard",
                                    "enum": ["standard", "pro"]
                                },
                                "duration": {
                                    "type": "integer",
                                    "description": "Video duration in seconds: 5 or 10",
                                    "default": 5,
                                    "enum": [5, 10]
                                },
                                "end_image": {
                                    "type": "string",
                                    "description": "End image URL for 'pro' mode (optional)",
                                    "default": ""
                                }
                            },
                            "required": ["image_url"]
                        }
                    ),
                    types.Tool(
                        name="generate_narration",
                        description="Generate AI voice narration from text",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "text": {
                                    "type": "string",
                                    "description": "Text to convert to speech"
                                },
                                "voice": {
                                    "type": "string",
                                    "description": "Voice model to use",
                                    "default": "anna"
                                }
                            },
                            "required": ["text"]
                        }
                    ),
                    types.Tool(
                        name="render_final_video",
                        description="Render final shorts video with all components",
                        inputSchema={
                            "type": "object",
                            "properties": {
                                "video_urls": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "description": "List of scene video URLs"
                                },
                                "audio_url": {
                                    "type": "string", 
                                    "description": "Narration audio URL"
                                },
                                "bgm_url": {
                                    "type": "string",
                                    "description": "Background music URL (optional)",
                                    "default": ""
                                }
                            },
                            "required": ["video_urls", "audio_url"]
                        }
                    )
                ]
                self.logger.debug(f"Created {len(tools)} tools successfully") 
                return tools
            except Exception as e:
                self.logger.error(f"Error creating tools: {str(e)}", exc_info=True)
                return []
        
        @self.server.call_tool()
        async def call_tool(name: str, arguments: Dict[str, Any]) -> list[types.TextContent]:
            """Handle tool calls."""
            try:
                self.logger.info(f"Tool called: {name}", extra={"arguments": arguments})
                
                # Route to appropriate tool handler
                if name == "generate_story_scenes":
                    result = await self._handle_generate_story_scenes(arguments)
                elif name == "generate_ai_image":
                    result = await self._handle_generate_ai_image(arguments)
                elif name == "generate_scene_images":
                    result = await self._handle_generate_scene_images(arguments)
                elif name == "edit_ai_image":
                    result = await self._handle_edit_ai_image(arguments)
                elif name == "generate_video_from_image":
                    result = await self._handle_generate_video_from_image(arguments)
                elif name == "download_generated_video":
                    result = await self._handle_download_generated_video(arguments)
                elif name == "generate_narration":
                    result = await self._handle_generate_narration(arguments)
                elif name == "render_final_video":
                    result = await self._handle_render_final_video(arguments)
                else:
                    result = {"success": False, "error": f"Unknown tool: {name}"}
                
                self.logger.info(f"Tool {name} completed", extra={"success": result.get("success", False)})
                
                return [types.TextContent(
                    type="text",
                    text=json.dumps(result, indent=2)
                )]
                
            except Exception as e:
                error_msg = f"Error in tool {name}: {str(e)}"
                self.logger.error(error_msg, extra={"tool": name}, exc_info=True)
                
                return [types.TextContent(
                    type="text", 
                    text=json.dumps({
                        "success": False,
                        "error": error_msg,
                        "tool": name
                    }, indent=2)
                )]
    
    async def _handle_generate_story_scenes(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Handle story scene generation."""
        from src.mcp_server.tools.story_generator import StoryGeneratorTool
        
        try:
            story_tool = StoryGeneratorTool()
            result = await story_tool.execute(arguments)
            return result
        except Exception as e:
            self.logger.error(f"Error in story scene generation: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "tool": "generate_story_scenes"
            }
    
    async def _handle_generate_ai_image(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Handle AI image generation."""
        from src.mcp_server.tools.image_generator import ImageGeneratorTool
        
        try:
            image_tool = ImageGeneratorTool()
            result = await image_tool.execute(arguments)
            return result
        except Exception as e:
            self.logger.error(f"Error in AI image generation: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "tool": "generate_ai_image"
            }
    
    async def _handle_generate_scene_images(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Handle 6-scene image generation."""
        from src.mcp_server.tools.multi_image_generator import MultiImageGeneratorTool
        
        try:
            multi_image_tool = MultiImageGeneratorTool()
            result = await multi_image_tool.execute(arguments)
            return result
        except Exception as e:
            self.logger.error(f"Error in scene image generation: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "tool": "generate_scene_images"
            }
    
    async def _handle_edit_ai_image(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Handle AI image editing."""
        from src.mcp_server.tools.image_editor import ImageEditorTool
        
        try:
            image_editor = ImageEditorTool()
            result = await image_editor.execute(arguments)
            return result
        except Exception as e:
            self.logger.error(f"Error in AI image editing: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "tool": "edit_ai_image"
            }
    
    async def _handle_generate_video_from_image(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Handle video generation from image."""
        from src.mcp_server.tools.video_generator import VideoGeneratorTool
        
        try:
            video_tool = VideoGeneratorTool()
            result = await video_tool.execute(arguments)
            return result
        except Exception as e:
            self.logger.error(f"Error in video generation: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "tool": "generate_video_from_image"
            }
    
    async def _handle_download_generated_video(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Handle video download (placeholder)."""
        # TODO: Implement in Phase 4
        return {
            "success": False,
            "error": "Tool not yet implemented",
            "message": "Video download will be implemented in Phase 4"
        }
    
    async def _handle_generate_narration(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Handle narration generation."""
        from src.mcp_server.tools.narration_generator import NarrationGeneratorTool
        
        try:
            narration_tool = NarrationGeneratorTool()
            result = await narration_tool.execute(arguments)
            return result
        except Exception as e:
            self.logger.error(f"Error in narration generation: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "tool": "generate_narration"
            }
    
    async def _handle_render_final_video(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Handle final video rendering."""
        from src.mcp_server.tools.video_renderer import VideoRendererTool
        
        try:
            renderer_tool = VideoRendererTool()
            result = await renderer_tool.execute(arguments)
            return result
        except Exception as e:
            self.logger.error(f"Error in final video rendering: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "tool": "render_final_video"
            }
    
    async def run(self):
        """Run the MCP server."""
        self.logger.info("Starting MCP server on stdio")
        
        try:
            # Initialize database connection (optional - server works without it)
            self.db_client = await get_db_client()
            if self.db_client:
                self.logger.info("Database initialized successfully")
            else:
                self.logger.info("Server running without database (standalone mode)")
            
            async with stdio_server() as (read_stream, write_stream):
                await self.server.run(
                    read_stream,
                    write_stream,
                    self.server.create_initialization_options()
                )
        finally:
            # Cleanup database connection
            try:
                await close_db_client()
                self.logger.info("Database connection closed")
            except Exception as e:
                self.logger.debug(f"Database cleanup error (ignored): {e}")


async def main():
    """Main entry point."""
    server = ShortsVideoMCPServer()
    await server.run()


if __name__ == "__main__":
    asyncio.run(main())