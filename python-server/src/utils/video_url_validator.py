"""
Video URL validation utilities based on successful image URL validation patterns.
"""
import re
from typing import Optional
from src.utils.logger import get_logger

logger = get_logger(__name__)


def is_valid_video_url(url: str, allow_localhost: bool = True, strict_extension_check: bool = False) -> bool:
    """
    Validate video URL with flexible rules for various sources.
    Based on successful image URL validation logic.
    
    Args:
        url: URL to validate
        allow_localhost: Whether to allow localhost URLs for development
        strict_extension_check: Whether to strictly require video file extensions
        
    Returns:
        bool: True if URL appears valid for video access
    """
    if not url or not url.strip():
        return False
    
    url = url.strip()
    
    # Common video URL patterns that should be accepted:
    # 1. Standard URLs with video extensions: https://example.com/video.mp4
    # 2. CDN URLs with query params: https://cdn.example.com/video.mp4?w=500&h=300
    # 3. API endpoints returning videos: https://api.example.com/v1/videos/abc123
    # 4. S3/CloudFront URLs: https://bucket.s3.amazonaws.com/path/to/video.mp4
    # 5. FAL CDN URLs: https://fal-cdn.batuhan-941.workers.dev/files/zebra/video.mp4
    
    # Basic URL structure validation
    url_patterns = [
        # Standard HTTP/HTTPS URLs with enhanced domain support
        re.compile(
            r'^https?://'  # protocol
            r'(?:'
                r'(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,}\.?'  # domain
                r'|'
                r'localhost'  # localhost
                r'|'
                r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}'  # IP address
                r'|'
                r'[A-Z0-9-]+\.workers\.dev'  # Cloudflare Workers
                r'|'
                r'[A-Z0-9-]+\.[A-Z0-9-]+\.workers\.dev'  # Multi-level workers
            r')'
            r'(?::\d+)?'  # optional port
            r'(?:/[^?\s]*)?'  # path
            r'(?:\?[^#\s]*)?'  # query string
            r'(?:#[^\s]*)?'  # fragment
            r'$', 
            re.IGNORECASE
        )
    ]
    
    # Check if URL matches basic patterns
    url_valid = any(pattern.match(url) for pattern in url_patterns)
    if not url_valid:
        logger.debug(f"Video URL failed basic validation: {url[:100]}")
        return False
    
    # If localhost is not allowed, reject localhost URLs
    if not allow_localhost and ('localhost' in url.lower() or '127.0.0.1' in url):
        logger.debug(f"Localhost video URL rejected: {url[:100]}")
        return False
    
    # Extension and content type checks
    if not strict_extension_check:
        # Flexible approach - accept various URL formats
        return _validate_flexible_video_url(url)
    else:
        # Strict approach - require video file extensions
        return _validate_strict_video_url(url)


def _validate_flexible_video_url(url: str) -> bool:
    """
    Flexible validation that accepts various video URL formats including:
    - URLs with video extensions
    - API endpoints that return videos
    - CDN URLs with transformations
    - Cloud storage URLs
    """
    url_lower = url.lower()
    
    # Common video file extensions
    video_extensions = ['.mp4', '.avi', '.mov', '.mkv', '.webm', '.flv', '.wmv', '.m4v', '.3gp']
    
    # Check for explicit video extensions
    has_video_extension = any(ext in url_lower for ext in video_extensions)
    
    # Check for video-related path patterns
    video_path_patterns = [
        r'/videos?/',
        r'/vid/',
        r'/media/',
        r'/assets/',
        r'/uploads?/',
        r'/clips?/',
        r'/movies?/',
        r'/films?/',
        r'/streams?/',
        r'/content/',
    ]
    
    has_video_path = any(re.search(pattern, url_lower) for pattern in video_path_patterns)
    
    # Check for known video service domains (Ultra 확장된 목록)
    video_service_domains = [
        # AWS Services
        'amazonaws.com',  # S3
        'cloudfront.net',  # CloudFront 
        's3.amazonaws.com',  # Direct S3
        '.s3.',           # S3 regional
        
        # Google Services  
        'googleapis.com',  # Google Video API
        'googleusercontent.com',  # Google User Content
        'gstatic.com',    # Google Static
        
        # AI Video Services - 핵심!
        'replicate.com',   # Replicate
        'replicate.delivery',  # Replicate CDN
        'fal.ai',         # FAL.ai
        'fal-cdn.',       # FAL CDN - 추가!
        'workers.dev',    # Cloudflare Workers - 핵심!
        'runwayml.com',   # Runway ML
        'stability.ai',   # Stability AI
        'openai.com',     # OpenAI
        
        # CDN Services
        'cloudfront.net', # AWS CloudFront
        'fastly.com',     # Fastly CDN
        'jsdelivr.net',   # jsDelivr CDN
        'unpkg.com',      # unpkg CDN
        'cdnjs.com',      # cdnjs
        'maxcdn.com',     # MaxCDN
        'keycdn.com',     # KeyCDN
        'cdn.',           # Generic CDN pattern
        '.cdn.',          # CDN subdomain pattern
        
        # Video Hosting Services
        'youtube.com',    # YouTube
        'vimeo.com',      # Vimeo
        'dailymotion.com', # Dailymotion
        'twitch.tv',      # Twitch
        'wistia.com',     # Wistia
        'brightcove.com', # Brightcove
        'kaltura.com',    # Kaltura
        'vidyard.com',    # Vidyard
        
        # Cloud Storage
        'dropbox.com',    # Dropbox
        'drive.google.com', # Google Drive
        'onedrive.com',   # OneDrive
        'box.com',        # Box
        
        # Specific Video Domains from Common APIs
        'replicate.delivery', # Replicate CDN
        'fal.media',      # FAL.ai media
        'openaiusercontent.com', # OpenAI content
    ]
    
    has_video_service = any(domain in url_lower for domain in video_service_domains)
    
    # Check for query parameters that suggest video processing
    video_query_params = [
        'w=', 'h=', 'width=', 'height=', 'resize=', 'crop=', 'format=', 'quality=',
        'size=', 'scale=', 'fit=', 'fill=', 'transform=', 'filter=', 'blur=',
        'brightness=', 'contrast=', 'rotate=', 'flip=', 'background=', 'overlay=',
        'watermark=', 'dpr=', 'auto=', 'fm=', 'q=', 'cs=', 'bg=', 'border=',
        'bitrate=', 'fps=', 'duration=', 'start=', 'end=', 'loop=', 'mute=',
        'volume=', 'speed=', 'codec=', 'profile=', 'preset=', 'crf='
    ]
    has_video_params = any(param in url_lower for param in video_query_params)
    
    # Accept URL if any of these conditions are met:
    conditions = [
        has_video_extension,    # Has explicit video extension
        has_video_path,        # Has video-related path
        has_video_service,     # From known video service
        has_video_params,      # Has video processing parameters
    ]
    
    is_valid = any(conditions)
    
    if not is_valid:
        logger.debug(f"Flexible video validation failed for URL: {url[:100]}")
        logger.debug(f"Conditions: extension={has_video_extension}, path={has_video_path}, "
                    f"service={has_video_service}, params={has_video_params}")
    
    return is_valid


def _validate_strict_video_url(url: str) -> bool:
    """Strict validation that requires video file extensions."""
    url_lower = url.lower()
    
    # Remove query parameters for extension check
    url_path = url_lower.split('?')[0].split('#')[0]
    
    # Common video file extensions
    video_extensions = ['.mp4', '.avi', '.mov', '.mkv', '.webm', '.flv', '.wmv', '.m4v', '.3gp']
    
    # Check if URL ends with a video extension
    has_extension = any(url_path.endswith(ext) for ext in video_extensions)
    
    if not has_extension:
        logger.debug(f"Strict video validation failed - no video extension: {url[:100]}")
    
    return has_extension


def sanitize_video_url(url: str) -> str:
    """
    Sanitize video URL by removing potentially problematic characters and normalizing.
    """
    if not url:
        return url
    
    # Remove leading/trailing whitespace
    url = url.strip()
    
    # Handle common URL encoding issues
    url = url.replace(' ', '%20')  # Encode spaces
    
    # Remove potential script injections (basic)
    dangerous_patterns = ['javascript:', 'data:text/', 'data:application/']
    for pattern in dangerous_patterns:
        if url.lower().startswith(pattern):
            logger.warning(f"Potentially dangerous video URL blocked: {url[:100]}")
            return ""
    
    return url


def get_video_url_info(url: str) -> dict:
    """
    Extract information about the video URL for debugging and logging.
    """
    if not url:
        return {"valid": False, "reason": "Empty URL"}
    
    url = url.strip()
    
    info = {
        "original_url": url[:100],  # Truncate for logging
        "length": len(url),
        "is_https": url.startswith('https://'),
        "is_http": url.startswith('http://'),
        "has_query_params": '?' in url,
        "has_fragment": '#' in url,
        "is_workers_dev": 'workers.dev' in url.lower(),
        "is_fal_cdn": 'fal-cdn' in url.lower(),
    }
    
    # Extract domain if it's a regular URL
    if info["is_http"] or info["is_https"]:
        try:
            # Simple domain extraction
            domain_match = re.search(r'://([^/]+)', url)
            if domain_match:
                info["domain"] = domain_match.group(1).lower()
        except:
            info["domain"] = "unknown"
    
    # Check file extension
    url_path = url.lower().split('?')[0].split('#')[0]
    extension_match = re.search(r'\.([a-z0-9]+)$', url_path)
    if extension_match:
        info["extension"] = extension_match.group(1)
    
    info["valid"] = is_valid_video_url(url, allow_localhost=True, strict_extension_check=False)
    
    return info