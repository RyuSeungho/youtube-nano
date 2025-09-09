"""
Domain models for the shorts video generation MCP server.
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import uuid
from datetime import datetime
from enum import Enum


class VideoStatus(Enum):
    """Video generation status enum."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress" 
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Scene:
    """Represents a single scene in a video story."""
    description: str
    prompt: str
    caption: str
    scene_number: int = 0
    image_url: Optional[str] = None
    video_url: Optional[str] = None
    duration: float = 5.0  # seconds
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert scene to dictionary."""
        return {
            "scene_number": self.scene_number,
            "description": self.description,
            "prompt": self.prompt,
            "caption": self.caption,
            "image_url": self.image_url,
            "video_url": self.video_url,
            "duration": self.duration
        }


@dataclass
class Story:
    """Represents a story that will be converted to video."""
    content: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.now)
    scenes: List[Scene] = field(default_factory=list)
    status: VideoStatus = VideoStatus.PENDING
    
    def add_scene(self, scene: Scene) -> None:
        """Add a scene to the story."""
        scene.scene_number = len(self.scenes) + 1
        self.scenes.append(scene)
    
    def get_total_duration(self) -> float:
        """Get total duration of all scenes."""
        return sum(scene.duration for scene in self.scenes)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert story to dictionary."""
        return {
            "id": self.id,
            "content": self.content,
            "created_at": self.created_at.isoformat(),
            "scenes": [scene.to_dict() for scene in self.scenes],
            "status": self.status.value,
            "total_duration": self.get_total_duration()
        }


@dataclass
class MediaAsset:
    """Represents a media asset (image, video, audio)."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    url: str = ""
    local_path: Optional[str] = None
    content_type: str = ""
    size_bytes: Optional[int] = None
    created_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert media asset to dictionary."""
        return {
            "id": self.id,
            "url": self.url,
            "local_path": self.local_path,
            "content_type": self.content_type,
            "size_bytes": self.size_bytes,
            "created_at": self.created_at.isoformat(),
            "metadata": self.metadata
        }


@dataclass
class VideoProject:
    """Represents a complete video generation project."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    story: Story = field(default_factory=lambda: Story(content=""))
    narration_audio: Optional[MediaAsset] = None
    background_music: Optional[MediaAsset] = None
    final_video: Optional[MediaAsset] = None
    status: VideoStatus = VideoStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    
    def mark_completed(self) -> None:
        """Mark the project as completed."""
        self.status = VideoStatus.COMPLETED
        self.completed_at = datetime.now()
    
    def mark_failed(self, error_message: str) -> None:
        """Mark the project as failed."""
        self.status = VideoStatus.FAILED
        self.error_message = error_message
        self.completed_at = datetime.now()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert video project to dictionary."""
        return {
            "id": self.id,
            "story": self.story.to_dict(),
            "narration_audio": self.narration_audio.to_dict() if self.narration_audio else None,
            "background_music": self.background_music.to_dict() if self.background_music else None,
            "final_video": self.final_video.to_dict() if self.final_video else None,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "error_message": self.error_message
        }