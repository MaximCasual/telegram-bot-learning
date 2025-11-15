import json
import logging
from typing import Any, Optional
from redis import asyncio as aioredis
from redis.exceptions import ConnectionError, RedisError
from datetime import timedelta

class RedisCache:
    def __init__(self, redis_url: str = "redis://localhost", disabled: bool = False):
        self.disabled = disabled
        self._redis = None
        self._default_ttl = timedelta(hours=1)  # Время жизни кэша по умолчанию
        self.redis_url = redis_url
        
    async def initialize(self):
        """Асинхронная инициализация подключения к Redis"""
        if self.disabled:
            return
            
        try:
            self._redis = aioredis.Redis.from_url(self.redis_url, decode_responses=True, socket_connect_timeout=1)
            # Пробуем выполнить ping для проверки реального подключения
            if not await self._redis.ping():
                raise ConnectionError("Redis server is not responding")
            logging.info("Redis cache initialized successfully")
        except Exception as e:
            logging.warning(f"Failed to initialize Redis cache: {e}")
            self.disabled = True
            self._redis = None

    async def get(self, key: str) -> Optional[Any]:
        """Получить значение из кэша"""
        if self.disabled or not self._redis:
            return None
            
        try:
            value = await self._redis.get(key)
            if value:
                return json.loads(value)
        except (ConnectionError, RedisError) as e:
            logging.warning(f"Redis get error: {e}")
            self.disabled = True
        return None

    async def set(self, key: str, value: Any, ttl: Optional[timedelta] = None) -> None:
        """Установить значение в кэш"""
        if self.disabled or not self._redis:
            return
            
        try:
            if ttl is None:
                ttl = self._default_ttl
            await self._redis.setex(key, int(ttl.total_seconds()), json.dumps(value))
        except (ConnectionError, RedisError) as e:
            logging.warning(f"Redis set error: {e}")
            self.disabled = True

    async def delete(self, key: str) -> None:
        """Удалить значение из кэша"""
        if self.disabled or not self._redis:
            return
            
        try:
            await self._redis.delete(key)
        except (ConnectionError, RedisError) as e:
            logging.warning(f"Redis delete error: {e}")
            self.disabled = True

    async def clear_all(self) -> None:
        """Очистить весь кэш"""
        if self.disabled or not self._redis:
            return
            
        try:
            await self._redis.flushdb()
        except (ConnectionError, RedisError) as e:
            logging.warning(f"Redis clear_all error: {e}")
            self.disabled = True

    def create_key(self, *args) -> str:
        """Создать ключ кэша из аргументов"""
        return ":".join(str(arg) for arg in args)
        
    @property
    def is_available(self) -> bool:
        """Проверить доступность кэша"""
        return not self.disabled and self._redis is not None