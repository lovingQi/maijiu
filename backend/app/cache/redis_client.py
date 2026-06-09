"""Redis 客户端。from_url 为懒连接，导入时不会立即建立连接。"""
import redis

from app.core.config import get_settings

settings = get_settings()

redis_client = redis.from_url(settings.redis_url, decode_responses=True)
