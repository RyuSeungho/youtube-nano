"""
Enhanced URL validation utilities with better flexibility for various image URL formats.
"""
import re
from typing import Optional
from src.utils.logger import get_logger

logger = get_logger(__name__)


def is_valid_image_url(url: str, allow_localhost: bool = True, strict_extension_check: bool = False) -> bool:
    """
    Validate image URL with flexible rules for various sources.
    
    Args:
        url: URL to validate
        allow_localhost: Whether to allow localhost URLs for development
        strict_extension_check: Whether to strictly require image file extensions
        
    Returns:
        bool: True if URL appears valid for image access
    """
    if not url or not url.strip():
        return False
    
    url = url.strip()
    
    # Common image URL patterns that should be accepted:
    # 1. Standard URLs with image extensions: https://example.com/image.jpg
    # 2. CDN URLs with query params: https://cdn.example.com/image.jpg?w=500&h=300
    # 3. API endpoints returning images: https://api.example.com/v1/images/abc123
    # 4. S3/CloudFront URLs: https://bucket.s3.amazonaws.com/path/to/image.webp
    # 5. Base64 data URLs: data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEAAAAAAAD...
    
    # Handle data URLs (base64 images)
    if url.startswith('data:image/'):
        return _validate_data_url(url)
    
    # Basic URL structure validation
    url_patterns = [
        # Standard HTTP/HTTPS URLs
        re.compile(
            r'^https?://'  # protocol
            r'(?:'
                r'(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,}\.?'  # domain
                r'|'
                r'localhost'  # localhost
                r'|'
                r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}'  # IP address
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
        logger.debug(f"URL failed basic validation: {url[:100]}")
        return False
    
    # If localhost is not allowed, reject localhost URLs
    if not allow_localhost and ('localhost' in url.lower() or '127.0.0.1' in url):
        logger.debug(f"Localhost URL rejected: {url[:100]}")
        return False
    
    # Extension and content type checks
    if not strict_extension_check:
        # Flexible approach - accept various URL formats
        return _validate_flexible_image_url(url)
    else:
        # Strict approach - require image file extensions
        return _validate_strict_image_url(url)


def _validate_data_url(url: str) -> bool:
    """Validate base64 data URL for images."""
    # Basic data URL pattern: data:image/TYPE;base64,DATA
    data_pattern = re.compile(r'^data:image/(jpeg|jpg|png|gif|webp|svg\+xml);base64,[A-Za-z0-9+/]+=*$', re.IGNORECASE)
    return bool(data_pattern.match(url))


def _validate_flexible_image_url(url: str) -> bool:
    """
    Flexible validation that accepts various image URL formats including:
    - URLs with image extensions
    - API endpoints that return images
    - CDN URLs with transformations
    - Cloud storage URLs
    """
    url_lower = url.lower()
    
    # Common image file extensions
    image_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.tiff', '.svg']
    
    # Check for explicit image extensions
    has_image_extension = any(ext in url_lower for ext in image_extensions)
    
    # Check for image-related path patterns
    image_path_patterns = [
        r'/images?/',
        r'/img/',
        r'/media/',
        r'/assets/',
        r'/uploads?/',
        r'/photos?/',
        r'/pictures?/',
        r'/thumbs?/',
        r'/avatars?/',
        r'/gallery/',
    ]
    
    has_image_path = any(re.search(pattern, url_lower) for pattern in image_path_patterns)
    
    # Check for known image service domains (Ultra 확장된 목록)
    image_service_domains = [
        # AWS Services
        'amazonaws.com',  # S3
        'cloudfront.net',  # CloudFront 
        's3.amazonaws.com',  # Direct S3
        '.s3.',           # S3 regional
        
        # Google Services  
        'googleapis.com',  # Google Images API
        'googleusercontent.com',  # Google User Content
        'gstatic.com',    # Google Static
        
        # AI Image Services
        'replicate.com',   # Replicate
        'replicate.delivery',  # Replicate CDN
        'fal.ai',         # FAL.ai
        'openai.com',     # OpenAI DALL-E
        'stability.ai',   # Stability AI
        'midjourney.com', # Midjourney
        'leonardo.ai',    # Leonardo AI
        'runwayml.com',   # Runway ML
        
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
        
        # Image Hosting Services
        'imgur.com',      # Imgur
        'flickr.com',     # Flickr
        'unsplash.com',   # Unsplash
        'pexels.com',     # Pexels
        'pixabay.com',    # Pixabay
        'shutterstock.com', # Shutterstock
        'gettyimages.com', # Getty Images
        'adobe.com',      # Adobe Stock
        
        # Cloud Storage
        'dropbox.com',    # Dropbox
        'drive.google.com', # Google Drive
        'onedrive.com',   # OneDrive
        'box.com',        # Box
        
        # Specific Image Domains from Common APIs
        'replicate.delivery', # Replicate CDN
        'fal.media',      # FAL.ai media
        'openaiusercontent.com', # OpenAI content
    ]
    
    has_image_service = any(domain in url_lower for domain in image_service_domains)
    
    # Check for query parameters that suggest image processing (Ultra 확장)
    image_query_params = [
        'w=', 'h=', 'width=', 'height=', 'resize=', 'crop=', 'format=', 'quality=',
        'size=', 'scale=', 'fit=', 'fill=', 'transform=', 'filter=', 'blur=',
        'brightness=', 'contrast=', 'rotate=', 'flip=', 'background=', 'overlay=',
        'watermark=', 'dpr=', 'auto=', 'fm=', 'q=', 'cs=', 'bg=', 'border=',
        'round=', 'sharpen=', 'saturation=', 'hue=', 'gamma=', 'exposure='
    ]
    has_image_params = any(param in url_lower for param in image_query_params)
    
    # Accept URL if any of these conditions are met:
    conditions = [
        has_image_extension,    # Has explicit image extension
        has_image_path,        # Has image-related path
        has_image_service,     # From known image service
        has_image_params,      # Has image processing parameters
    ]
    
    is_valid = any(conditions)
    
    if not is_valid:
        logger.debug(f"Flexible validation failed for URL: {url[:100]}")
        logger.debug(f"Conditions: extension={has_image_extension}, path={has_image_path}, "
                    f"service={has_image_service}, params={has_image_params}")
    
    return is_valid


def _validate_strict_image_url(url: str) -> bool:
    """Strict validation that requires image file extensions."""
    url_lower = url.lower()
    
    # Remove query parameters for extension check
    url_path = url_lower.split('?')[0].split('#')[0]
    
    # Common image file extensions
    image_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.tiff', '.svg']
    
    # Check if URL ends with an image extension
    has_extension = any(url_path.endswith(ext) for ext in image_extensions)
    
    if not has_extension:
        logger.debug(f"Strict validation failed - no image extension: {url[:100]}")
    
    return has_extension


def sanitize_image_url(url: str) -> str:
    """
    Sanitize image URL by removing potentially problematic characters and normalizing.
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
            logger.warning(f"Potentially dangerous URL blocked: {url[:100]}")
            return ""
    
    return url


def get_url_info(url: str) -> dict:
    """
    Extract information about the URL for debugging and logging.
    """
    if not url:
        return {"valid": False, "reason": "Empty URL"}
    
    url = url.strip()
    
    info = {
        "original_url": url[:100],  # Truncate for logging
        "length": len(url),
        "is_data_url": url.startswith('data:'),
        "is_https": url.startswith('https://'),
        "is_http": url.startswith('http://'),
        "has_query_params": '?' in url,
        "has_fragment": '#' in url,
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
    
    info["valid"] = is_valid_image_url(url, allow_localhost=True, strict_extension_check=False)
    
    return info