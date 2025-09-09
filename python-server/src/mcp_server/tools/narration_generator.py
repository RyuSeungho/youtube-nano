"""
Narration generator tool for creating AI voice narration using ElevenLabs.
"""
import time
from typing import Dict, Any, Optional
from src.infrastructure.api_clients.elevenlabs_client import ElevenLabsClient
from src.infrastructure.storage.s3_storage import S3Storage
from src.domain.models import MediaAsset
from src.utils.logger import get_logger
from src.utils.exceptions import NarrationGenerationError, APIError, StorageError
from src.utils.performance import async_measure_execution_time


class NarrationGeneratorTool:
    """Tool for generating AI voice narration using ElevenLabs."""
    
    def __init__(self, elevenlabs_client: Optional[ElevenLabsClient] = None, s3_storage: Optional[S3Storage] = None):
        self.elevenlabs_client = elevenlabs_client or ElevenLabsClient()
        self.s3_storage = s3_storage or S3Storage()
        self.logger = get_logger(__name__)
        self.name = "generate_narration"
        self.description = "Generate AI voice narration from text using ElevenLabs"
    
    @async_measure_execution_time
    async def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute AI voice narration generation."""
        start_time = time.time()
        
        try:
            self.logger.info("Starting AI narration generation", extra={"params": params})
            
            # Validate input parameters
            self._validate_params(params)
            
            text = params["text"]
            voice = params.get("voice", "anna")
            quality = params.get("quality", "standard")
            
            # Detect language
            language = self.elevenlabs_client.detect_language(text)
            
            # Generate speech
            speech_result = self.elevenlabs_client.generate_speech(
                text=text,
                voice=voice,
                quality=quality
            )
            
            audio_id = speech_result["audio_id"]
            audio_base64 = speech_result["audio_data"]
            audio_duration = speech_result["duration"]
            
            if not audio_base64:
                raise NarrationGenerationError("No audio data received from ElevenLabs")
            
            # Upload to S3
            s3_key = f"narration/{audio_id}.mp3"
            final_url = self.s3_storage.upload_base64_audio(audio_base64, s3_key)
            
            generation_time = time.time() - start_time
            
            # Create media asset
            media_asset = MediaAsset(
                id=audio_id,
                url=final_url,
                content_type="audio/mpeg",
                metadata={
                    "text": text,
                    "voice": voice,
                    "quality": quality,
                    "language": language,
                    "duration": audio_duration,
                    "generation_time": round(generation_time, 2),
                    "generator": "elevenlabs",
                    "text_length": len(text),
                    "word_count": len(text.split())
                }
            )
            
            self.logger.info("Successfully generated and uploaded narration", extra={
                "narration_id": audio_id,
                "final_url": final_url,
                "generation_time": round(generation_time, 2),
                "audio_duration": audio_duration,
                "text_length": len(text),
                "voice": voice,
                "language": language
            })
            
            return {
                "success": True,
                "audio_url": final_url,
                "narration_id": audio_id,
                "generation_time": round(generation_time, 2),
                "text": text,
                "voice": voice,
                "quality": quality,
                "language": language,
                "audio_duration": audio_duration,
                "text_length": len(text),
                "word_count": len(text.split()),
                "media_asset": media_asset.to_dict()
            }
        
        except NarrationGenerationError as e:
            generation_time = time.time() - start_time
            self.logger.error(f"Narration generation failed: {str(e)}", extra={
                "generation_time": round(generation_time, 2),
                "text_length": len(params.get("text", "")),
                "voice": params.get("voice", "")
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
            self.logger.error(f"Unexpected error in narration generation: {str(e)}", extra={
                "generation_time": round(generation_time, 2)
            }, exc_info=True)
            return {"success": False, "error": "Internal server error"}
    
    def _validate_params(self, params: Dict[str, Any]) -> None:
        """Validate input parameters."""
        if not params.get("text"):
            raise NarrationGenerationError("Text is required")
        
        text = params["text"].strip()
        voice = params.get("voice", "anna")
        quality = params.get("quality", "standard")
        
        self._validate_text(text)
        self._validate_voice(voice)
        self._validate_quality(quality)
    
    def _validate_text(self, text: str) -> None:
        """Validate text for narration generation."""
        if not text or not text.strip():
            raise NarrationGenerationError("Text cannot be empty")
        
        if len(text) > 5000:
            raise NarrationGenerationError("Text is too long (maximum 5000 characters)")
        
        # Check for potentially problematic content
        prohibited_terms = [
            "nsfw", "explicit", "gore", "violence", "hate",
            "discrimination", "harassment", "abuse"
        ]
        text_lower = text.lower()
        
        for term in prohibited_terms:
            if term in text_lower:
                raise NarrationGenerationError(f"Text contains prohibited content: {term}")
        
        # Validate using ElevenLabs client
        if not self.elevenlabs_client.validate_text(text):
            raise NarrationGenerationError("Text failed validation checks")
    
    def _validate_voice(self, voice: str) -> None:
        """Validate voice selection."""
        if not voice or not voice.strip():
            raise NarrationGenerationError("Voice cannot be empty")
        
        if not self.elevenlabs_client.validate_voice(voice):
            available_voices = list(self.elevenlabs_client.voice_ids.keys())
            raise NarrationGenerationError(f"Invalid voice: {voice}. Available voices: {', '.join(available_voices)}")
    
    def _validate_quality(self, quality: str) -> None:
        """Validate quality setting."""
        valid_qualities = ["standard", "high"]
        if quality not in valid_qualities:
            raise NarrationGenerationError(f"Invalid quality: {quality}. Valid options: {', '.join(valid_qualities)}")
    
    def estimate_narration_duration(self, text: str) -> float:
        """Estimate narration duration based on text length."""
        return self.elevenlabs_client.estimate_audio_duration(text)
    
    def get_available_voices(self) -> list:
        """Get list of available voices."""
        return list(self.elevenlabs_client.voice_ids.keys())
    
    def get_supported_languages(self) -> list:
        """Get list of supported languages."""
        return ["en", "ko", "auto"]  # English, Korean, Auto-detect
    
    def get_supported_quality_levels(self) -> list:
        """Get list of supported quality levels."""
        return self.elevenlabs_client.get_supported_quality_levels()
    
    def get_voice_info(self, voice: str) -> Dict[str, Any]:
        """Get information about a specific voice."""
        voice_mapping = {
            "anna": {"gender": "female", "style": "warm", "language": "multi"},
            "alloy": {"gender": "neutral", "style": "balanced", "language": "multi"},
            "echo": {"gender": "male", "style": "deep", "language": "multi"},
            "nova": {"gender": "female", "style": "professional", "language": "multi"},
            "shimmer": {"gender": "female", "style": "energetic", "language": "multi"},
            "onyx": {"gender": "male", "style": "strong", "language": "multi"}
        }
        
        return voice_mapping.get(voice, {"gender": "unknown", "style": "unknown", "language": "multi"})