"""
ElevenLabs client for AI voice narration generation.
"""
import requests
import base64
import time
import re
from typing import Dict, Any, Optional
from src.infrastructure.config.settings import get_settings
from src.utils.exceptions import APIError
from src.utils.logger import get_logger


class ElevenLabsClient:
    """Client for ElevenLabs AI voice generation."""
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = get_logger(__name__)
        
        # ElevenLabs API endpoints
        self.base_url = "https://api.elevenlabs.io/v1"
        self.text_to_speech_url = f"{self.base_url}/text-to-speech"
        self.voices_url = f"{self.base_url}/voices"
        
        # API key from settings
        self.api_key = self.settings.ELEVENLABS_API_KEY
        
        self.headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Voice mapping
        self.voice_ids = {
            "anna": "EXAVITQu4vr4xnSDxMaL",  # Anna - female, warm
            "alloy": "21m00Tcm4TlvDq8ikWAM",  # Alloy - neutral, balanced
            "echo": "TxGEqnHWrfWFTfGW9XjX",   # Echo - male, deep
            "nova": "pNInz6obpgDQGcFmaJgB",   # Nova - female, professional
            "shimmer": "AZnzlk1XvdvUeBnXmlld", # Shimmer - female, energetic
            "onyx": "Yko7PKHZNXotIFUBG7I9"    # Onyx - male, strong
        }
        
        if not self.api_key:
            self.logger.warning("ElevenLabs API key not configured")
    
    def generate_speech(self, text: str, voice: str = "anna", quality: str = "standard") -> Dict[str, Any]:
        """Generate speech from text using ElevenLabs."""
        if not self.api_key:
            raise APIError("ElevenLabs API key not configured")
        
        try:
            self.logger.info("Generating speech with ElevenLabs", extra={
                "text_length": len(text),
                "voice": voice,
                "quality": quality
            })
            
            # Get voice ID
            voice_id = self.voice_ids.get(voice)
            if not voice_id:
                raise APIError(f"Invalid voice: {voice}")
            
            # Prepare request
            url = f"{self.text_to_speech_url}/{voice_id}"
            
            # Quality settings
            quality_settings = {
                "standard": {
                    "stability": 0.5,
                    "similarity_boost": 0.8,
                    "style": 0.0,
                    "use_speaker_boost": True
                },
                "high": {
                    "stability": 0.7,
                    "similarity_boost": 0.9,
                    "style": 0.2,
                    "use_speaker_boost": True
                }
            }
            
            settings = quality_settings.get(quality, quality_settings["standard"])
            
            payload = {
                "text": text,
                "model_id": "eleven_multilingual_v2",  # Supports multiple languages
                "voice_settings": settings
            }
            
            start_time = time.time()
            
            response = requests.post(
                url,
                headers=self.headers,
                json=payload,
                timeout=self.settings.API_TIMEOUT
            )
            
            generation_time = time.time() - start_time
            
            if response.status_code == 401:
                raise APIError("ElevenLabs authentication failed. Check API key.")
            elif response.status_code == 400:
                raise APIError(f"ElevenLabs bad request: {response.text}")
            elif response.status_code == 429:
                raise APIError("ElevenLabs rate limit exceeded. Please wait and try again.")
            elif response.status_code == 422:
                raise APIError(f"ElevenLabs validation error: {response.text}")
            
            response.raise_for_status()
            
            # Response is audio binary data
            audio_data = response.content
            
            # Convert to base64 for storage
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            
            # Estimate duration (rough calculation: ~150 words per minute)
            word_count = len(text.split())
            estimated_duration = (word_count / 150) * 60  # Convert to seconds
            
            # Generate audio ID for tracking
            audio_id = self._generate_audio_id()
            
            self.logger.info("Successfully generated speech with ElevenLabs", extra={
                "audio_id": audio_id,
                "generation_time": round(generation_time, 2),
                "audio_size": len(audio_data),
                "estimated_duration": round(estimated_duration, 1),
                "voice": voice,
                "quality": quality
            })
            
            return {
                "audio_id": audio_id,
                "audio_data": audio_base64,
                "format": "mp3",
                "duration": round(estimated_duration, 1),
                "quality": quality,
                "voice": voice,
                "generation_time": round(generation_time, 2)
            }
        
        except requests.Timeout:
            error_msg = f"ElevenLabs timeout after {self.settings.API_TIMEOUT}s"
            self.logger.error(error_msg)
            raise APIError(error_msg)
        
        except requests.RequestException as e:
            error_msg = f"ElevenLabs request failed: {str(e)}"
            self.logger.error(error_msg, extra={
                "status_code": getattr(e.response, 'status_code', None)
            })
            raise APIError(error_msg)
        
        except Exception as e:
            error_msg = f"Unexpected error in ElevenLabs call: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            raise APIError(error_msg)
    
    def _generate_audio_id(self) -> str:
        """Generate a unique audio ID for tracking."""
        import uuid
        return str(uuid.uuid4())
    
    def get_available_voices(self) -> Dict[str, Any]:
        """Get list of available voices from ElevenLabs."""
        if not self.api_key:
            raise APIError("ElevenLabs API key not configured")
        
        try:
            response = requests.get(
                self.voices_url,
                headers=self.headers,
                timeout=self.settings.API_TIMEOUT
            )
            
            response.raise_for_status()
            voices_data = response.json()
            
            # Return simplified voice mapping
            return {
                name: {
                    "id": voice_id,
                    "description": f"Voice: {name}",
                    "language": "multi"
                }
                for name, voice_id in self.voice_ids.items()
            }
        
        except Exception as e:
            self.logger.error(f"Failed to get voices: {str(e)}")
            # Return default voices if API call fails
            return {
                name: {
                    "id": voice_id,
                    "description": f"Voice: {name}",
                    "language": "multi"
                }
                for name, voice_id in self.voice_ids.items()
            }
    
    def validate_text(self, text: str) -> bool:
        """Validate text for speech generation."""
        if not text or not text.strip():
            return False
        
        if len(text) > 5000:  # ElevenLabs character limit
            return False
        
        # Check for prohibited content
        prohibited_terms = [
            "nsfw", "explicit", "gore", "violence", "hate",
            "discrimination", "harassment", "abuse"
        ]
        text_lower = text.lower()
        
        for term in prohibited_terms:
            if term in text_lower:
                return False
        
        return True
    
    def validate_voice(self, voice: str) -> bool:
        """Validate voice selection."""
        return voice in self.voice_ids
    
    def detect_language(self, text: str) -> str:
        """Detect primary language of the text."""
        # Simple language detection based on character patterns
        korean_pattern = re.compile(r'[가-힣]')
        english_pattern = re.compile(r'[a-zA-Z]')
        
        korean_chars = len(korean_pattern.findall(text))
        english_chars = len(english_pattern.findall(text))
        
        if korean_chars > english_chars:
            return "ko"  # Korean
        elif english_chars > 0:
            return "en"  # English
        else:
            return "auto"  # Auto-detect
    
    def estimate_generation_time(self, text: str) -> float:
        """Estimate speech generation time based on text length."""
        base_time = 3.0  # Base time in seconds
        
        # Factor in text length (roughly 1 second per 100 characters)
        length_factor = len(text) / 100
        
        estimated_time = base_time + length_factor
        return round(estimated_time, 1)
    
    def estimate_audio_duration(self, text: str) -> float:
        """Estimate audio duration based on text length."""
        # Average speaking rate: ~150 words per minute
        word_count = len(text.split())
        duration = (word_count / 150) * 60  # Convert to seconds
        return round(duration, 1)
    
    def get_supported_formats(self) -> list:
        """Get list of supported audio formats."""
        return ["mp3", "wav", "ogg"]
    
    def get_supported_quality_levels(self) -> list:
        """Get list of supported quality levels."""
        return ["standard", "high"]