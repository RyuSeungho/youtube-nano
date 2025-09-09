"""
In-memory cache implementation for preventing duplicate image generation.
"""
import hashlib
import time
from typing import Dict, Any, Optional, Set
import asyncio
from dataclasses import dataclass
from src.utils.logger import get_logger


@dataclass
class CacheEntry:
    """Cache entry with metadata."""
    data: Any
    created_at: float
    expires_at: Optional[float] = None
    access_count: int = 0
    last_accessed: float = None
    
    def __post_init__(self):
        if self.last_accessed is None:
            self.last_accessed = self.created_at
    
    def is_expired(self) -> bool:
        """Check if cache entry is expired."""
        if self.expires_at is None:
            return False
        return time.time() > self.expires_at
    
    def touch(self):
        """Update last accessed timestamp and increment access count."""
        self.last_accessed = time.time()
        self.access_count += 1


class MemoryCache:
    """Thread-safe in-memory cache with TTL support."""
    
    def __init__(self, default_ttl: int = 3600, max_size: int = 1000):
        self.default_ttl = default_ttl
        self.max_size = max_size
        self._cache: Dict[str, CacheEntry] = {}
        self._lock = asyncio.Lock()
        self.logger = get_logger(__name__)
        
        # Statistics
        self.hits = 0
        self.misses = 0
        self.evictions = 0
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        async with self._lock:
            entry = self._cache.get(key)
            
            if entry is None:
                self.misses += 1
                return None
            
            if entry.is_expired():
                del self._cache[key]
                self.misses += 1
                return None
            
            entry.touch()
            self.hits += 1
            return entry.data
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set value in cache."""
        async with self._lock:
            # Check if we need to evict entries
            if len(self._cache) >= self.max_size and key not in self._cache:
                await self._evict_lru()
            
            ttl = ttl or self.default_ttl
            expires_at = time.time() + ttl if ttl > 0 else None
            
            self._cache[key] = CacheEntry(
                data=value,
                created_at=time.time(),
                expires_at=expires_at
            )
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in cache and is not expired."""
        async with self._lock:
            entry = self._cache.get(key)
            
            if entry is None:
                return False
            
            if entry.is_expired():
                del self._cache[key]
                return False
            
            return True
    
    async def delete(self, key: str) -> bool:
        """Delete key from cache."""
        async with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False
    
    async def clear(self) -> None:
        """Clear all cache entries."""
        async with self._lock:
            self._cache.clear()
            self.hits = 0
            self.misses = 0
            self.evictions = 0
    
    async def cleanup_expired(self) -> int:
        """Remove expired entries and return count of removed entries."""
        async with self._lock:
            current_time = time.time()
            expired_keys = [
                key for key, entry in self._cache.items()
                if entry.expires_at and current_time > entry.expires_at
            ]
            
            for key in expired_keys:
                del self._cache[key]
            
            return len(expired_keys)
    
    async def _evict_lru(self) -> None:
        """Evict least recently used entry."""
        if not self._cache:
            return
        
        # Find LRU entry
        lru_key = min(self._cache.keys(), key=lambda k: self._cache[k].last_accessed)
        del self._cache[lru_key]
        self.evictions += 1
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        total_requests = self.hits + self.misses
        hit_rate = (self.hits / total_requests) if total_requests > 0 else 0
        
        return {
            "size": len(self._cache),
            "max_size": self.max_size,
            "hits": self.hits,
            "misses": self.misses,
            "evictions": self.evictions,
            "hit_rate": round(hit_rate, 3),
            "total_requests": total_requests
        }


class ImageGenerationCache:
    """Specialized cache for image generation to prevent duplicates."""
    
    def __init__(self, cache: Optional[MemoryCache] = None):
        self.cache = cache or MemoryCache(default_ttl=1800, max_size=500)  # 30 minutes
        self.logger = get_logger(__name__)
        
        # Track pending operations to prevent concurrent duplicate requests
        self._pending: Set[str] = set()
        self._pending_lock = asyncio.Lock()
    
    def _generate_cache_key(self, prompt: str, aspect_ratio: str = "9:16", prompt_suffix: str = "") -> str:
        """Generate cache key from image generation parameters."""
        # Normalize prompt
        normalized_prompt = prompt.strip().lower()
        
        # Create unique key from parameters
        key_data = f"{normalized_prompt}|{aspect_ratio}|{prompt_suffix}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    async def get_cached_image(self, prompt: str, aspect_ratio: str = "9:16", prompt_suffix: str = "") -> Optional[Dict[str, Any]]:
        """Get cached image result if available."""
        cache_key = self._generate_cache_key(prompt, aspect_ratio, prompt_suffix)
        
        # Check cache
        cached_result = await self.cache.get(cache_key)
        if cached_result:
            self.logger.info(f"Cache HIT for image generation", extra={
                "cache_key": cache_key[:8],
                "prompt_length": len(prompt)
            })
            return cached_result
        
        self.logger.debug(f"Cache MISS for image generation", extra={
            "cache_key": cache_key[:8],
            "prompt_length": len(prompt)
        })
        return None
    
    async def cache_image_result(self, prompt: str, result: Dict[str, Any], aspect_ratio: str = "9:16", prompt_suffix: str = "") -> None:
        """Cache successful image generation result."""
        if not result.get("success"):
            return
        
        cache_key = self._generate_cache_key(prompt, aspect_ratio, prompt_suffix)
        
        # Cache only essential data to save memory
        cached_data = {
            "success": True,
            "image_url": result.get("image_url"),
            "image_id": result.get("image_id"),
            "cached_at": time.time(),
            "original_generation_time": result.get("generation_time", 0)
        }
        
        await self.cache.set(cache_key, cached_data)
        self.logger.info(f"Cached image generation result", extra={
            "cache_key": cache_key[:8],
            "image_url": result.get("image_url", "")[:50]
        })
    
    async def is_generation_pending(self, prompt: str, aspect_ratio: str = "9:16", prompt_suffix: str = "") -> bool:
        """Check if image generation is currently pending for these parameters."""
        cache_key = self._generate_cache_key(prompt, aspect_ratio, prompt_suffix)
        async with self._pending_lock:
            return cache_key in self._pending
    
    async def mark_generation_pending(self, prompt: str, aspect_ratio: str = "9:16", prompt_suffix: str = "") -> str:
        """Mark image generation as pending and return cache key."""
        cache_key = self._generate_cache_key(prompt, aspect_ratio, prompt_suffix)
        async with self._pending_lock:
            self._pending.add(cache_key)
        return cache_key
    
    async def unmark_generation_pending(self, cache_key: str) -> None:
        """Remove pending status for cache key."""
        async with self._pending_lock:
            self._pending.discard(cache_key)
    
    async def wait_for_pending_generation(self, cache_key: str, max_wait_time: int = 300) -> Optional[Dict[str, Any]]:
        """Wait for pending generation to complete and return result."""
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            # Check if generation is still pending
            async with self._pending_lock:
                if cache_key not in self._pending:
                    break
            
            # Wait a bit before checking again
            await asyncio.sleep(2)
            
            # Check if result is now available in cache
            cached_result = await self.cache.get(cache_key)
            if cached_result:
                return cached_result
        
        return None
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        stats = self.cache.get_stats()
        stats["pending_operations"] = len(self._pending)
        return stats


# Global cache instance
_image_cache: Optional[ImageGenerationCache] = None

def get_image_cache() -> ImageGenerationCache:
    """Get global image generation cache instance."""
    global _image_cache
    if _image_cache is None:
        _image_cache = ImageGenerationCache()
    return _image_cache