import logging
import logging.handlers
import functools

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s - %(message)s',
    handlers=[
        # Ротирующий файловый хендлер (10MB, 5 файлов бэкапа)
        logging.handlers.RotatingFileHandler(
            filename='bot.log',
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding='utf-8'
        ),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

def catch_errors(func):
    """Декоратор для обработки ошибок"""

    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logger.error(f"Ошибка в {func.__name__}: {e}")
            return None

    return wrapper