import json
import os
from typing import Optional, Dict, Any
from pathlib import Path
import hashlib


class Cache:
    """Simple file-based cache for prompt analysis and form data"""
    
    def __init__(self, cache_dir: str = "./temp/cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_cache_path(self, key: str) -> Path:
        """Get cache file path for a key"""
        cache_key = hashlib.md5(key.encode()).hexdigest()
        return self.cache_dir / f"{cache_key}.json"
    
    def get(self, key: str) -> Optional[Dict[Any, Any]]:
        """Get cached value"""
        cache_path = self._get_cache_path(key)
        if cache_path.exists():
            try:
                with open(cache_path, 'r') as f:
                    return json.load(f)
            except Exception:
                return None
        return None
    
    def set(self, key: str, value: Dict[Any, Any], ttl: Optional[int] = None):
        """Set cache value"""
        cache_path = self._get_cache_path(key)
        cache_data = {
            "value": value,
            "ttl": ttl
        }
        try:
            with open(cache_path, 'w') as f:
                json.dump(cache_data, f)
        except Exception as e:
            print(f"Cache set error: {e}")
    
    def delete(self, key: str):
        """Delete cached value"""
        cache_path = self._get_cache_path(key)
        if cache_path.exists():
            cache_path.unlink()
    
    def clear(self):
        """Clear all cache"""
        for cache_file in self.cache_dir.glob("*.json"):
            cache_file.unlink()

