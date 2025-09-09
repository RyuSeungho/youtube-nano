"""
Google Gemini API client for story scene generation.
"""
import google.generativeai as genai
import json
import re
from typing import List
from src.domain.models import Scene
from src.infrastructure.config.settings import get_settings
from src.utils.exceptions import APIError
from src.utils.logger import get_logger


class GeminiClient:
    """Client for Google Gemini API."""
    
    def __init__(self):
        self.settings = get_settings()
        self.logger = get_logger(__name__)
        
        if self.settings.GOOGLE_API_KEY:
            genai.configure(api_key=self.settings.GOOGLE_API_KEY)
            self.model = genai.GenerativeModel('gemini-1.5-pro')
        else:
            self.logger.warning("Gemini API key not configured")
            self.model = None
    
    async def generate_scenes(self, story: str) -> List[Scene]:
        """Generate 6 scenes from a story."""
        if not self.model:
            raise APIError("Gemini API not configured - missing API key")
        
        try:
            self.logger.info("Generating scenes with Gemini", extra={"story_length": len(story)})
            
            prompt = self._create_scene_generation_prompt(story)
            
            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.7,
                    max_output_tokens=2048,
                )
            )
            
            if not response.text:
                raise APIError("Empty response from Gemini API")
            
            scenes = self._parse_response_to_scenes(response.text)
            
            self.logger.info(f"Successfully generated {len(scenes)} scenes",
                           extra={"scene_count": len(scenes)})
            
            return scenes
        
        except Exception as e:
            self.logger.error(f"Gemini API error: {str(e)}", exc_info=True)
            raise APIError(f"Gemini API error: {str(e)}")
    
    def _create_scene_generation_prompt(self, story: str) -> str:
        """Create prompt for scene generation."""
        return f"""
다음 스토리를 정확히 6개의 장면으로 나누어 YouTube 쇼츠 영상에 최적화된 형태로 변환해주세요.

스토리: {story}

다음 JSON 형식으로만 응답해주세요:
{{
  "scenes": [
    {{
      "scene_number": 1,
      "description": "첫 번째 장면에 대한 상세한 설명 (한글)",
      "prompt": "Detailed English prompt for AI image generation, cinematic, high quality, 4K",
      "caption": "화면에 표시될 한글 자막 (간결하고 이해하기 쉽게)"
    }},
    {{
      "scene_number": 2,
      "description": "두 번째 장면에 대한 상세한 설명 (한글)",
      "prompt": "Detailed English prompt for AI image generation, cinematic, high quality, 4K", 
      "caption": "화면에 표시될 한글 자막 (간결하고 이해하기 쉽게)"
    }},
    {{
      "scene_number": 3,
      "description": "세 번째 장면에 대한 상세한 설명 (한글)",
      "prompt": "Detailed English prompt for AI image generation, cinematic, high quality, 4K",
      "caption": "화면에 표시될 한글 자막 (간결하고 이해하기 쉽게)"
    }},
    {{
      "scene_number": 4,
      "description": "네 번째 장면에 대한 상세한 설명 (한글)",
      "prompt": "Detailed English prompt for AI image generation, cinematic, high quality, 4K",
      "caption": "화면에 표시될 한글 자막 (간결하고 이해하기 쉽게)"
    }},
    {{
      "scene_number": 5,
      "description": "다섯 번째 장면에 대한 상세한 설명 (한글)",
      "prompt": "Detailed English prompt for AI image generation, cinematic, high quality, 4K",
      "caption": "화면에 표시될 한글 자막 (간결하고 이해하기 쉽게)"
    }},
    {{
      "scene_number": 6,
      "description": "여섯 번째 장면에 대한 상세한 설명 (한글)",
      "prompt": "Detailed English prompt for AI image generation, cinematic, high quality, 4K",
      "caption": "화면에 표시될 한글 자막 (간결하고 이해하기 쉽게)"
    }}
  ]
}}

요구사항:
1. 각 장면은 3-5초 분량에 적합해야 함
2. prompt는 영어로 작성하고, 이미지 생성 AI가 이해할 수 있는 상세한 설명 포함
3. caption은 한글로 작성하고, 시청자가 이해하기 쉬운 짧은 문장
4. 전체적으로 흥미진진한 스토리 흐름 유지
5. 각 장면은 시각적으로 매력적이고 구체적인 내용 포함
6. 반드시 JSON 형식으로만 응답하고 다른 텍스트는 포함하지 말 것

JSON만 출력하세요:"""
    
    def _parse_response_to_scenes(self, response_text: str) -> List[Scene]:
        """Parse Gemini response to Scene objects."""
        try:
            # JSON 부분만 추출 (마크다운 코드 블록 제거)
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                json_text = json_match.group(0)
            else:
                json_text = response_text
            
            # JSON 파싱
            data = json.loads(json_text)
            
            if "scenes" not in data:
                raise APIError("Invalid response format: missing 'scenes' field")
            
            scenes = []
            
            for i, scene_data in enumerate(data["scenes"]):
                # 필수 필드 검증
                required_fields = ["description", "prompt", "caption"]
                for field in required_fields:
                    if field not in scene_data:
                        raise APIError(f"Missing required field '{field}' in scene {i+1}")
                
                scene = Scene(
                    description=scene_data["description"].strip(),
                    prompt=scene_data["prompt"].strip(),
                    caption=scene_data["caption"].strip(),
                    scene_number=scene_data.get("scene_number", i + 1)
                )
                scenes.append(scene)
            
            # 정확히 6개 장면인지 확인
            if len(scenes) != 6:
                self.logger.warning(f"Expected 6 scenes but got {len(scenes)}")
                
                # 6개보다 적으면 부족한 장면 생성
                if len(scenes) < 6:
                    while len(scenes) < 6:
                        scene_num = len(scenes) + 1
                        scenes.append(Scene(
                            description=f"추가 장면 {scene_num}",
                            prompt=f"Additional scene {scene_num} for the story",
                            caption=f"장면 {scene_num}",
                            scene_number=scene_num
                        ))
                
                # 6개보다 많으면 처음 6개만 사용
                scenes = scenes[:6]
            
            # 장면 번호 재정렬
            for i, scene in enumerate(scenes):
                scene.scene_number = i + 1
            
            return scenes
        
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse JSON response: {response_text[:500]}...")
            raise APIError(f"Failed to parse Gemini response: {str(e)}")
        
        except KeyError as e:
            self.logger.error(f"Missing expected field in response: {str(e)}")
            raise APIError(f"Invalid response format: {str(e)}")
        
        except Exception as e:
            self.logger.error(f"Unexpected error parsing response: {str(e)}")
            raise APIError(f"Failed to process Gemini response: {str(e)}")