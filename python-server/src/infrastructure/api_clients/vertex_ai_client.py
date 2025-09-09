"""
Google Vertex AI client for image editing with Imagen model.
"""
import requests
import base64
import time
from typing import Dict, Any
from src.infrastructure.config.settings import get_settings
from src.utils.exceptions import APIError
from src.utils.logger import get_logger


class VertexAIClient:
    """Client for Google Vertex AI Imagen model for image editing."""
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = get_logger(__name__)
        
        self.project_id = self.settings.GOOGLE_PROJECT_ID
        self.location = "us-central1"
        self.model = "imagen-3.0-capability-001"
        self.base_url = f"{self.settings.VERTEX_AI_BASE_URL}/projects/{self.project_id}/locations/{self.location}/publishers/google/models/{self.model}:predict"
        
        # OAuth2 credentials should be handled by Google Cloud SDK
        # or service account key in production
        self.headers = {
            "Content-Type": "application/json"
        }
        
        if not self.project_id:
            self.logger.warning("Google project ID not configured")
    
    def edit_image(self, image_url: str, prompt: str) -> Dict[str, Any]:
        """Edit an image using Vertex AI Imagen model."""
        if not self.project_id:
            raise APIError("Google project ID not configured")
        
        try:
            self.logger.info("Editing image with Vertex AI", extra={
                "image_url": image_url[:100],  # Truncate for logging
                "prompt_length": len(prompt)
            })
            
            # Download and convert image to base64
            image_base64 = self._download_and_encode_image(image_url)
            
            payload = {
                "instances": [
                    {
                        "prompt": prompt,
                        "image": {
                            "bytesBase64Encoded": image_base64
                        }
                    }
                ],
                "parameters": {
                    "sampleCount": 1,
                    "aspectRatio": "1:1",  # Maintain aspect ratio
                    "safetyFilterLevel": "block_some",
                    "personGeneration": "allow_adult"
                }
            }
            
            start_time = time.time()
            
            # For testing purposes, we'll use a mock OAuth2 token
            # In production, this should use proper OAuth2 authentication
            auth_headers = self.headers.copy()
            if hasattr(self.settings, 'GOOGLE_OAUTH_TOKEN') and self.settings.GOOGLE_OAUTH_TOKEN:
                auth_headers["Authorization"] = f"Bearer {self.settings.GOOGLE_OAUTH_TOKEN}"
            
            response = requests.post(
                self.base_url,
                headers=auth_headers,
                json=payload,
                timeout=self.settings.API_TIMEOUT
            )
            
            edit_time = time.time() - start_time
            
            if response.status_code == 401:
                raise APIError("Vertex AI authentication failed. Check OAuth2 credentials.")
            
            response.raise_for_status()
            result = response.json()
            
            # Extract response ID for tracking
            response_id = self._generate_response_id()
            
            self.logger.info("Successfully edited image with Vertex AI", extra={
                "response_id": response_id,
                "edit_time": round(edit_time, 2),
                "status_code": response.status_code
            })
            
            # Add response ID to result for tracking
            result["responseId"] = response_id
            
            return result
        
        except requests.Timeout:
            error_msg = f"Vertex AI timeout after {self.settings.API_TIMEOUT}s"
            self.logger.error(error_msg)
            raise APIError(error_msg)
        
        except requests.RequestException as e:
            error_msg = f"Vertex AI request failed: {str(e)}"
            self.logger.error(error_msg, extra={"status_code": getattr(e.response, 'status_code', None)})
            raise APIError(error_msg)
        
        except Exception as e:
            error_msg = f"Unexpected error in Vertex AI call: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            raise APIError(error_msg)
    
    def _download_and_encode_image(self, image_url: str) -> str:
        """Download image from URL and encode as base64."""
        try:
            response = requests.get(image_url, timeout=30)
            response.raise_for_status()
            
            # Encode to base64
            image_base64 = base64.b64encode(response.content).decode('utf-8')
            
            self.logger.debug("Successfully downloaded and encoded image", extra={
                "image_size": len(response.content),
                "base64_size": len(image_base64)
            })
            
            return image_base64
        
        except requests.RequestException as e:
            error_msg = f"Failed to download image from URL: {str(e)}"
            self.logger.error(error_msg, extra={"image_url": image_url})
            raise APIError(error_msg)
    
    def _generate_response_id(self) -> str:
        """Generate a unique response ID for tracking."""
        import uuid
        return str(uuid.uuid4())
    
    def extract_edited_image_data(self, response: Dict[str, Any]) -> str:
        """Extract base64 image data from Vertex AI response."""
        try:
            predictions = response.get("predictions", [])
            if not predictions:
                raise APIError("No predictions in Vertex AI response")
            
            candidates = predictions[0].get("candidates", [])
            if not candidates:
                raise APIError("No candidates in Vertex AI response")
            
            content = candidates[0].get("content", {})
            parts = content.get("parts", [])
            
            # Find the part with inlineData
            for part in parts:
                if "inlineData" in part:
                    data = part["inlineData"].get("data")
                    if data:
                        return data
            
            raise APIError("No image data found in Vertex AI response")
        
        except (KeyError, IndexError) as e:
            error_msg = f"Invalid Vertex AI response format: {str(e)}"
            self.logger.error(error_msg, extra={"response_keys": list(response.keys())})
            raise APIError(error_msg)
    
    def validate_edit_prompt(self, prompt: str) -> bool:
        """Validate that the edit prompt is appropriate."""
        if not prompt or not prompt.strip():
            return False
        
        if len(prompt) > 500:
            return False
        
        # Check for prohibited content
        prohibited_terms = ["nsfw", "nude", "explicit", "gore", "violence"]
        prompt_lower = prompt.lower()
        
        for term in prohibited_terms:
            if term in prompt_lower:
                return False
        
        return True
    
    def estimate_edit_time(self, prompt: str, image_url: str) -> float:
        """Estimate image editing time."""
        base_time = 20.0  # Base time in seconds
        
        # Factor in prompt complexity
        complexity_factor = min(len(prompt) / 100, 1.5)  # Max 1.5x for complex prompts
        
        estimated_time = base_time * (1 + complexity_factor * 0.3)
        return round(estimated_time, 1)