"""
Custom exceptions for the MCP server.
"""


class ShortsVideoMCPError(Exception):
    """Base exception for all MCP server errors."""
    pass


class StoryGenerationError(ShortsVideoMCPError):
    """Raised when story generation fails."""
    pass


class ImageGenerationError(ShortsVideoMCPError):
    """Raised when image generation fails."""
    pass


class VideoGenerationError(ShortsVideoMCPError):
    """Raised when video generation fails."""
    pass


class AudioGenerationError(ShortsVideoMCPError):
    """Raised when audio/narration generation fails."""
    pass


class APIError(ShortsVideoMCPError):
    """Raised when external API calls fail."""
    pass


class StorageError(ShortsVideoMCPError):
    """Raised when storage operations fail."""
    pass


class ConfigurationError(ShortsVideoMCPError):
    """Raised when configuration is invalid."""
    pass


class ValidationError(ShortsVideoMCPError):
    """Raised when input validation fails."""
    pass


class NarrationGenerationError(ShortsVideoMCPError):
    """Exception for narration generation errors."""
    pass


class VideoRenderingError(ShortsVideoMCPError):
    """Exception for video rendering errors."""
    pass